"""Indicateurs agrégés pour la vue d'ensemble et le graphe temporel."""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query

from api.db import get_db
from api.textutil import ISO_FMT

router = APIRouter(prefix="/v1/analytics", tags=["analytics"])


def _cutoff(days: int) -> str:
    return (datetime.now(UTC) - timedelta(days=days)).strftime(ISO_FMT)


@router.get("/overview")
def overview(days: int = Query(30, ge=1, le=3650), conn=Depends(get_db)):
    """Volumes, sentiment, satisfaction, thèmes saillants et qualité du routage."""
    cutoff = _cutoff(days)

    counts = conn.execute(
        """SELECT COUNT(*) AS total,
                  COALESCE(SUM(status='analyzed'), 0) AS analyzed,
                  COALESCE(SUM(status IN ('queued','processing')), 0) AS pending,
                  COALESCE(SUM(status='failed'), 0) AS failed
           FROM feedback WHERE created_at >= ?""",
        (cutoff,),
    ).fetchone()

    rows = conn.execute(
        """SELECT a.sentiment AS label, COUNT(*) AS n
           FROM analysis a JOIN feedback f ON f.id = a.feedback_id
           WHERE a.is_current = 1 AND f.created_at >= ?
           GROUP BY a.sentiment""",
        (cutoff,),
    ).fetchall()
    analyzed = sum(r["n"] for r in rows)
    sentiment = {label: 0.0 for label in ("positive", "neutral", "negative", "mixed")}
    for r in rows:
        sentiment[r["label"]] = round(r["n"] / analyzed, 3) if analyzed else 0.0

    average = conn.execute(
        """SELECT AVG(a.sentiment_score) AS v
           FROM analysis a JOIN feedback f ON f.id = a.feedback_id
           WHERE a.is_current = 1 AND f.created_at >= ?""",
        (cutoff,),
    ).fetchone()["v"]
    satisfaction = round(50 + 50 * average, 1) if average is not None else None

    topics = conn.execute(
        """SELECT t.key, t.label, COUNT(*) AS count,
                  SUM(a.sentiment = 'negative') AS negative,
                  SUM(a.sentiment = 'positive') AS positive
           FROM analysis a
           JOIN feedback f ON f.id = a.feedback_id
           JOIN topic t ON t.key = a.topic_key
           WHERE a.is_current = 1 AND f.created_at >= ? AND t.key != 'other'
           GROUP BY t.key""",
        (cutoff,),
    ).fetchall()

    other = conn.execute(
        """SELECT COUNT(*) AS n
           FROM analysis a JOIN feedback f ON f.id = a.feedback_id
           WHERE a.is_current = 1 AND f.created_at >= ? AND a.topic_key = 'other'""",
        (cutoff,),
    ).fetchone()["n"]

    def top(field: str) -> list[dict]:
        ranked = sorted((r for r in topics if r[field]), key=lambda r: -r[field])[:5]
        return [
            {
                "key": r["key"],
                "label": r["label"],
                "count": r["count"],
                "negative_ratio": round((r["negative"] or 0) / r["count"], 2),
            }
            for r in ranked
        ]

    routing = conn.execute(
        """SELECT a.predicted_by AS by, COUNT(*) AS n
           FROM analysis a JOIN feedback f ON f.id = a.feedback_id
           WHERE a.is_current = 1 AND f.created_at >= ?
           GROUP BY a.predicted_by""",
        (cutoff,),
    ).fetchall()
    routing_map = {r["by"]: r["n"] for r in routing}
    fallbacks = conn.execute(
        """SELECT COUNT(*) AS n FROM analysis a JOIN feedback f ON f.id = a.feedback_id
           WHERE a.is_current = 1 AND f.created_at >= ? AND a.fallback_reason IS NOT NULL""",
        (cutoff,),
    ).fetchone()["n"]

    return {
        "period_days": days,
        "totals": {
            "feedback": counts["total"],
            "analyzed": counts["analyzed"],
            "pending": counts["pending"],
            "failed": counts["failed"],
        },
        "sentiment": sentiment,
        "satisfaction_score": satisfaction,
        "other_ratio": round(other / analyzed, 3) if analyzed else None,
        "top_negative_topics": top("negative"),
        "top_positive_topics": top("positive"),
        "routing": {
            "llm": routing_map.get("llm", 0),
            "heuristic": routing_map.get("heuristic", 0),
            "fallbacks": fallbacks,
        },
    }


@router.get("/timeseries")
def timeseries(days: int = Query(30, ge=1, le=3650), conn=Depends(get_db)):
    rows = conn.execute(
        """SELECT substr(f.created_at, 1, 10) AS day, COUNT(*) AS volume,
                  AVG(a.sentiment_score) AS avg_score
           FROM feedback f LEFT JOIN analysis a ON a.feedback_id = f.id AND a.is_current = 1
           WHERE f.created_at >= ? GROUP BY day ORDER BY day""",
        (_cutoff(days),),
    ).fetchall()
    return {
        "points": [
            {
                "day": r["day"],
                "volume": r["volume"],
                "avg_score": None if r["avg_score"] is None else round(r["avg_score"], 3),
            }
            for r in rows
        ]
    }
