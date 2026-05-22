import os
import re
import json
import time
import logging
from datetime import datetime, timedelta
from api.database import get_db_connection
from api.scheduler import get_available_slots, book_appointment, reschedule_appointment, cancel_appointment
from api.memory import memory_manager

logger = logging.getLogger("VoiceAgent")

# Translations helper for rich agent feedback in English, Hindi, and Tamil
TRANSLATIONS = {
    "English": {
        "greeting": "Hello {name}, how can I help you book or manage your appointments today?",
        "ask_doctor": "Which doctor or specialty would you like to consult? We have Dr. Sharma (Cardiologist), Dr. Patel (Dermatologist), and Dr. Krishnan (General Physician).",
        "ask_time": "What date and time would you prefer to consult {doctor}?",
        "not_found_doctor": "I couldn't find that doctor. We have Dr. Sharma (Cardiologist), Dr. Patel (Dermatologist), and Dr. Krishnan (General Physician).",
        "conflict": "Sorry, that slot is already booked. The next available slots for {doctor} on {date} are: {slots}. Would you like to book one of these?",
        "booked": "Excellent, your appointment with {doctor} is successfully booked for {date} at {time}. Your booking ID is {id}.",
        "rescheduled": "Your appointment (ID: {id}) has been rescheduled to {date} at {time}.",
        "cancelled": "Your appointment with {doctor} on {date} at {time} has been successfully cancelled.",
        "ask_reschedule": "Which date and time would you like to reschedule your appointment to?",
        "ask_cancel_confirm": "Are you sure you want to cancel your appointment with {doctor} on {date} at {time}?",
        "list_slots": "The available slots for {doctor} on {date} are: {slots}.",
        "fallback": "I'm having trouble processing that request. Could you please specify if you want to book, reschedule, or cancel?",
        "invalid_time": "That slot is outside the doctor's shift of {start} to {end}. Please select a time during shifts.",
        "past_time": "I cannot book a slot in the past. Please select a future time slot."
    },
    "Hindi": {
        "greeting": "नमस्ते {name}, आज मैं आपकी अपॉइंटमेंट बुक करने या उसे प्रबंधित करने में कैसे मदद कर सकता हूँ?",
        "ask_doctor": "आप किस डॉक्टर या विशेषज्ञ से परामर्श करना चाहते हैं? हमारे पास डॉ. शर्मा (कार्डियोलॉजिस्ट), डॉ. पटेल (डर्मेटोलॉजिस्ट) और डॉ. कृष्णन (जनरल फिजिशियन) हैं।",
        "ask_time": "आप {doctor} से किस तारीख और समय पर परामर्श करना पसंद करेंगे?",
        "not_found_doctor": "मुझे वह डॉक्टर नहीं मिले। हमारे पास डॉ. शर्मा (कार्डियोलॉजिस्ट), डॉ. पटेल (डर्मेटोलॉजिस्ट) और डॉ. कृष्णन (जनरल फिजिशियन) हैं।",
        "conflict": "क्षमा करें, वह स्लॉट पहले से ही बुक है। {date} को {doctor} के लिए अगले उपलब्ध स्लॉट हैं: {slots}। क्या आप इनमें से कोई बुक करना चाहेंगे?",
        "booked": "बढ़िया, {doctor} के साथ आपकी अपॉइंटमेंट {date} को {time} बजे सफलतापूर्वक बुक हो गई है। आपकी बुकिंग आईडी {id} है।",
        "rescheduled": "आपकी अपॉइंटमेंट (आईडी: {id}) को {date} को {time} बजे के लिए रीशेड्यूल कर दिया गया है।",
        "cancelled": "{date} को {time} बजे {doctor} के साथ आपकी अपॉइंटमेंट सफलतापूर्वक रद्द कर दी गई है।",
        "ask_reschedule": "आप अपनी अपॉइंटमेंट को किस तारीख और समय पर रीशेड्यूल करना चाहेंगे?",
        "ask_cancel_confirm": "क्या आप वाकई {date} को {time} बजे {doctor} के साथ अपनी अपॉइंटमेंट रद्द करना चाहते हैं?",
        "list_slots": "{date} को {doctor} के लिए उपलब्ध स्लॉट हैं: {slots}।",
        "fallback": "मुझे उस अनुरोध को समझने में समस्या हो रही है। क्या आप कृपया स्पष्ट कर सकते हैं कि आप बुक, रीशेड्यूल या रद्द करना चाहते हैं?",
        "invalid_time": "वह स्लॉट डॉक्टर की ड्यूटी समय {start} से {end} के बाहर है। कृपया ड्यूटी समय के दौरान का समय चुनें।",
        "past_time": "मैं बीते हुए समय का स्लॉट बुक नहीं कर सकता। कृपया भविष्य का समय स्लॉट चुनें।"
    },
    "Tamil": {
        "greeting": "வணக்கம் {name}, இன்று உங்கள் அப்பாயிண்ட்மெண்ட்டை பதிவு செய்ய அல்லது நிர்வகிக்க நான் உங்களுக்கு எவ்வாறு உதவலாம்?",
        "ask_doctor": "நீங்கள் எந்த மருத்துவர் அல்லது நிபுணரை அணுக விரும்புகிறீர்கள்? எங்களிடம் டாக்டர் ஷர்மா (கார்டியாலஜிஸ்ட்), டாக்டர் படேல் (டெர்மடாலஜிஸ்ட்) மற்றும் டாக்டர் கிருஷ்ணன் (பொது மருத்துவர்) உள்ளனர்.",
        "ask_time": "நீங்கள் {doctor}-ஐ எந்த தேதி மற்றும் நேரத்தில் சந்திக்க விரும்புகிறீர்கள்?",
        "not_found_doctor": "அந்த மருத்துவரை என்னால் கண்டுபிடிக்க முடியவில்லை. எங்களிடம் டாக்டர் ஷர்மா, டாக்டர் படேல் மற்றும் டாக்டர் கிருஷ்ணன் உள்ளனர்.",
        "conflict": "மன்னிக்கவும், அந்த நேரம் ஏற்கனவே பதிவு செய்யப்பட்டுள்ளது. {date} அன்று {doctor}-க்கான அடுத்த காலியிடங்கள்: {slots}. இவற்றில் ஒன்றை நீங்கள் பதிவு செய்ய விரும்புகிறீர்களா?",
        "booked": "அருமை, {doctor}-உடனான உங்கள் அப்பாயிண்ட்மெண்ட் {date} அன்று {time} மணிக்கு வெற்றிகரமாக பதிவு செய்யப்பட்டுள்ளது. உங்கள் முன்பதிவு ஐடி {id} ஆகும்.",
        "rescheduled": "உங்கள் அப்பாயிண்ட்மெண்ட் (ID: {id}) {date} அன்று {time} மணிக்கு மாற்றியமைக்கப்பட்டுள்ளது.",
        "cancelled": "{date} அன்று {time} மணிக்கு {doctor}-உடனான உங்கள் அப்பாயிண்ட்மெண்ட் வெற்றிகரமாக ரத்து செய்யப்பட்டுள்ளது.",
        "ask_reschedule": "உங்கள் அப்பாயிண்ட்மெண்ட்டை எந்த தேதி மற்றும் நேரத்திற்கு மாற்றியமைக்க விரும்புகிறீர்கள்?",
        "ask_cancel_confirm": "{date} அன்று {time} மணிக்கு {doctor}-உடனான உங்கள் அப்பாயிண்ட்மெண்ட்டை ரத்து செய்ய விரும்புகிறீர்களா?",
        "list_slots": "{date} அன்று {doctor}-க்கான காலியிடங்கள்: {slots}.",
        "fallback": "அந்த கோரிக்கையைச் செயல்படுத்துவதில் எனக்கு சிக்கல் உள்ளது. தயவுசெய்து நீங்கள் பதிவு செய்ய, மாற்றியமைக்க அல்லது ரத்து செய்ய விரும்புகிறீர்களா என்று கூறவும்.",
        "invalid_time": "அந்த நேரம் மருத்துவரின் பணி நேரமான {start} முதல் {end} வரைக்கு வெளியே உள்ளது. தயவுசெய்து பணி நேரத்தில் ஒரு நேரத்தைத் தேர்ந்தெடுக்கவும்.",
        "past_time": "கடந்த கால நேரத்தை என்னால் பதிவு செய்ய முடியாது. தயவுசெய்து எதிர்கால நேரத்தைத் தேர்ந்தெடுக்கவும்."
    }
}

