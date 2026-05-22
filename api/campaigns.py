from datetime import datetime, timedelta

# Outbound campaign templates
CAMPAIGNS = {
    "vac_reminder": {
        "id": "vac_reminder",
        "name": "Child Vaccination Campaign",
        "description": "Routine polio/BCG vaccination reminders for toddlers.",
        "templates": {
            "English": "Hello {name}, this is a reminder from 2Care Clinics. Your vaccination session is due this week. Would you like to schedule an appointment with Dr. Krishnan, our General Physician, for tomorrow?",
            "Hindi": "नमस्ते {name}, यह 2Care क्लीनिक की ओर से एक अनुस्मारक है। आपकी टीकाकरण अवधि इस सप्ताह देय है। क्या आप कल हमारे जनरल फिजिशियन डॉ. कृष्णन के साथ अपॉइंटमेंट बुक करना चाहेंगे?",
            "Tamil": "வணக்கம் {name}, இது 2Care கிளினிக்ஸின் நினைவூட்டல். இந்த வாரம் உங்கள் தடுப்பூசி செலுத்த வேண்டியுள்ளது. நாளை எங்கள் பொது மருத்துவர் டாக்டர் கிருஷ்ணனை சந்திக்க அப்பாயிண்ட்மெண்ட் முன்பதிவு செய்ய விரும்புகிறீர்களா?"
        }
    },
    "cardio_followup": {
        "id": "cardio_followup",
        "name": "Cardiology Follow-up Review",
        "description": "Post-discharge feedback and BP reviews for cardiac patients.",
        "templates": {
            "English": "Hello {name}, Dr. Sharma, your Cardiologist, has requested a blood pressure follow-up assessment. Are you free to consult him tomorrow morning at 10 AM?",
            "Hindi": "नमस्ते {name}, आपके हृदय रोग विशेषज्ञ डॉ. शर्मा ने रक्तचाप अनुवर्ती मूल्यांकन का अनुरोध किया है। क्या आप कल सुबह 10 बजे उनसे परामर्श करने के लिए स्वतंत्र हैं?",
            "Tamil": "வணக்கம் {name}, உங்கள் கார்டியாலஜிஸ்ட் டாக்டர் ஷர்மா இரத்த அழுத்த பரிசோதனைக்காக உங்களை அழைக்கச் சொல்லியுள்ளார். நாளை காலை 10 மணிக்கு அவரை சந்திக்க உங்களுக்கு நேரம் இருக்குமா?"
        }
    },
    "skin_care": {
        "id": "skin_care",
        "name": "Dermatology Acne Follow-up",
        "description": "Acne progress check-ins with Dr. Patel.",
        "templates": {
            "English": "Hello {name}, this is a quick follow-up from Dr. Patel regarding your skin therapy. Would you like to schedule a slot to review your progress tomorrow afternoon?",
            "Hindi": "नमस्ते {name}, आपके त्वचा उपचार के संबंध में डॉ. पटेल की ओर से यह एक त्वरित अनुवर्ती कॉल है। क्या आप कल दोपहर अपनी प्रगति की समीक्षा के लिए अपॉइंटमेंट तय करना चाहेंगे?",
            "Tamil": "வணக்கம் {name}, உங்கள் தோல் சிகிச்சை குறித்து டாக்டர் படேலின் விரைவான நினைவூட்டல் அழைப்பு இது. நாளை மதியம் உங்கள் சிகிச்சையின் முன்னேற்றத்தை மதிப்பாய்வு செய்ய அப்பாயிண்ட்மெண்ட் பதிவு செய்யலாமா?"
        }
    }
}

# Patients pre-seeded in campaigns for simulation
CAMPAIGN_PATIENTS = [
    {
        "phone": "+919876543210",
        "name": "Rahul Kumar",
        "campaign_id": "cardio_followup",
        "language": "Hindi",
        "status": "pending"
    },
    {
        "phone": "+918765432109",
        "name": "Priya Subramanian",
        "campaign_id": "skin_care",
        "language": "Tamil",
        "status": "pending"
    },
    {
        "phone": "+917654321098",
        "name": "Amit Singh",
        "campaign_id": "vac_reminder",
        "language": "English",
        "status": "pending"
    }
]

def get_outbound_greeting(campaign_id: str, phone: str) -> str:
    """Generate dynamic welcome greeting when outbound call connects."""
    campaign = CAMPAIGNS.get(campaign_id)
    if not campaign:
        return "Hello, this is a call from 2Care AI Healthcare Platform. We are calling you for a wellness follow-up assessment."
        
    # Find patient
    patient_name = "Patient"
    lang = "English"
    for p in CAMPAIGN_PATIENTS:
        if p["phone"] == phone:
            patient_name = p["name"]
            lang = p["language"]
            break
            
    template = campaign["templates"].get(lang, campaign["templates"]["English"])
    return template.format(name=patient_name)
