import json
import random
from typing import Optional

from fastapi import APIRouter, Header, HTTPException
from google.genai import types

from ai_service import generate_with_retry, get_genai_client, load_system_prompt
from auth import extract_bearer_token
from database import create_entry_db, get_user_from_token
from schemas import (
    EvaluateAISchema,
    EvaluateRequest,
    EvaluateResponse,
    GeneratePromptRequest,
    GeneratePromptResponse,
    GenerateQuizRequest,
    GenerateQuizResponse,
)

router = APIRouter(prefix="/api", tags=["Writing & Quiz AI"])


@router.post("/generate-prompt", response_model=GeneratePromptResponse)
async def generate_prompt(payload: GeneratePromptRequest):
    client = get_genai_client()
    level = payload.cefr_level.strip().upper()
    topic_clean = payload.topic.strip() if payload.topic else ""
    if topic_clean.lower() in ("daily lifestyle", "lifestyle"):
        topic_instruction = (
            "focusing on 'Daily Lifestyle' — ask a natural, relatable question where the learner can talk about "
            "their daily routine, what they did earlier today, what they are doing right now, or what they plan to do later today"
        )
    elif topic_clean:
        topic_instruction = f"focusing on the topic '{topic_clean}'"
    else:
        topic_instruction = (
            "choosing an engaging, relevant modern topic (e.g., Daily Lifestyle, Work & Career, Technology, Travel, Culture, Environment, or Education)"
        )

    system_instruction = (
        "You are an expert English Writing Professor designing a daily writing prompt for an English learner. "
        "All fields in your response (topic, suggested_title, question, tips) MUST be written in clear, natural English. "
        "Tailor the complexity of the question and the suggested vocabulary/grammar tips to the requested CEFR level. "
        "Set min_words to 15 as the minimum required words to submit, while encouraging a full response."
    )

    focus_list = [f.strip() for f in (payload.focus_areas or []) if f and f.strip() and f.strip().upper() != "ALL"]
    focus_instruction = (
        f"\n- Target practice focus: Design the prompt and tips so the learner naturally practices: {', '.join(focus_list)}."
        if focus_list
        else ""
    )
    random_seed = random.randint(1000, 99999)
    angles = [
        "a recent personal experience",
        "a practical everyday decision",
        "a change in habits or routine",
        "comparing two real-life options",
        "a memorable conversation or moment",
        "a future plan or personal goal",
        "an unexpected challenge and how to handle it",
        "a favorite place, activity, or tradition",
    ]
    chosen_angle = random.choice(angles)
    avoid_prev = (
        f"\n- Do NOT repeat or closely paraphrase this previous question: {payload.previous_question.strip()}"
        if payload.previous_question and payload.previous_question.strip()
        else ""
    )

    user_prompt = (
        f"[Variation Seed #{random_seed}] Create a fresh, distinct daily English writing prompt for CEFR Level {level}, "
        f"{topic_instruction}, framed around {chosen_angle}.{focus_instruction}{avoid_prev}\n"
        f"- 'topic': A concise, editorial-style topic category in English.\n"
        f"- 'suggested_title': A short, natural, engaging essay title in English (3 to 7 words) that fits this prompt and level {level}.\n"
        f"- 'question': A clear, thought-provoking writing prompt question suitable for level {level}.\n"
        f"- 'min_words': Set to 15.\n"
        f"- 'tips': Exactly 3 actionable writing tips in simple English (e.g., useful connectors, target grammar structures, or key vocabulary for this prompt)."
    )

    try:
        response = await generate_with_retry(
            client=client,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=GeneratePromptResponse,
                temperature=0.95,
                max_output_tokens=500,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        if not response.text:
            raise ValueError("Empty response from Gemini model.")
        data = json.loads(response.text)
        return GeneratePromptResponse(**data)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate writing prompt: {str(exc)}",
        ) from exc