# Simple regex-based language detector
def detect_language(text: str) -> str:
    hindi_keywords = ["अपॉइंटमेंट", "बुक", "डॉक्टर", "शर्मा", "पटेल", "कृष्णन", "कल", "आज", "बजे", "मुझे", "करना", "रद्द", "बदले"]
    tamil_keywords = ["அப்பாயிண்ட்மெண்ட்", "புக்", "டாக்டர்", "நாளை", "இன்று", "ரத்து", "வேண்டும்", "ஷர்மா", "படேல்", "கிருஷ்ணன்", "மணிக்கு"]
    
    text_lower = text.lower()
    
    # Check for direct Tamil/Hindi characters
    if re.search(r"[\u0900-\u097F]", text):
        return "Hindi"
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "Tamil"
        
    # Check keywords in romanized text
    for hw in hindi_keywords:
        if hw in text_lower:
            return "Hindi"
    for tw in tamil_keywords:
        if tw in text_lower:
            return "Tamil"
            
    return "English"

def parse_relative_date(text: str) -> str:
    """Helper to convert tomorrow/today references in 3 languages to YYYY-MM-DD."""
    text_lower = text.lower()
    today = datetime.now()
    
    # Today references
    if any(k in text_lower for k in ["today", "आज", "இன்று", "today"]):
        return today.strftime("%Y-%m-%d")
        
    # Tomorrow references
    if any(k in text_lower for k in ["tomorrow", "कल", "நாளை", "tomorrow"]):
        return (today + timedelta(days=1)).strftime("%Y-%m-%d")
        
    # Day after tomorrow
    if any(k in text_lower for k in ["day after", "परसों", "நாளைக்கு மறுநாள்"]):
        return (today + timedelta(days=2)).strftime("%Y-%m-%d")
        
    # Regex parse direct YYYY-MM-DD
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        return match.group(0)
        
    # Default fallback: tomorrow
    return (today + timedelta(days=1)).strftime("%Y-%m-%d")

