import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# AI Provider settings
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
FALLBACK_MODEL_NAME = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

GROQ_FALLBACK_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
]

# MariaDB settings
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "lumina")
DB_PASSWORD = os.getenv("DB_PASSWORD", "lumina_pass")
DB_NAME = os.getenv("DB_NAME", "lumina_write")

# JWT settings
JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-production-lumina-secret-key")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "24"))

# Default test user seeding
SEED_TEST_USER = os.getenv("SEED_TEST_USER", "true").strip().lower() in ("1", "true", "yes")
TEST_USER_EMAIL = os.getenv("TEST_USER_EMAIL", "test@writingapp.com").strip().lower()
TEST_USER_PASSWORD = os.getenv("TEST_USER_PASSWORD", "Test1234")
TEST_USER_DISPLAY_NAME = os.getenv("TEST_USER_DISPLAY_NAME", "Test User").strip() or "Test User"

# CORS settings
DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost",
    "http://127.0.0.1",
]
extra_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
ALLOWED_ORIGINS = list(dict.fromkeys(DEFAULT_ALLOWED_ORIGINS + extra_origins))
