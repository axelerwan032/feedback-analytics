"""Points de contrôle : état de l'API, de la file, du worker et des fournisseurs."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from api import __version__
from api.db import get_db

router = APIRouter(prefix="/v1")
WORKER_TIMEOUT_S = 15


@router.get("/health", tags=["system"])
def health(conn=Depends(get_db)):
    """Renvoie l'état réel, lu en base : rien n'est simulé."""
    counts = conn.execute(
        """SELECT COUNT(*) AS total,
                  COALESCE(SUM(status IN ('queued','processing')), 0) AS pending,
                  COALESCE(SUM(status = 'failed'), 0) AS failed
           FROM feedback"""
    ).fetchone()

    providers = conn.execute("SELECT COUNT(*) AS n FROM provider_credential").fetchone()["n"]
    topics = conn.execute("SELECT COUNT(*) AS n FROM topic").fetchone()["n"]

    heartbeat = conn.execute("SELECT value FROM kv WHERE key='worker_heartbeat'").fetchone()
    last_seen = heartbeat["value"] if heartbeat else None
    alive = False
    if last_seen:
        age = (datetime.now(UTC) - datetime.fromisoformat(last_seen)).total_seconds()
        alive = age < WORKER_TIMEOUT_S

    return {
        "api": "ok",
        "version": __version__,
        "db": "ok",
        "queue": {
            "pending": counts["pending"],
            "failed": counts["failed"],
            "total": counts["total"],
        },
        "worker": {"alive": alive, "last_seen": last_seen},
        "catalog": {"topics": topics, "providers": providers},
    }
