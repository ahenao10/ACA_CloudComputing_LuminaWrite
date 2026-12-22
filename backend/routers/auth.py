from typing import Optional

from fastapi import APIRouter, Header, HTTPException

from auth import create_access_token, require_bearer_token
from database import (
    authenticate_user,
    fetch_or_create_profile,
    get_user_from_token,
    update_profile_db,
)
from schemas import AuthCredentialsRequest, ProfileUpdateRequest

router = APIRouter(prefix="/api", tags=["Auth & Profile"])


@router.post("/auth/signup")
async def signup(payload: AuthCredentialsRequest):
    raise HTTPException(
        status_code=403,
        detail="Public signup is disabled. Accounts are managed manually by the administrator.",
    )


@router.post("/auth/login")
async def login(payload: AuthCredentialsRequest):
    user = await authenticate_user(payload.email, payload.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    access_token = create_access_token(user["id"], user["email"])
    profile = None
    try:
        profile = await fetch_or_create_profile(user)
    except Exception as exc:
        print(f"Warning: profile lookup failed during login: {exc}", flush=True)

    return {
        "access_token": access_token,
        "refresh_token": None,
        "user": user,
        "profile": profile,
    }


@router.post("/auth/logout")
async def logout(authorization: Optional[str] = Header(default=None)):
    # Stateless JWT logout: client discards the token
    return {"status": "logged_out"}


@router.get("/auth/me")
async def get_me(authorization: Optional[str] = Header(default=None)):
    token = require_bearer_token(authorization)
    user = await get_user_from_token(token)
    profile = await fetch_or_create_profile(user)
    return {"user": user, "profile": profile}


@router.patch("/profile")
async def update_profile(
    payload: ProfileUpdateRequest,
    authorization: Optional[str] = Header(default=None),
):
    token = require_bearer_token(authorization)
    user = await get_user_from_token(token)
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        return await fetch_or_create_profile(user)
    return await update_profile_db(user["id"], updates)
