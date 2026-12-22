import asyncio
import json
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pymysql
from fastapi import HTTPException
from pymysql.cursors import DictCursor

from auth import decode_access_token, hash_password, verify_password
from config import (
    DB_HOST,
    DB_NAME,
    DB_PASSWORD,
    DB_PORT,
    DB_USER,
    SEED_TEST_USER,
    TEST_USER_DISPLAY_NAME,
    TEST_USER_EMAIL,
    TEST_USER_PASSWORD,
)


def _get_connection():
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
        connect_timeout=10,
        read_timeout=15,
        write_timeout=15,
    )


@contextmanager
def get_db():
    conn = _get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _serialize_row(row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    out: Dict[str, Any] = {}
    for key, value in row.items():
        if isinstance(value, datetime):
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            out[key] = value.isoformat()
        elif key in ("rubric", "corrections") and isinstance(value, str):
            try:
                out[key] = json.loads(value)
            except Exception:
                out[key] = value
        else:
            out[key] = value
    return out


def _public_user_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    serialized = _serialize_row(row) or {}
    return {
        "id": serialized.get("id"),
        "email": serialized.get("email"),
        "created_at": serialized.get("created_at"),
        "user_metadata": {
            "display_name": serialized.get("display_name"),
        },
    }


# ==========================================
# Schema Initialization & Test User Seed
# ==========================================

SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id CHAR(36) NOT NULL PRIMARY KEY,
        email VARCHAR(255) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        display_name VARCHAR(255) NOT NULL DEFAULT 'Learner',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS profiles (
        id CHAR(36) NOT NULL PRIMARY KEY,
        display_name VARCHAR(255) NOT NULL DEFAULT 'Learner',
        target_cefr VARCHAR(10) NOT NULL DEFAULT 'B1',
        daily_word_goal INT NOT NULL DEFAULT 150,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        CONSTRAINT fk_profiles_user
            FOREIGN KEY (id) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS writing_entries (
        id CHAR(36) NOT NULL PRIMARY KEY,
        user_id CHAR(36) NOT NULL,
        title VARCHAR(255) NOT NULL DEFAULT 'Untitled Draft',
        topic VARCHAR(120) NOT NULL DEFAULT 'General',
        prompt_question TEXT NOT NULL,
        original_text LONGTEXT NOT NULL,
        enhanced_text LONGTEXT NULL,
        word_count INT NOT NULL DEFAULT 0,
        score INT NULL,
        cefr_level VARCHAR(10) NULL,
        rubric JSON NULL,
        corrections JSON NULL,
        status VARCHAR(20) NOT NULL DEFAULT 'draft',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_entries_user
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        INDEX idx_writing_entries_user_created (user_id, created_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """,
]


def _init_db_sync(retries: int = 12, delay_seconds: float = 2.0) -> None:
    last_exc: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            with get_db() as conn:
                with conn.cursor() as cur:
                    for stmt in SCHEMA_STATEMENTS:
                        cur.execute(stmt)
            print("[DB] MariaDB schema initialized successfully.", flush=True)
            break
        except Exception as exc:
            last_exc = exc
            print(f"[DB] Waiting for MariaDB ({attempt}/{retries}): {exc}", flush=True)
            if attempt < retries:
                time.sleep(delay_seconds)
    else:
        raise RuntimeError(f"Could not connect to MariaDB after {retries} attempts: {last_exc}")

    if SEED_TEST_USER:
        _seed_user_sync(
            email=TEST_USER_EMAIL,
            password=TEST_USER_PASSWORD,
            display_name=TEST_USER_DISPLAY_NAME,
        )


def _seed_user_sync(email: str, password: str, display_name: str) -> None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE email = %s LIMIT 1", (email,))
            if cur.fetchone():
                return
            user_id = str(uuid.uuid4())
            pw_hash = hash_password(password)
            cur.execute(
                """
                INSERT INTO users (id, email, password_hash, display_name)
                VALUES (%s, %s, %s, %s)
                """,
                (user_id, email, pw_hash, display_name),
            )
            cur.execute(
                """
                INSERT INTO profiles (id, display_name, target_cefr, daily_word_goal)
                VALUES (%s, %s, %s, %s)
                """,
                (user_id, display_name, "B1", 150),
            )
            print(f"[DB] Seeded default test user: {email}", flush=True)


async def init_db() -> None:
    await asyncio.to_thread(_init_db_sync)


def _check_health_sync() -> bool:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    return True


async def check_db_health() -> bool:
    try:
        return await asyncio.to_thread(_check_health_sync)
    except Exception:
        return False


# ==========================================
# User & Profile Queries
# ==========================================

def _authenticate_user_sync(email: str, password: str) -> Optional[Dict[str, Any]]:
    normalized = email.strip().lower()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, email, password_hash, display_name, created_at FROM users WHERE email = %s LIMIT 1",
                (normalized,),
            )
            row = cur.fetchone()
            if not row or not verify_password(password, row["password_hash"]):
                return None
            return _public_user_dict(row)


async def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    return await asyncio.to_thread(_authenticate_user_sync, email, password)


def _get_user_by_id_sync(user_id: str) -> Optional[Dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, email, display_name, created_at FROM users WHERE id = %s LIMIT 1",
                (user_id,),
            )
            row = cur.fetchone()
            return _public_user_dict(row) if row else None


async def get_user_from_token(token: str) -> Dict[str, Any]:
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload.")
    user = await asyncio.to_thread(_get_user_by_id_sync, user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User account no longer exists.")
    return user


def _fetch_or_create_profile_sync(user: Dict[str, Any]) -> Dict[str, Any]:
    user_id = user.get("id")
    if not user_id:
        return {}
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM profiles WHERE id = %s LIMIT 1", (user_id,))
            row = cur.fetchone()
            if row:
                return _serialize_row(row) or {}

            display_name = (
                (user.get("user_metadata") or {}).get("display_name")
                or (user.get("email") or "Learner").split("@")[0]
            )
            cur.execute(
                """
                INSERT INTO profiles (id, display_name, target_cefr, daily_word_goal)
                VALUES (%s, %s, %s, %s)
                """,
                (user_id, display_name, "B1", 150),
            )
            cur.execute("SELECT * FROM profiles WHERE id = %s LIMIT 1", (user_id,))
            return _serialize_row(cur.fetchone()) or {}


async def fetch_or_create_profile(user: Dict[str, Any]) -> Dict[str, Any]:
    return await asyncio.to_thread(_fetch_or_create_profile_sync, user)


def _update_profile_sync(user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
    allowed_fields = ("display_name", "target_cefr", "daily_word_goal")
    filtered = {k: v for k, v in updates.items() if k in allowed_fields and v is not None}
    with get_db() as conn:
        with conn.cursor() as cur:
            if filtered:
                set_clause = ", ".join(f"{col} = %s" for col in filtered.keys())
                values = list(filtered.values()) + [user_id]
                cur.execute(f"UPDATE profiles SET {set_clause} WHERE id = %s", values)
                if "display_name" in filtered:
                    cur.execute(
                        "UPDATE users SET display_name = %s WHERE id = %s",
                        (filtered["display_name"], user_id),
                    )
            cur.execute("SELECT * FROM profiles WHERE id = %s LIMIT 1", (user_id,))
            return _serialize_row(cur.fetchone()) or {}


async def update_profile_db(user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
    return await asyncio.to_thread(_update_profile_sync, user_id, updates)


# ==========================================
# Writing Entries CRUD
# ==========================================

def _list_entries_sync(user_id: str) -> List[Dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM writing_entries
                WHERE user_id = %s
                ORDER BY created_at DESC
                """,
                (user_id,),
            )
            rows = cur.fetchall() or []
            return [_serialize_row(r) for r in rows if r is not None]


async def list_entries_db(user_id: str) -> List[Dict[str, Any]]:
    return await asyncio.to_thread(_list_entries_sync, user_id)


def _create_entry_sync(record: Dict[str, Any]) -> Dict[str, Any]:
    entry_id = str(uuid.uuid4())
    rubric_json = json.dumps(record.get("rubric"), ensure_ascii=False) if record.get("rubric") is not None else None
    corrections_json = (
        json.dumps(record.get("corrections"), ensure_ascii=False)
        if record.get("corrections") is not None
        else None
    )
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO writing_entries (
                    id, user_id, title, topic, prompt_question,
                    original_text, enhanced_text, word_count, score,
                    cefr_level, rubric, corrections, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    entry_id,
                    record["user_id"],
                    record.get("title") or record.get("topic") or "Untitled Draft",
                    record.get("topic") or "General",
                    record["prompt_question"],
                    record["original_text"],
                    record.get("enhanced_text"),
                    int(record.get("word_count") or 0),
                    record.get("score"),
                    record.get("cefr_level"),
                    rubric_json,
                    corrections_json,
                    record.get("status") or "draft",
                ),
            )
            cur.execute("SELECT * FROM writing_entries WHERE id = %s LIMIT 1", (entry_id,))
            return _serialize_row(cur.fetchone()) or {}


async def create_entry_db(record: Dict[str, Any]) -> Dict[str, Any]:
    return await asyncio.to_thread(_create_entry_sync, record)


def _delete_entry_sync(entry_id: str, user_id: str) -> bool:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM writing_entries WHERE id = %s AND user_id = %s",
                (entry_id, user_id),
            )
            return cur.rowcount > 0


async def delete_entry_db(entry_id: str, user_id: str) -> bool:
    return await asyncio.to_thread(_delete_entry_sync, entry_id, user_id)


def _update_entry_quiz_sync(
    entry_id: str,
    user_id: str,
    quiz_result: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, rubric FROM writing_entries WHERE id = %s AND user_id = %s LIMIT 1",
                (entry_id, user_id),
            )
            row = cur.fetchone()
            if not row:
                return None

            existing_rubric = row.get("rubric")
            if isinstance(existing_rubric, str):
                try:
                    existing_rubric = json.loads(existing_rubric)
                except Exception:
                    existing_rubric = {}
            updated_rubric = dict(existing_rubric) if isinstance(existing_rubric, dict) else {}
            updated_rubric["quiz_result"] = quiz_result

            cur.execute(
                "UPDATE writing_entries SET rubric = %s WHERE id = %s AND user_id = %s",
                (json.dumps(updated_rubric, ensure_ascii=False), entry_id, user_id),
            )
            cur.execute(
                "SELECT * FROM writing_entries WHERE id = %s AND user_id = %s LIMIT 1",
                (entry_id, user_id),
            )
            return _serialize_row(cur.fetchone())


async def update_entry_quiz_db(
    entry_id: str,
    user_id: str,
    quiz_result: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    return await asyncio.to_thread(_update_entry_quiz_sync, entry_id, user_id, quiz_result)
