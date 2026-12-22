from typing import Optional

from fastapi import APIRouter, Header, HTTPException

from auth import require_bearer_token
from database import (
    create_entry_db,
    delete_entry_db,
    get_user_from_token,
    list_entries_db,
    update_entry_quiz_db,
)
from schemas import CreateEntryRequest, UpdateEntryQuizRequest

router = APIRouter(prefix="/api/entries", tags=["Writing Entries"])


@router.get("")
async def list_entries(authorization: Optional[str] = Header(default=None)):
    token = require_bearer_token(authorization)
    user = await get_user_from_token(token)
    rows = await list_entries_db(user["id"])
    return {"entries": rows}


@router.post("")
async def create_entry(
    payload: CreateEntryRequest,
    authorization: Optional[str] = Header(default=None),
):
    token = require_bearer_token(authorization)
    user = await get_user_from_token(token)

    record = {
        "user_id": user["id"],
        "title": payload.title or payload.topic or "Untitled Draft",
        "topic": payload.topic,
        "prompt_question": payload.prompt_question,
        "original_text": payload.original_text,
        "enhanced_text": payload.enhanced_text,
        "word_count": payload.word_count,
        "score": payload.score,
        "cefr_level": payload.cefr_level,
        "rubric": payload.rubric,
        "corrections": payload.corrections,
        "status": payload.status,
    }
    entry = await create_entry_db(record)
    return {"entry": entry}


@router.delete("/{entry_id}")
async def delete_entry(
    entry_id: str,
    authorization: Optional[str] = Header(default=None),
):
    token = require_bearer_token(authorization)
    user = await get_user_from_token(token)
    await delete_entry_db(entry_id, user["id"])
    return {"deleted": True, "id": entry_id}


@router.patch("/{entry_id}/quiz")
async def update_entry_quiz(
    entry_id: str,
    payload: UpdateEntryQuizRequest,
    authorization: Optional[str] = Header(default=None),
):
    token = require_bearer_token(authorization)
    user = await get_user_from_token(token)
    quiz_result = {
        "correct": payload.correct,
        "total": payload.total,
        "answered": payload.answered,
        "answers": payload.answers,
        "checked": payload.checked,
    }
    entry = await update_entry_quiz_db(entry_id, user["id"], quiz_result)
    if entry is None:
        raise HTTPException(status_code=404, detail="Writing entry not found.")
    return {"entry": entry}
