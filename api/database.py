import sqlite3
import os
import shutil
from datetime import datetime, timedelta

IS_VERCEL = "VERCEL" in os.environ
ORIGINAL_DB_PATH = os.path.join(os.path.dirname(__file__), "appointments.db")

if IS_VERCEL:
    DB_PATH = "/tmp/appointments.db"
    if not os.path.exists(DB_PATH) and os.path.exists(ORIGINAL_DB_PATH):
        try:
            shutil.copy2(ORIGINAL_DB_PATH, DB_PATH)
        except Exception as e:
            print(f"Failed to copy DB to /tmp: {e}")
else:
    DB_PATH = ORIGINAL_DB_PATH

def get_db_connection():
    if IS_VERCEL and not os.path.exists(DB_PATH) and os.path.exists(ORIGINAL_DB_PATH):
        try:
            shutil.copy2(ORIGINAL_DB_PATH, DB_PATH)
        except Exception as e:
            print(f"Failed to copy DB on get_connection: {e}")
            
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create Patients Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT UNIQUE NOT NULL,
        preferred_language TEXT DEFAULT 'English',
        history TEXT
    )
    """)
    
    # Create Doctors Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        specialty TEXT NOT NULL,
        shift_start TEXT NOT NULL, -- "HH:MM"
        shift_end TEXT NOT NULL    -- "HH:MM"
    )
    """)
    
    # Create Appointments Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL,
        doctor_id INTEGER NOT NULL,
        date TEXT NOT NULL,        -- "YYYY-MM-DD"
        time TEXT NOT NULL,        -- "HH:MM"
        status TEXT NOT NULL,      -- "confirmed", "rescheduled", "cancelled"
        FOREIGN KEY (patient_id) REFERENCES patients(id),
        FOREIGN KEY (doctor_id) REFERENCES doctors(id)
    )
    """)
    
    conn.commit()
    seed_data(conn)
    conn.close()

def seed_data(conn):
    cursor = conn.cursor()
    
    # Check if doctors are already seeded
    cursor.execute("SELECT COUNT(*) FROM doctors")
    if cursor.fetchone()[0] == 0:
        doctors = [
            ("Dr. Sharma", "Cardiologist", "09:00", "13:00"),
            ("Dr. Patel", "Dermatologist", "14:00", "18:00"),
            ("Dr. Krishnan", "General Physician", "10:00", "17:00")
        ]
        cursor.executemany(
            "INSERT INTO doctors (name, specialty, shift_start, shift_end) VALUES (?, ?, ?, ?)",
            doctors
        )
        
    # Check if patients are already seeded
    cursor.execute("SELECT COUNT(*) FROM patients")
    if cursor.fetchone()[0] == 0:
        patients = [
            ("Rahul Kumar", "+919876543210", "Hindi", "Awaiting cardiology checkup, history of mild hypertension."),
            ("Priya Subramanian", "+918765432109", "Tamil", "Requires acne follow-up treatment. Sensitive skin history."),
            ("Amit Singh", "+917654321098", "English", "General routine assessment. Prefers mid-day consultation.")
        ]
        cursor.executemany(
            "INSERT INTO patients (name, phone, preferred_language, history) VALUES (?, ?, ?, ?)",
            patients
        )
        
    # Seed default appointments for tomorrow to act as scheduling conflicts
    cursor.execute("SELECT COUNT(*) FROM appointments")
    if cursor.fetchone()[0] == 0:
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        
        # We pre-book:
        # Dr. Sharma (Cardiologist) tomorrow at 10:00
        # Dr. Patel (Dermatologist) tomorrow at 15:00
        cursor.execute("SELECT id FROM doctors WHERE name = 'Dr. Sharma'")
        sharma_id = cursor.fetchone()[0]
        
        cursor.execute("SELECT id FROM doctors WHERE name = 'Dr. Patel'")
        patel_id = cursor.fetchone()[0]
        
        cursor.execute("SELECT id FROM patients WHERE name = 'Rahul Kumar'")
        rahul_id = cursor.fetchone()[0]
        
        cursor.execute("SELECT id FROM patients WHERE name = 'Priya Subramanian'")
        priya_id = cursor.fetchone()[0]
        
        appointments = [
            (rahul_id, sharma_id, tomorrow, "10:00", "confirmed"),
            (priya_id, patel_id, tomorrow, "15:00", "confirmed")
        ]
        cursor.executemany(
            "INSERT INTO appointments (patient_id, doctor_id, date, time, status) VALUES (?, ?, ?, ?, ?)",
            appointments
        )
        
    conn.commit()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully!")
