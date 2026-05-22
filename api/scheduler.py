from datetime import datetime, timedelta
from api.database import get_db_connection

SLOT_DURATION_MINUTES = 30

def generate_slots(start_str, end_str):
    """Generate list of HH:MM slot starts within shift times."""
    slots = []
    current = datetime.strptime(start_str, "%H:%M")
    end = datetime.strptime(end_str, "%H:%M")
    
    while current + timedelta(minutes=SLOT_DURATION_MINUTES) <= end:
        slots.append(current.strftime("%H:%M"))
        current += timedelta(minutes=SLOT_DURATION_MINUTES)
    return slots

def get_available_slots(doctor_id, date_str):
    """
    Get all unbooked future slots for a doctor on a specific date.
    date_str format: YYYY-MM-DD
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Fetch doctor details
    cursor.execute("SELECT id, name, specialty, shift_start, shift_end FROM doctors WHERE id = ?", (doctor_id,))
    doctor = cursor.fetchone()
    if not doctor:
        conn.close()
        return []
        
    shift_start = doctor["shift_start"]
    shift_end = doctor["shift_end"]
    
    # Generate all baseline slots
    all_slots = generate_slots(shift_start, shift_end)
    
    # 2. Fetch existing confirmed bookings
    cursor.execute("""
        SELECT time FROM appointments 
        WHERE doctor_id = ? AND date = ? AND status IN ('confirmed', 'rescheduled')
    """, (doctor_id, date_str))
    
    booked_times = {row["time"] for row in cursor.fetchall()}
    
    # 3. Filter out booked slots
    available = [slot for slot in all_slots if slot not in booked_times]
    
    # 4. Filter out past slots if the target date is today
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    if date_str == today_str:
        current_time_str = now.strftime("%H:%M")
        available = [slot for slot in available if slot > current_time_str]
    elif date_str < today_str:
        # Cannot book past dates
        available = []
        
    conn.close()
    return available

def book_appointment(patient_id, doctor_id, date_str, time_str):
    """
    Attempt to book a slot. Returns (success_bool, message, details_dict)
    """
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    current_time_str = now.strftime("%H:%M")
    
    # 1. Validate date
    if date_str < today_str:
        return False, "Cannot book appointments in the past.", {}
        
    # 2. Validate time if today
    if date_str == today_str and time_str <= current_time_str:
        return False, "Selected time slot has already passed.", {}
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 3. Validate doctor existence and shift timings
    cursor.execute("SELECT name, shift_start, shift_end FROM doctors WHERE id = ?", (doctor_id,))
    doctor = cursor.fetchone()
    if not doctor:
        conn.close()
        return False, "Doctor not found.", {}
        
    # Is slot within shifts?
    requested_time = datetime.strptime(time_str, "%H:%M")
    shift_start = datetime.strptime(doctor["shift_start"], "%H:%M")
    shift_end = datetime.strptime(doctor["shift_end"], "%H:%M")
    
    if not (shift_start <= requested_time < shift_end):
        conn.close()
        return False, f"Selected slot {time_str} is outside the doctor's shift of {doctor['shift_start']} to {doctor['shift_end']}.", {}
        
    # 4. Check for double booking
    cursor.execute("""
        SELECT id FROM appointments 
        WHERE doctor_id = ? AND date = ? AND time = ? AND status IN ('confirmed', 'rescheduled')
    """, (doctor_id, date_str, time_str))
    
    existing = cursor.fetchone()
    if existing:
        # Conflict exists! Suggest alternatives
        available_slots = get_available_slots(doctor_id, date_str)
        conn.close()
        
        # Suggest 3 nearest alternatives
        requested_minutes = requested_time.hour * 60 + requested_time.minute
        alternatives = sorted(
            available_slots,
            key=lambda slot: abs((int(slot.split(":")[0]) * 60 + int(slot.split(":")[1])) - requested_minutes)
        )[:3]
        
        return False, "Selected time slot is already booked.", {"alternatives": alternatives}
        
    # 5. Perfect! Insert the booking
    cursor.execute("""
        INSERT INTO appointments (patient_id, doctor_id, date, time, status)
        VALUES (?, ?, ?, ?, 'confirmed')
    """, (patient_id, doctor_id, date_str, time_str))
    
    booking_id = cursor.lastrowid
    conn.commit()
    
    # Fetch details for confirmation response
    cursor.execute("SELECT name FROM patients WHERE id = ?", (patient_id,))
    patient_name = cursor.fetchone()["name"]
    
    conn.close()
    
    return True, "Appointment successfully booked!", {
        "booking_id": booking_id,
        "patient_name": patient_name,
        "doctor_name": doctor["name"],
        "date": date_str,
        "time": time_str
    }

def reschedule_appointment(appointment_id, new_date_str, new_time_str):
    """
    Attempt to reschedule an existing appointment. Returns (success_bool, message, details)
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Fetch current appointment details
    cursor.execute("SELECT patient_id, doctor_id, status FROM appointments WHERE id = ?", (appointment_id,))
    appointment = cursor.fetchone()
    if not appointment:
        conn.close()
        return False, "Appointment not found.", {}
        
    patient_id = appointment["patient_id"]
    doctor_id = appointment["doctor_id"]
    
    # 2. Check availability for new slot
    available = get_available_slots(doctor_id, new_date_str)
    
    if new_time_str not in available:
        # Suggest alternatives
        requested_time = datetime.strptime(new_time_str, "%H:%M")
        requested_minutes = requested_time.hour * 60 + requested_time.minute
        alternatives = sorted(
            available,
            key=lambda slot: abs((int(slot.split(":")[0]) * 60 + int(slot.split(":")[1])) - requested_minutes)
        )[:3]
        conn.close()
        return False, "Requested time slot is unavailable.", {"alternatives": alternatives}
        
    # 3. Update slot and status to 'rescheduled'
    cursor.execute("""
        UPDATE appointments 
        SET date = ?, time = ?, status = 'rescheduled'
        WHERE id = ?
    """, (new_date_str, new_time_str, appointment_id))
    
    conn.commit()
    
    # Fetch details
    cursor.execute("SELECT name FROM doctors WHERE id = ?", (doctor_id,))
    doctor_name = cursor.fetchone()["name"]
    cursor.execute("SELECT name FROM patients WHERE id = ?", (patient_id,))
    patient_name = cursor.fetchone()["name"]
    conn.close()
    
    return True, "Appointment successfully rescheduled!", {
        "booking_id": appointment_id,
        "patient_name": patient_name,
        "doctor_name": doctor_name,
        "date": new_date_str,
        "time": new_time_str
    }

def cancel_appointment(appointment_id):
    """
    Cancel an appointment.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT id, patient_id, doctor_id, date, time FROM appointments WHERE id = ?", (appointment_id,))
    app = cursor.fetchone()
    if not app:
        conn.close()
        return False, "Appointment not found.", {}
        
    cursor.execute("UPDATE appointments SET status = 'cancelled' WHERE id = ?", (appointment_id,))
    conn.commit()
    
    cursor.execute("SELECT name FROM doctors WHERE id = ?", (app["doctor_id"],))
    doctor_name = cursor.fetchone()["name"]
    
    conn.close()
    
    return True, "Appointment successfully cancelled.", {
        "booking_id": appointment_id,
        "doctor_name": doctor_name,
        "date": app["date"],
        "time": app["time"]
    }
