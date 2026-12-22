import json
import random
from typing import Literal, Optional

from fastapi import APIRouter, Header, HTTPException
from google.genai import types

from ai_service import generate_with_retry, get_genai_client
from auth import extract_bearer_token
from database import create_entry_db, get_user_from_token
from schemas import (
    VocabEvaluateAISchema,
    VocabEvaluateRequest,
    VocabEvaluateResponse,
    VocabGenerateRequest,
    VocabGenerateResponse,
)

router = APIRouter(prefix="/api/vocabulary", tags=["Vocabulary Practice"])


def _compute_accuracy_tier(score: int) -> Literal["low", "medium", "standard", "high"]:
    if score >= 85:
        return "high"
    if score >= 65:
        return "standard"
    if score >= 40:
        return "medium"
    return "low"


@router.post("/generate", response_model=VocabGenerateResponse)
async def generate_vocabulary_item(payload: VocabGenerateRequest):
    client = get_genai_client()
    level = payload.cefr_level.strip().upper() or "B1"
    focus_list = [
        f.strip()
        for f in (payload.focus_areas or [])
        if f and f.strip() and f.strip().upper() != "ALL"
    ]
    focus_instruction = (
        f" that specifically practices: {', '.join(focus_list)}"
        if focus_list
        else ""
    )
    default_avoid = ["Echar de menos", "Echar una mano", "Estar sin blanca"]
    recent = [r.strip() for r in (payload.recent_items or []) if r and r.strip()][:12]
    all_avoid = list(dict.fromkeys(default_avoid + recent))
    avoid_instruction = (
        f"\nDo NOT use or repeat any of these Spanish items: {', '.join(all_avoid)}."
    )

    target_type = random.choice(["word", "expression", "phrase"])
    themes = [
        "travel and transportation",
        "work and career",
        "technology and communication",
        "food and cooking",
        "health and well-being",
        "friendship and social life",
        "nature and environment",
        "shopping and money",
        "hobbies and leisure",
        "education and learning",
        "feelings and emotions",
        "daily routines",
        "time and scheduling",
        "weather and seasons",
        "home and living",
        "problem-solving and decisions",
    ]
    chosen_theme = random.choice(themes)
    random_seed = random.randint(1000, 99999)

    system_instruction = (
        "You are an expert bilingual English-Spanish language coach. "
        "Generate ONE meaningful, practical, everyday Spanish word, expression, or short phrase that makes clear sense to a learner for translating into modern, natural English. "
        "Avoid obscure, dated, overly regional, or nonsensical idioms (such as 'estar sin blanca'). "
        "Match the difficulty to the requested CEFR level and focus areas. "
        "The 'hint' must be in simple, neutral English and give context WITHOUT giving away the English translation."
    )
    user_prompt = (
        f"[Variation Seed #{random_seed}] Generate a Spanish {target_type} related to '{chosen_theme}' "
        f"for CEFR Level {level}{focus_instruction}.{avoid_instruction}\n"
        f"- 'spanish_text': Natural Spanish {target_type}.\n"
        f"- 'item_type': '{target_type}'.\n"
        f"- 'hint': Short context hint in simple English.\n"
        f"- 'cefr_level': '{level}'."
    )

    try:
        response = await generate_with_retry(
            client=client,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=VocabGenerateResponse,
                temperature=1.0,
                max_output_tokens=250,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        if not response.text:
            raise ValueError("Empty response from Gemini model.")
        data = json.loads(response.text)
        data["cefr_level"] = level
        return VocabGenerateResponse(**data)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate vocabulary item: {str(exc)}",
        ) from exc


@router.post("/evaluate", response_model=VocabEvaluateResponse)
async def evaluate_vocabulary_item(
    payload: VocabEvaluateRequest,
    authorization: Optional[str] = Header(default=None),
):
    client = get_genai_client()
    level = payload.cefr_level.strip().upper() or "B1"
    user_translation = payload.user_translation.strip()

    if not payload.skipped and not user_translation:
        raise HTTPException(
            status_code=400,
            detail="Please enter an English translation or click 'I don't know'.",
        )

    if payload.skipped:
        system_instruction = (
            "You are a supportive English coach. The learner skipped translating a Spanish item into English. "
            "Provide the most common, modern, natural English translation accepted by standard English academies "
            "(avoid dated idioms like 'to rain cats and dogs'; prefer everyday phrasing like \"It's pouring\" or \"It's pouring down\"), "
            "and a short, clear explanation in simple English. Set score to 0."
        )
        user_prompt = (
            f"Spanish text (CEFR {level}): {payload.spanish_text}\n"
            "Return score = 0, expected_translation (common, modern, natural English), and brief feedback explaining its meaning and usage."
        )
    else:
        system_instruction = (
            "You are an accurate, fair English-Spanish translation evaluator for English learners. "
            "Grade how accurately and naturally the learner translated the Spanish text into English on a 0-100 scale. "
            "Accept valid synonymous translations when natural and accurate. For expected_translation, always provide "
            "common, modern, everyday English accepted by standard English academies (avoid dated idioms like 'to rain cats and dogs'; "
            "prefer natural phrasing like \"It's pouring\"). Keep feedback concise, neutral, and easy to understand."
        )
        user_prompt = (
            f"CEFR Level: {level}\n"
            f"Spanish text: {payload.spanish_text}\n"
            f"Learner's English translation: {user_translation}\n"
            "Return score (0-100), expected_translation (most natural English version), and concise feedback."
        )

    try:
        response = await generate_with_retry(
            client=client,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=VocabEvaluateAISchema,
                temperature=0.2,
                max_output_tokens=350,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        if not response.text:
            raise ValueError("Empty response from Gemini model.")
        data = json.loads(response.text)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to evaluate vocabulary translation: {str(exc)}",
        ) from exc

    score = 0 if payload.skipped else max(0, min(100, int(data.get("score", 0))))
    accuracy = _compute_accuracy_tier(score)
    expected_translation = data.get("expected_translation", "")
    feedback = data.get("feedback", "")

    saved_entry = None
    token = extract_bearer_token(authorization)
    if token:
        try:
            user = await get_user_from_token(token)
            user_id = user.get("id")
            if user_id:
                word_count = len(user_translation.split()) if user_translation else 0
                record = {
                    "user_id": user_id,
                    "title": f"Vocab: {payload.spanish_text[:60]}",
                    "topic": "Vocabulary Practice",
                    "prompt_question": payload.spanish_text,
                    "original_text": user_translation or "(Skipped — I don't know)",
                    "enhanced_text": expected_translation,
                    "word_count": word_count,
                    "score": score,
                    "cefr_level": level,
                    "rubric": {
                        "entry_type": "vocabulary",
                        "accuracy": accuracy,
                        "feedback": feedback,
                        "skipped": payload.skipped,
                    },
                    "corrections": [],
                    "status": "reviewed",
                }
                saved_entry = await create_entry_db(record)
        except Exception as db_exc:
            print(f"Warning: failed to persist vocabulary entry to MariaDB: {db_exc}", flush=True)

    return VocabEvaluateResponse(
        score=score,
        accuracy=accuracy,
        expected_translation=expected_translation,
        feedback=feedback,
        saved_entry=saved_entry,
    )