def parse_time(text: str) -> str:
    """Helper to parse time like 10:00, 10 AM, 3 PM into 24h format HH:MM."""
    text_lower = text.lower()
    
    # Find explicit 24h or 12h matches: e.g. 10:30, 2:00, 14:00, 10am, 3pm
    match = re.search(r"(\d{1,2})[:.](\d{2})\s*(am|pm)?", text_lower)
    if match:
        hr = int(match.group(1))
        mn = int(match.group(2))
        period = match.group(3)
        if period == "pm" and hr < 12:
            hr += 12
        elif period == "am" and hr == 12:
            hr = 0
        return f"{hr:02d}:{mn:02d}"
        
    # Single hour match: e.g. 10 AM, 3 PM, 10 बजे, 3 மணி
    match_hr = re.search(r"(\d{1,2})\s*(am|pm|बजे|மணி)", text_lower)
    if match_hr:
        hr = int(match_hr.group(1))
        # Look for period context
        if "pm" in text_lower or hr < 9: # Guess PM if smaller than 9 without period
            if hr < 12:
                hr += 12
        return f"{hr:02d}:00"
        
    # Number only fallbacks: e.g. "at 10" or "10 o'clock"
    match_num = re.search(r"\b(\d{1,2})\b", text_lower)
    if match_num:
        hr = int(match_num.group(1))
        if hr < 9: # Guess afternoon PM
            hr += 12
        return f"{hr:02d}:00"
        
    return "10:00" # fallback standard morning slot

