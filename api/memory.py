import time
import json
import logging
from api.database import get_db_connection

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("MemoryManager")

class MemoryManager:
    def __init__(self):
        self.redis_client = None
        self.local_session_store = {}  # Fallback: {session_id: {"data": dict, "expires_at": float}}
        self.ttl_seconds = 900         # 15 minutes TTL
        
        # Try to connect to Redis
        try:
            import redis
            # Connect with short timeouts to avoid blocking startup if Redis is down
            self.redis_client = redis.Redis(
                host="localhost",
                port=6379,
                db=0,
                socket_connect_timeout=1,
                socket_timeout=1,
                decode_responses=True
            )
            self.redis_client.ping()
            logger.info("Successfully connected to Redis. Redis-backed memory enabled!")
        except Exception as e:
            logger.warning(f"Redis is unavailable: {e}. Falling back to high-fidelity In-Memory session store.")
            self.redis_client = None

    # --- Session Memory (Ephemeral, with TTL) ---
    
    def set_session(self, session_id: str, data: dict):
        """Store session dictionary. Enforces TTL."""
        if self.redis_client:
            try:
                self.redis_client.setex(
                    f"session:{session_id}",
                    self.ttl_seconds,
                    json.dumps(data)
                )
                return
            except Exception as e:
                logger.error(f"Redis set failed, using local store: {e}")
        
        # Local fallback
        expires_at = time.time() + self.ttl_seconds
        self.local_session_store[session_id] = {
            "data": data,
            "expires_at": expires_at
        }

    def get_session(self, session_id: str) -> dict:
        """Retrieve session data. Cleans up expired items on read."""
        if self.redis_client:
            try:
                raw = self.redis_client.get(f"session:{session_id}")
                if raw:
                    # Slide TTL forward on interaction
                    self.redis_client.expire(f"session:{session_id}", self.ttl_seconds)
                    return json.loads(raw)
                return {}
            except Exception as e:
                logger.error(f"Redis get failed, falling back to local store: {e}")
        
        # Local fallback
        session_obj = self.local_session_store.get(session_id)
        if not session_obj:
            return {}
            
        if time.time() > session_obj["expires_at"]:
            # Expired! Remove it
            del self.local_session_store[session_id]
            return {}
            
        # Slide TTL forward
        session_obj["expires_at"] = time.time() + self.ttl_seconds
        return session_obj["data"]

    def update_session(self, session_id: str, updates: dict) -> dict:
        """Merge updates into an existing session."""
        data = self.get_session(session_id)
        data.update(updates)
        self.set_session(session_id, data)
        return data

    def clear_session(self, session_id: str):
        """Purge active session."""
        if self.redis_client:
            try:
                self.redis_client.delete(f"session:{session_id}")
                return
            except Exception as e:
                logger.error(f"Redis delete failed: {e}")
                
        if session_id in self.local_session_store:
            del self.local_session_store[session_id]

    # --- Persistent Memory (SQLite + Cache) ---
    
    def load_patient_context(self, phone: str) -> dict:
        """
        Loads patient preference profile, preferred language, and history.
        Uses phone number as lookup key.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, phone, preferred_language, history 
            FROM patients WHERE phone = ?
        """, (phone,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return {}
            
        # Fetch their latest appointment as context
        cursor.execute("""
            SELECT appointments.id, doctors.name as doctor_name, date, time, status 
            FROM appointments
            JOIN doctors ON appointments.doctor_id = doctors.id
            WHERE patient_id = ? 
            ORDER BY date DESC, time DESC LIMIT 1
        """, (row["id"],))
        last_app = cursor.fetchone()
        
        context = {
            "id": row["id"],
            "name": row["name"],
            "phone": row["phone"],
            "preferred_language": row["preferred_language"],
            "clinical_notes": row["history"],
            "last_appointment": {
                "id": last_app["id"],
                "doctor_name": last_app["doctor_name"],
                "date": last_app["date"],
                "time": last_app["time"],
                "status": last_app["status"]
            } if last_app else None
        }
        
        conn.close()
        return context

    def save_patient_preferences(self, patient_id: int, preferred_language: str):
        """Persistent save of preferred language."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE patients SET preferred_language = ? WHERE id = ?
        """, (preferred_language, patient_id))
        conn.commit()
        conn.close()

# Singleton instance
memory_manager = MemoryManager()