@router.post("/evaluate", response_model=EvaluateResponse)
async def evaluate_writing(
    payload: EvaluateRequest,
    authorization: Optional[str] = Header(default=None),
):
    user_text = payload.user_text.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="user_text cannot be empty.")

    client = get_genai_client()
    system_instruction = load_system_prompt()

    target_level = (payload.cefr_level or "B1").strip().upper()
    focus_list = [f.strip() for f in (payload.focus_areas or []) if f and f.strip() and f.strip().upper() != "ALL"]
    focus_note = f" | Focus Areas: {', '.join(focus_list)}" if focus_list else ""

    evaluation_input = (
        f"### Target CEFR Level: {target_level} | Topic: {payload.topic or 'General'}{focus_note}\n"
        f"### Writing Prompt Question:\n{payload.prompt_question}\n\n"
        f"### Student's Original Text (`user_text`):\n{user_text}\n\n"
        "### Reminder of Critical Rules:\n"
        "1. Every `original_snippet` MUST be an exact, character-by-character substring of `user_text` above.\n"
        "2. Every `corrected_snippet` MUST be an exact, character-by-character substring of your `enhanced_text`.\n"
        "3. Every `explanation` MUST be 1 concise sentence in simple, clear English."
    )

    try:
        response = await generate_with_retry(
            client=client,
            contents=evaluation_input,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=EvaluateAISchema,
                temperature=0.2,
                max_output_tokens=1300,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        if not response.text:
            raise ValueError("Empty response from Gemini model.")
        data = json.loads(response.text)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to evaluate writing: {str(exc)}",
        ) from exc

    saved_entry = None
    token = extract_bearer_token(authorization)
    if token:
        try:
            user = await get_user_from_token(token)
            user_id = user.get("id")
            if user_id:
                word_count = len(user_text.split())
                rubric_payload = dict(data.get("rubric") or {})
                rubric_payload["is_default_prompt"] = bool(payload.is_default_prompt)
                if isinstance(data.get("quiz_questions"), list):
                    rubric_payload["quiz_questions"] = data["quiz_questions"]
                record = {
                    "user_id": user_id,
                    "title": payload.title or payload.topic or "Writing Practice",
                    "topic": payload.topic or "General",
                    "prompt_question": payload.prompt_question,
                    "original_text": user_text,
                    "enhanced_text": data.get("enhanced_text"),
                    "word_count": word_count,
                    "score": data.get("score"),
                    "cefr_level": data.get("cefr_level"),
                    "rubric": rubric_payload,
                    "corrections": data.get("corrections"),
                    "status": "reviewed",
                }
                saved_entry = await create_entry_db(record)
        except Exception as db_exc:
            print(f"Warning: failed to persist evaluated entry to MariaDB: {db_exc}", flush=True)

    return EvaluateResponse(**data, saved_entry=saved_entry)


@router.post("/quiz/generate", response_model=GenerateQuizResponse)
async def generate_feedback_quiz(payload: GenerateQuizRequest):
    client = get_genai_client()
    level = (payload.cefr_level or "B1").strip().upper()
    corrections_summary = []
    for item in (payload.corrections or [])[:6]:
        if not isinstance(item, dict):
            continue
        orig = str(item.get("original_snippet", "")).strip()
        corr = str(item.get("corrected_snippet", "")).strip()
        expl = str(item.get("explanation", "")).strip()
        cat = str(item.get("category", "")).strip()
        if orig or corr or expl:
            corrections_summary.append(
                f"- [{cat or 'Language'}] '{orig}' -> '{corr}' ({expl})"
            )

    feedback_block = (
        "\n".join(corrections_summary)
        if corrections_summary
        else "No major errors found; test natural grammar, vocabulary, and cohesion related to the prompt."
    )

    system_instruction = (
        "You are an English coach creating a quick 5-question multiple-choice practice quiz. "
        "Base the 5 questions on the Daily Practice prompt and the feedback given to the learner. "
        "Use clear, simple, modern standard English. Return all 5 questions with their correct answers and short feedback."
    )
    user_prompt = (
        f"CEFR Level: {level} | Topic: {payload.topic or 'General'}\n"
        f"Daily Practice Question: {payload.prompt_question}\n\n"
        f"Feedback & Corrections Given to Learner:\n{feedback_block}\n\n"
        "Generate exactly 5 concise multiple-choice questions (id 1..5). "
        "Each question must have: 'id', 'topic', 'question', 3 options ('a', 'b', 'c' labeled 'A) ...', 'B) ...', 'C) ...'), "
        "'correct' ('a', 'b', or 'c'), 'successMsg' (1 short sentence), and 'errorMsg' (1 short sentence)."
    )

    try:
        response = await generate_with_retry(
            client=client,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=GenerateQuizResponse,
                temperature=0.5,
                max_output_tokens=1100,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        if not response.text:
            raise ValueError("Empty response from Gemini model.")
        data = json.loads(response.text)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate quiz questions: {str(exc)}",
        ) from exc

    return GenerateQuizResponse(**data)
