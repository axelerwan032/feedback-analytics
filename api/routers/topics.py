"""Consultation de la taxonomie et de son usage."""

from fastapi import APIRouter, Depends

from api.db import get_db
from api.errors import ApiError
from api.schemas import TopicPatch

router = APIRouter(prefix="/v1/topics", tags=["topics"])


@router.get("")
def list_topics(conn=Depends(get_db)):
    """Tous les thèmes, y compris ceux sans retour : c'est la taxonomie complète."""
    rows = conn.execute(
        """SELECT t.key, t.label, t.family, t.description,
                  COUNT(a.id) AS count,
                  AVG(a.sentiment_score) AS avg_score,
                  COALESCE(SUM(a.sentiment = 'negative'), 0) AS negative
           FROM topic t
           LEFT JOIN analysis a ON a.topic_key = t.key AND a.is_current = 1
           GROUP BY t.key
           ORDER BY count DESC, t.key"""
    ).fetchall()
    return {
        "items": [
            {
                "key": r["key"],
                "label": r["label"],
                "family": r["family"],
                "description": r["description"],
                "count": r["count"],
                "avg_score": None if r["avg_score"] is None else round(r["avg_score"], 3),
                "negative_ratio": round(r["negative"] / r["count"], 2) if r["count"] else None,
            }
            for r in rows
        ]
    }


@router.patch("/{key}")
def update_topic(key: str, body: TopicPatch, conn=Depends(get_db)):
    row = conn.execute("SELECT key FROM topic WHERE key = ?", (key,)).fetchone()
    if row is None:
        raise ApiError(404, "not_found", f"Thème {key} introuvable.")
    if body.label is not None:
        conn.execute("UPDATE topic SET label = ? WHERE key = ?", (body.label, key))
    if body.description is not None:
        conn.execute("UPDATE topic SET description = ? WHERE key = ?", (body.description, key))
    return dict(
        conn.execute(
            "SELECT key, label, family, description FROM topic WHERE key = ?", (key,)
        ).fetchone()
    )
