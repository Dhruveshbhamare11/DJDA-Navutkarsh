"""Hand-written fixed replies, questions, and buttons for English, Hindi, and Marathi.

Never machine-translated; reviewed by a teammate who speaks each language.
"""

from __future__ import annotations

MULTILINGUAL_COPY: dict[str, dict] = {
    "en": {
        "red_reply": "We have flagged this as urgent for our Fraud and Security specialists. A human team member is reviewing your message right away—please do not share any PIN or OTP.",
        "human_reply": "A human support specialist is reviewing your message so we can assist you accurately.",
        "question_prompt": "To make sure we route you to the right team, please confirm which option fits best:",
        "none_of_these": "None of these — talk to a human",
        "fallback_human_reply": "Translation is unavailable right now, so a human specialist who can read your message will review it.",
    },
    "hi": {
        "red_reply": "हमने आपके संदेश को धोखाधड़ी और सुरक्षा विशेषज्ञों के लिए ज़रूरी (Red Alert) चिह्नित किया है। हमारे टीम सदस्य अभी जाँच कर रहे हैं—कृपया कोई भी PIN या OTP साझा न करें।",
        "human_reply": "हमारे सहायता विशेषज्ञ आपके संदेश की समीक्षा कर रहे हैं ताकि आपको सही मदद मिल सके।",
        "question_prompt": "सही टीम तक पहुँचाने के लिए, कृपया नीचे दिए गए विकल्पों में से पुष्टि करें:",
        "none_of_these": "इनमें से कोई नहीं — मानव सहायता से बात करें",
        "fallback_human_reply": "अभी अनुवाद उपलब्ध नहीं है, इसलिए आपका संदेश सीधे हमारी सहायता टीम को भेजा गया है।",
    },
    "mr": {
        "red_reply": "आम्ही तुमचा संदेश फसवणूक आणि सुरक्षा तज्ज्ञांकडे तातडीने (Red Alert) पाठवला आहे. आमची टीम आत्ताच तपासत आहे—कृपया कोणताही PIN किंवा OTP शेअर करू नका.",
        "human_reply": "तुम्हाला अचूक मदत मिळावी म्हणून आमचे ग्राहक सहाय्य तज्ज्ञ तुमचा संदेश तपासत आहेत.",
        "question_prompt": "योग्य टीमकडे पाठवण्यासाठी, कृपया खालीलपैकी योग्य पर्याय निवडा:",
        "none_of_these": "यापैकी काहीही नाही — तज्ज्ञांशी बोला",
        "fallback_human_reply": "सध्या भाषांतर उपलब्ध नाही, त्यामुळे तुमचा संदेश थेट आमच्या सहाय्य टीमकडे पाठवला आहे.",
    },
}


def get_lang_text(language: str, key: str) -> str:
    """Return hand-written copy for 'en', 'hi', or 'mr'."""
    lang = language if language in MULTILINGUAL_COPY else "en"
    return MULTILINGUAL_COPY[lang].get(key, MULTILINGUAL_COPY["en"][key])
