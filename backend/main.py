from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import ALLOWED_ORIGINS, MODEL_NAME
from database import check_db_health, init_db
from routers import auth, entries, vocabulary, writing


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="Lumina Write API",
    description="AI English Writing Lab Backend powered by FastAPI, Google GenAI, and MariaDB",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["Health"])
async def health_check():
    db_ok = await check_db_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "model": MODEL_NAME,
        "database": "mariadb",
        "database_connected": db_ok,
    }


app.include_router(auth.router)
app.include_router(entries.router)
app.include_router(writing.router)
app.include_router(vocabulary.router)
