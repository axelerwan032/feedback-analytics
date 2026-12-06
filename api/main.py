"""Point d'entrée de l'API.

Démarrage : ./.venv/Scripts/python.exe -m uvicorn api.main:app --reload --port 8000
Documentation interactive : http://localhost:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from api import __version__
from api.db import init_db
from api.errors import register_handlers
from api.routers import auth, feedback, providers, system


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Feedback Analytics",
    version=__version__,
    description="Analyse de retours clients par LLM (BYOK), 100 % locale.",
    lifespan=lifespan,
)
register_handlers(app)
app.include_router(system.router)
app.include_router(auth.router)
app.include_router(feedback.router)
app.include_router(providers.router)


@app.get("/", include_in_schema=False)
def index():
    return {
        "service": "feedback-analytics",
        "version": __version__,
        "docs": "/docs",
        "health": "/v1/health",
    }