def find_doctor(text: str) -> tuple:
    """Returns (doctor_id, doctor_name) based on mentions."""
    text_lower = text.lower()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, specialty FROM doctors")
    doctors = cursor.fetchall()
    conn.close()
    
    for doc in doctors:
        doc_name = doc["name"].lower()
        specialty = doc["specialty"].lower()
        
        # Match name or specialty
        if doc_name in text_lower or specialty in text_lower or doc["name"].split(".")[-1].strip().lower() in text_lower:
            return doc["id"], doc["name"]
            
    # Language specific semantic mapping fallback
    if any(k in text_lower for k in ["दिल", "heart", "cardio", "கார்டியோ"]):
        return 1, "Dr. Sharma"
    if any(k in text_lower for k in ["त्वचा", "skin", "derma", "தோல்"]):
        return 2, "Dr. Patel"
    if any(k in text_lower for k in ["बुखार", "fever", "physician", "சாதாரண"]):
        return 3, "Dr. Krishnan"
        
    return None, None


class RealTimeAgent:
    def __init__(self):
        # Read API Key
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.use_openai = bool(self.api_key)
        if self.use_openai:
            logger.info("OpenAI Key detected. OpenAI Agent engine activated.")
        else:
            logger.info("No OpenAI Key. Local Semantic Translation & Routing activated.")

    def run_agent_loop(self, session_id: str, phone: str, user_input: str) -> dict:
        """
        Receives user voice transcripts, triggers reasoning/parsing, updates session memory,
        interacts with databases/tools, and provides responses with latency logs.
        """
        start_time = time.time()
        
        # 1. Load patient profile & context
        patient = memory_manager.load_patient_context(phone)
        if not patient:
            # Seed a default new patient if not registered
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO patients (name, phone, preferred_language) VALUES (?, ?, 'English')",
                           (f"Patient {phone[-4:]}", phone))
            conn.commit()
            conn.close()
            patient = memory_manager.load_patient_context(phone)
            
        patient_id = patient["id"]
        patient_name = patient["name"]
        
        # 2. Get active session state or initialize
        session = memory_manager.get_session(session_id)
        if not session:
            session = {
                "patient_id": patient_id,
                "patient_name": patient_name,
                "current_intent": None,
                "doctor_id": None,
                "doctor_name": None,
                "date": None,
                "time": None,
                "last_booking_id": None,
                "language": patient.get("preferred_language", "English")
            }
            
        # 3. Detect and update language preference
        detected_lang = detect_language(user_input)
        if detected_lang != session["language"]:
            session["language"] = detected_lang
            memory_manager.save_patient_preferences(patient_id, detected_lang)
            
        lang = session["language"]
        lang_dict = TRANSLATIONS[lang]
        
        reasoning_trace = []
        tool_call_log = []
        response_text = ""
        
        # --- MOCK / LOCAL NLP PIPELINE ---
        if not self.use_openai:
            reasoning_trace.append(f"Detected query in {lang}: '{user_input}'")
            
            # Simple keyword intents
            is_cancel = any(k in user_input.lower() for k in ["cancel", "रद्द", "நீக்கு", "ரத்து"])
            is_reschedule = any(k in user_input.lower() for k in ["reschedule", "बदले", "மாற்று", "மாற்றியமை"])
            is_confirm = any(k in user_input.lower() for k in ["yes", "हाँ", "ஆமாம்", "confirm", "புக் பண்ணு"])
            is_booking = any(k in user_input.lower() for k in ["book", "अपॉइंटमेंट", "சந்திப்பு", "see a doctor"])
            
            # Load Doctor details from context
            doc_id, doc_name = find_doctor(user_input)
            if doc_id:
                session["doctor_id"] = doc_id
                session["doctor_name"] = doc_name
                reasoning_trace.append(f"Identified doctor choice: {doc_name} (ID: {doc_id})")
                
            # Date/Time extraction
            date_str = parse_relative_date(user_input)
            time_str = parse_time(user_input)
            
            if "tomorrow" in user_input.lower() or "कल" in user_input or "நாளை" in user_input:
                session["date"] = date_str
            if re.search(r"\b\d{1,2}\b", user_input):
                session["time"] = time_str
                
            # State Machine Evaluation
            if is_cancel:
                # Retrieve last active booking
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT id, date, time, doctors.name as doctor_name 
                    FROM appointments 
                    JOIN doctors ON appointments.doctor_id = doctors.id
                    WHERE patient_id = ? AND status IN ('confirmed', 'rescheduled')
                    ORDER BY date DESC LIMIT 1
                """, (patient_id,))
                last_app = cursor.fetchone()
                conn.close()
                
                if last_app:
                    session["current_intent"] = "cancel"
                    session["last_booking_id"] = last_app["id"]
                    session["doctor_name"] = last_app["doctor_name"]
                    session["date"] = last_app["date"]
                    session["time"] = last_app["time"]
                    
                    response_text = lang_dict["ask_cancel_confirm"].format(
                        doctor=session["doctor_name"], date=session["date"], time=session["time"]
                    )
                    reasoning_trace.append(f"Initiated cancellation intent for appointment ID {last_app['id']}")
                else:
                    response_text = "I couldn't find any active appointments to cancel." if lang == "English" else \
                                    "मुझे रद्द करने के लिए कोई सक्रिय अपॉइंटमेंट नहीं मिला।" if lang == "Hindi" else \
                                    "ரத்து செய்ய எந்தவொரு முன்பதிவும் என்னால் கண்டுபிடிக்க முடியவில்லை."
                    
            elif is_reschedule:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT id, date, time, doctors.name as doctor_name FROM appointments 
                    JOIN doctors ON appointments.doctor_id = doctors.id
                    WHERE patient_id = ? AND status IN ('confirmed', 'rescheduled')
                    ORDER BY date DESC LIMIT 1
                """, (patient_id,))
                last_app = cursor.fetchone()
                conn.close()
                
                if last_app:
                    session["current_intent"] = "reschedule"
                    session["last_booking_id"] = last_app["id"]
                    response_text = lang_dict["ask_reschedule"]
                    reasoning_trace.append(f"Initiated reschedule intent for appointment ID {last_app['id']}")
                else:
                    response_text = "I couldn't find any active appointments to reschedule." if lang == "English" else \
                                    "मुझे रीशेड्यूल करने के लिए कोई सक्रिय अपॉइंटमेंट नहीं मिला।" if lang == "Hindi" else \
                                    "மாற்றியமைக்க எந்தவொரு முன்பதிவும் என்னால் கண்டுபிடிக்க முடியவில்லை."
                                    
            elif session["current_intent"] == "cancel" and is_confirm:
                # Cancel the slot
                tool_call_log.append(f"cancel_appointment(appointment_id={session['last_booking_id']})")
                success, msg, details = cancel_appointment(session["last_booking_id"])
                
                response_text = lang_dict["cancelled"].format(
                    doctor=session["doctor_name"], date=session["date"], time=session["time"]
                )
                session["current_intent"] = None
                reasoning_trace.append("Appointment successfully cancelled.")
                
            elif session["current_intent"] == "reschedule" and (session["date"] or date_str) and (session["time"] or time_str):
                target_date = date_str if date_str else session["date"]
                target_time = time_str if time_str else session["time"]
                
                tool_call_log.append(f"reschedule_appointment(appointment_id={session['last_booking_id']}, date={target_date}, time={target_time})")
                success, msg, details = reschedule_appointment(session["last_booking_id"], target_date, target_time)
                
                if success:
                    response_text = lang_dict["rescheduled"].format(
                        id=session["last_booking_id"], date=target_date, time=target_time
                    )
                    session["current_intent"] = None
                    reasoning_trace.append("Rescheduled successfully.")
                else:
                    # Suggestions in case of conflicts
                    alts = ", ".join(details.get("alternatives", []))
                    response_text = lang_dict["conflict"].format(
                        doctor=session["doctor_name"], date=target_date, slots=alts
                    )
                    session["date"] = target_date
                    reasoning_trace.append(f"Conflict encountered! Suggested alternative slots: {alts}")
                    
            else:
                # Standard Booking Path
                session["current_intent"] = "book"
                
                if not session["doctor_id"]:
                    response_text = lang_dict["ask_doctor"]
                    reasoning_trace.append("Awaiting doctor selection")
                elif not session["date"] or not session["time"]:
                    # Try to capture dates in the sentence
                    if "tomorrow" in user_input.lower() or "कल" in user_input or "நாளை" in user_input:
                        session["date"] = date_str
                    if "at" in user_input.lower() or "बजे" in user_input or "மணி" in user_input:
                        session["time"] = time_str
                        
                    if not session["date"] or not session["time"]:
                        response_text = lang_dict["ask_time"].format(doctor=session["doctor_name"])
                        reasoning_trace.append(f"Awaiting date/time for {session['doctor_name']}")
                else:
                    # Perform Booking Tool Call
                    doc_n = session["doctor_name"]
                    doc_i = session["doctor_id"]
                    d_str = session["date"]
                    t_str = session["time"]
                    
                    tool_call_log.append(f"book_appointment(patient_id={patient_id}, doctor_id={doc_i}, date={d_str}, time={t_str})")
                    success, msg, details = book_appointment(patient_id, doc_i, d_str, t_str)
                    
                    if success:
                        response_text = lang_dict["booked"].format(
                            doctor=doc_n, date=d_str, time=t_str, id=details["booking_id"]
                        )
                        session["current_intent"] = None
                        session["doctor_id"] = None
                        session["date"] = None
                        session["time"] = None
                        reasoning_trace.append(f"Slot {t_str} successfully booked for Dr. {doc_n}.")
                    else:
                        if "alternatives" in details:
                            alts = ", ".join(details["alternatives"])
                            response_text = lang_dict["conflict"].format(
                                doctor=doc_n, date=d_str, slots=alts
                            )
                            reasoning_trace.append(f"Booking slot conflict. Suggested alternatives: {alts}")
                        else:
                            response_text = msg
                            session["time"] = None
                            reasoning_trace.append(f"Booking rejected: {msg}")
                            
        # --- OPENAI / CLOUD INTEGRATION (If API Key Present) ---
        else:
            try:
                from openai import OpenAI
                client = OpenAI(api_key=self.api_key)
                
                # Fetch available doctors & schedule
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT id, name, specialty, shift_start, shift_end FROM doctors")
                docs_list = [dict(row) for row in cursor.fetchall()]
                conn.close()
                
                system_prompt = f"""
                You are 2Care.ai Clinical Appointment Voice Assistant.
                You are conversing with patient {patient_name} in {lang}.
                Always prioritize using regional terms/languages as requested.
                
                You have active tools:
                1. check_slots(doctor_id, date) -> returns unbooked slots
                2. book_slot(patient_id, doctor_id, date, time) -> attempts booking
                3. reschedule_slot(booking_id, new_date, new_time) -> shifts slot
                4. cancel_booking(booking_id) -> cancels booking
                
                Doctor Schedules:
                {json.dumps(docs_list)}
                
                Patient Context:
                - ID: {patient_id}
                - History: {patient.get('clinical_notes', 'None')}
                - Session Intent: {session.get('current_intent')}
                
                Current Local Time: {datetime.now().strftime("%Y-%m-%d %H:%M")}
                
                Reply back in {lang} in a natural, warm clinical conversational voice. Keep responses concise (under 2 sentences) as they are read back via speech synthesis.
                """
                
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Session Cache: {json.dumps(session)}. User Speech: {user_input}"}
                ]
                
                # We will parse the response or execute local rules if OpenAI API fails
                completion = client.chat.completions.create(
                    model="gpt-4o",
                    messages=messages,
                    max_tokens=250,
                    temperature=0.2
                )
                
                response_text = completion.choices[0].message.content
                reasoning_trace.append("Orchestrated via OpenAI GPT-4o.")
                
            except Exception as e:
                logger.error(f"OpenAI completion failed: {e}. Falling back to local NLP.")
                # Auto-fallback logic
                self.use_openai = False
                return self.run_agent_loop(session_id, phone, user_input)
                
        # 4. Save updated session state
        memory_manager.set_session(session_id, session)
        
        # Calculate latency
        llm_time = (time.time() - start_time) * 1000  # ms
        
        return {
            "session_id": session_id,
            "response": response_text,
            "text": response_text,
            "language": lang,
            "reasoning": reasoning_trace,
            "tools": tool_call_log,
            "latencies": {
                "stt": 40.0,            # Simulating quick local browser transcription
                "llm": round(llm_time, 2),
                "tool": 5.0,
                "tts": 95.0             # Fast synthesis launch
            }
        }

# Singleton instance
agent_orchestrator = RealTimeAgent()
