import os
import json
import logging
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict

# Import local clinical microservices
from api.database import init_db, get_db_connection
from api.scheduler import get_available_slots, book_appointment, reschedule_appointment, cancel_appointment
from api.memory import memory_manager
from api.agent import agent_orchestrator
from api.campaigns import CAMPAIGNS, CAMPAIGN_PATIENTS, get_outbound_greeting

# Logger setup
logger = logging.getLogger("ClinicalBackend")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="2Care.ai Voice AI Platform")

# Configure CORS for Vite Frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
def startup_db():
    init_db()
    logger.info("Clinical Database Seeding Completed.")

# --- Models ---
class ChatRequest(BaseModel):
    session_id: str
    phone: str
    text: str

class CampaignTriggerRequest(BaseModel):
    phone: str
    campaign_id: str

# --- REST Clinical API Endpoints (Vercel Stateless Mode Ready) ---

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "2Care.ai Voice Clinical Agent"}

@app.get("/api/doctors")
def fetch_doctors():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, specialty, shift_start, shift_end FROM doctors")
    docs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return docs

@app.get("/api/appointments")
def fetch_appointments():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT appointments.id, patients.name as patient_name, patients.phone, 
               doctors.name as doctor_name, doctors.specialty, date, time, status 
        FROM appointments
        JOIN patients ON appointments.patient_id = patients.id
        JOIN doctors ON appointments.doctor_id = doctors.id
        ORDER BY date DESC, time DESC
    """)
    apps = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return apps

@app.post("/api/chat")
def stateless_chat(payload: ChatRequest):
    """Stateless conversation handler for Vercel/Serverless compatibility."""
    try:
        response = agent_orchestrator.run_agent_loop(
            session_id=payload.session_id,
            phone=payload.phone,
            user_input=payload.text
        )
        return response
    except Exception as e:
        logger.error(f"Stateless chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/campaigns")
def fetch_campaigns():
    return {
        "campaigns": list(CAMPAIGNS.values()),
        "patients": CAMPAIGN_PATIENTS
    }

@app.post("/api/campaigns/trigger")
def trigger_campaign(payload: CampaignTriggerRequest):
    """Updates campaign status to trigger outbound calling sequence in frontend."""
    for p in CAMPAIGN_PATIENTS:
        if p["phone"] == payload.phone and p["campaign_id"] == payload.campaign_id:
            p["status"] = "calling"
            greeting = get_outbound_greeting(payload.campaign_id, payload.phone)
            
            # Seed session variables for outbound mode
            session_id = f"outbound_{payload.phone}"
            memory_manager.set_session(session_id, {
                "patient_id": p["phone"],
                "patient_name": p["name"],
                "current_intent": "outbound",
                "doctor_id": 1 if payload.campaign_id == "cardio_followup" else 2 if payload.campaign_id == "skin_care" else 3,
                "doctor_name": "Dr. Sharma" if payload.campaign_id == "cardio_followup" else "Dr. Patel" if payload.campaign_id == "skin_care" else "Dr. Krishnan",
                "date": None,
                "time": None,
                "language": p["language"]
            })
            
            return {
                "status": "triggered",
                "greeting": greeting,
                "session_id": session_id,
                "patient_name": p["name"],
                "language": p["language"]
            }
            
    raise HTTPException(status_code=404, detail="Campaign profile not found.")

@app.post("/api/session/clear")
def clear_session(payload: Dict[str, str]):
    session_id = payload.get("session_id")
    if session_id:
        memory_manager.clear_session(session_id)
        return {"status": "cleared", "session_id": session_id}
    return {"status": "no_action"}


# --- WebSocket Persistent Real-Time Interface ---

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, session_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[session_id] = websocket
        logger.info(f"WebSocket session {session_id} connected.")

    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]
            logger.info(f"WebSocket session {session_id} purged.")

    async def send_json(self, session_id: str, message: dict):
        if session_id in self.active_connections:
            await self.active_connections[session_id].send_json(message)

manager = ConnectionManager()

@app.websocket("/api/ws/{session_id}/{phone}")
async def websocket_endpoint(websocket: WebSocket, session_id: str, phone: str):
    await manager.connect(session_id, websocket)
    
    try:
        while True:
            # Handle inbound events
            data = await websocket.receive_text()
            event = json.loads(data)
            
            event_type = event.get("event")
            
            if event_type == "user_speech":
                text = event.get("text", "")
                logger.info(f"[{session_id}] WS User speech: '{text}'")
                
                # Execute agent pipeline logic
                response = agent_orchestrator.run_agent_loop(
                    session_id=session_id,
                    phone=phone,
                    user_input=text
                )
                
                # Broadcast back
                await manager.send_json(session_id, {
                    "event": "agent_response",
                    "text": response["response"],
                    "reasoning": response["reasoning"],
                    "tools": response["tools"],
                    "latencies": response["latencies"],
                    "language": response["language"]
                })
                
            elif event_type == "barge_in":
                # Interruption mid-response! Stop synthesizing immediately
                logger.info(f"[{session_id}] WS Interruption/Barge-in reported. Resetting playback queues.")
                await manager.send_json(session_id, {
                    "event": "cancel_synthesis",
                    "message": "User interrupted. Cancelling active voice response."
                })
                
            elif event_type == "start_outbound":
                # Outbound campaign triggered voice session
                campaign_id = event.get("campaign_id")
                greeting = get_outbound_greeting(campaign_id, phone)
                logger.info(f"[{session_id}] Outbound campaign call established for phone {phone}.")
                
                await manager.send_json(session_id, {
                    "event": "agent_response",
                    "text": greeting,
                    "reasoning": ["Outbound Campaign Triggered", f"Greeting generated for {campaign_id}"],
                    "tools": [],
                    "latencies": {"stt": 0, "llm": 120.0, "tool": 0, "tts": 80.0},
                    "language": event.get("language", "English")
                })
                
    except WebSocketDisconnect:
        manager.disconnect(session_id)
    except Exception as e:
        logger.error(f"WebSocket execution error: {e}")
        manager.disconnect(session_id)

# Fallback serving of static assets if built
dist_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "dist")
if os.path.exists(dist_path):
    app.mount("/", StaticFiles(directory=dist_path, html=True), name="static")
