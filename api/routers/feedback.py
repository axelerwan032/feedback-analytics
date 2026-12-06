"""Ingestion et consultation des retours."""
from fastapi import APIRouter, Depends, Query

from api.db import get_db, tx
from api.errors import ApiError
from api.ingest import insert_feedback
from api.schemas import BatchIn, FeedbackIn
from api.security import require_api_key
from api.textutil import normalize

router = APIRouter(prefix="/v1")

_SELECT = """
SELECT f.id, f.external_id, f.source, f.content, f.language, f.rating,
       f.created_at, f.ingested_at, f.status, f.attempts, f.last_error,
       a.sentiment, a.sentiment_score, a.topic_key, t.label AS topic_label,
       a.topic_confidence, a.urgency, a.summary, a.predicted_by,
       a.model, a.prompt_version
FROM feedback f
LEFT JOIN analysis a ON a.feedback_id = f.id AND a.is_current = 1
LEFT JOIN topic t    ON t.key = a.topic_key
"""


@router.post("/feedback", status_code=202, tags=["feedback"],
             dependencies=[Depends(require_api_key)])
def create_feedback(item: FeedbackIn, conn=Depends(get_db)):
    fid, duplicate = insert_feedback(conn, **item.model_dump())
    status = conn.execute("SELECT status FROM feedback WHERE id=?", (fid,)).fetchone()["status"]
    return {"id": fid, "status": status, "deduplicated": duplicate}


@router.post("/feedback/batch", status_code=202, tags=["feedback"],
             dependencies=[Depends(require_api_key)])
def create_batch(batch: BatchIn, conn=Depends(get_db)):
    ids, duplicates = [], 0
    with tx(conn):
        for item in batch.items:
            fid, duplicate = insert_feedback(conn, **item.model_dump())
            ids.append(fid)
            duplicates += duplicate
    return {"accepted": len(ids) - duplicates, "deduplicated": duplicates, "ids": ids}


def _like(token: str) -> str:
    escaped = token.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@router.get("/feedback", tags=["feedback"])
def list_feedback(q: str | None = None, sentiment: str | None = None,
                  topic: str | None = None, status: str | None = None,
                  limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                  conn=Depends(get_db)):
    """Recherche insensible aux accents et à la casse, filtres combinables."""
    where, params = [], []
    for token in normalize(q or "").split():
        where.append("f.content_norm LIKE ? ESCAPE '\\'")
        params.append(_like(token))
    for column, value in (("a.sentiment", sentiment), ("a.topic_key", topic), ("f.status", status)):
        if value:
            where.append(f"{column} = ?")
            params.append(value)

    clause = (" WHERE " + " AND ".join(where)) if where else ""
    total = conn.execute(
        "SELECT COUNT(*) AS n FROM feedback f "
        "LEFT JOIN analysis a ON a.feedback_id = f.id AND a.is_current = 1" + clause,
        params).fetchone()["n"]
    rows = conn.execute(
        _SELECT + clause + " ORDER BY f.created_at DESC, f.id DESC LIMIT ? OFFSET ?",
        [*params, limit, offset]).fetchall()
    return {"total": total, "limit": limit, "offset": offset,
            "items": [dict(r) for r in rows]}


@router.get("/feedback/{fid}", tags=["feedback"])
def get_feedback(fid: int, conn=Depends(get_db)):
    row = conn.execute(_SELECT + " WHERE f.id = ?", (fid,)).fetchone()
    if not row:
        raise ApiError(404, "not_found", f"Retour {fid} introuvable.")
    history = conn.execute(
        """SELECT run_no, sentiment, sentiment_score, topic_key, urgency, summary,
                  predicted_by, model, prompt_version, is_current, created_at
           FROM analysis WHERE feedback_id = ? ORDER BY run_no DESC""",
        (fid,)).fetchall()
    payload = dict(row)
    payload["history"] = [dict(h) for h in history]
    return payload
