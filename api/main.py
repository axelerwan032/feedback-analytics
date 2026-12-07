"""Point d'entrée de l'API.

Démarrage : ./.venv/Scripts/python.exe -m uvicorn api.main:app --reload --port 8000
Documentation interactive : http://localhost:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api import __version__
from api.config import ROOT
from api.db import init_db
from api.errors import register_handlers
from api.routers import analytics, auth, feedback, providers, system, topics

WEB_DIST = ROOT / "web" / "dist"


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
app.include_router(analytics.router)
app.include_router(topics.router)


@app.get("/", include_in_schema=False)
def index():
    built = WEB_DIST / "index.html"
    if built.exists():
        return FileResponse(built)
    return {
        "service": "feedback-analytics",
        "version": __version__,
        "docs": "/docs",
        "health": "/v1/health",
        "interface": "non construite : npm run build dans web/",
    }


# Le front construit est servi par la même application. Ce montage vient après
# les routes : /v1, /docs et /openapi.json restent prioritaires.
if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
