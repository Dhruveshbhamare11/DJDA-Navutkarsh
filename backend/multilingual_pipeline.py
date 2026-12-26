"""Multilingual routing pipeline for chosen Hindi ('hi') and Marathi ('mr') chats."""

from __future__ import annotations

from typing import Optional

from backend.collisions import resolve_question
from backend.feature_flags import is_feature_enabled
from backend.multilingual_copy import get_lang_text
from backend.protection import compute_protection
from backend.routing import choose_lane
from backend.schemas import RouteResponse
from backend.security import mask_secrets
from backend.translate import (
    has_devanagari,
    has_multilingual_red_word,
    normalize_chat_language,
    translate_to_english,
)


def route_multilingual_message(
    masked: str,
    language: str,
    predictor,
    replies_store,
    auto_threshold: Optional[float],
    has_red_word_fn,
) -> Optional[RouteResponse]:
    """Handle Devanagari messages when customer selected Hindi ('hi') or Marathi ('mr').

    Returns None when standard English/Hinglish pipeline should run instead.
    """
    lang = normalize_chat_language(language)
    if lang not in ("hi", "mr") or not has_devanagari(masked):
        return None

    # Check red words on original Devanagari text BEFORE translation so safety never depends on MT.
    orig_red = has_multilingual_red_word(masked, lang) or has_red_word_fn(masked)

    # Degrade safely to human (or red if urgent keyword matched) if translation is off or fails.
    if not is_feature_enabled("multilingual") or predictor.is_safe_mode:
        lane = "red" if orig_red else "human"
        desk = "Fraud and security" if orig_red else "Cards"
        reason = (
            "Original text matched urgent safety keyword while translation is off/unavailable."
            if orig_red
            else "Translation is off or Safe Mode is active; routed to human specialist."
        )
        return RouteResponse(
            lane=lane,
            intent="unknown",
            desk=desk,
            reply=get_lang_text(lang, "red_reply" if orig_red else "fallback_human_reply"),
            options=[],
            safe_mode=predictor.is_safe_mode,
            not_understood=False,
            protection=compute_protection() if orig_red else None,
            helper_card={
                "message": masked,
                "top3": [],
                "shortlist_size": 0,
                "desk_confidence": 0.0,
                "urgency": "high" if orig_red else "normal",
                "reason": reason,
                "language": lang,
                "original_message": masked,
                "translated_message": None,
            },
        )

    try:
        translated = mask_secrets(translate_to_english(masked, lang))
    except Exception as exc:
        lane = "red" if orig_red else "human"
        desk = "Fraud and security" if orig_red else "Cards"
        return RouteResponse(
            lane=lane,
            intent="unknown",
            desk=desk,
            reply=get_lang_text(lang, "red_reply" if orig_red else "fallback_human_reply"),
            options=[],
            safe_mode=False,
            not_understood=False,
            protection=compute_protection() if orig_red else None,
            helper_card={
                "message": masked,
                "top3": [],
                "shortlist_size": 0,
                "desk_confidence": 0.0,
                "urgency": "high" if orig_red else "normal",
                "reason": f"Translation failed ({exc}); routed safely to {desk}.",
                "language": lang,
                "original_message": masked,
                "translated_message": None,
            },
        )

    # Re-check red words on the English translation before DistilBERT classification.
    trans_red = has_red_word_fn(translated)
    probs = predictor.predict_probs(translated)
    default_auto = float(predictor.cutoffs.get("auto_desk_conf", 0.90))
    threshold = default_auto if auto_threshold is None else auto_threshold
    decision = choose_lane(
        translated, probs, qhat=predictor.qhat, auto_threshold=threshold, cutoffs=predictor.cutoffs
    )

    if orig_red or trans_red or decision["lane"] == "red":
        lane = "red"
        desk = "Fraud and security"
        urgency = "high"
        reply = get_lang_text(lang, "red_reply")
        options = []
        reason = (
            "Urgent safety keyword detected on original message before translation."
            if orig_red
            else decision["reason"]
        )
    elif decision["lane"] in ("auto", "question"):
        # Translated messages are never auto-routed; ask customer to confirm.
        lane = "question"
        desk = decision["desk"]
        urgency = "normal"
        reply = get_lang_text(lang, "question_prompt")
        shortlist = decision["shortlist"] or [decision["intent"]]
        resolved = resolve_question(shortlist, replies_store)
        options = [opt for opt in resolved["options"] if opt["intent"] != "none_of_these"]
        options.append({"intent": "none_of_these", "label": get_lang_text(lang, "none_of_these")})
        reason = f"Translated ({lang}->en); confirmation required before routing."
    else:
        lane = "human"
        desk = decision["desk"]
        urgency = decision["urgency"]
        reply = get_lang_text(lang, "human_reply")
        options = []
        reason = f"Translated ({lang}->en); routed to human review."

    return RouteResponse(
        lane=lane,
        intent=decision["intent"],
        desk=desk,
        reply=reply,
        options=options,
        safe_mode=False,
        not_understood=False,
        protection=compute_protection() if lane == "red" else None,
        helper_card={
            "message": masked,
            "top3": [{"intent": n, "prob": round(p, 4)} for n, p in decision["top3"]],
            "shortlist_size": len(decision["shortlist"]),
            "desk_confidence": decision["desk_confidence"],
            "urgency": urgency,
            "reason": reason,
            "language": lang,
            "original_message": masked,
            "translated_message": translated,
        },
    )
