"""Ingestion et consultation des retours, import et export CSV."""

import csv
import io
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request, Response

from api.config import MAX_CONTENT_CHARS
from api.db import get_db, tx
from api.errors import ApiError
from api.ingest import insert_feedback
from api.schemas import BatchIn, FeedbackIn
from api.security import require_api_key
from api.textutil import normalize, to_iso

router = APIRouter(prefix="/v1")

MAX_IMPORT_ROWS = 10_000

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

_EXPORT_FIELDS = [
    "id",
    "created_at",
    "source",
    "external_id",
    "rating",
    "language",
    "content",
    "sentiment",
    "sentiment_score",
    "topic_key",
    "topic_label",
    "topic_confidence",
    "urgency",
    "summary",
    "predicted_by",
    "model",
    "prompt_version",
    "status",
]


@router.post(
    "/feedback", status_code=202, tags=["feedback"], dependencies=[Depends(require_api_key)]
)
def create_feedback(item: FeedbackIn, conn=Depends(get_db)):
    fid, duplicate = insert_feedback(conn, **item.model_dump())
    status = conn.execute("SELECT status FROM feedback WHERE id=?", (fid,)).fetchone()["status"]
    return {"id": fid, "status": status, "deduplicated": duplicate}


@router.post(
    "/feedback/batch", status_code=202, tags=["feedback"], dependencies=[Depends(require_api_key)]
)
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


def _filters(
    q: str | None, sentiment: str | None, topic: str | None, status: str | None
) -> tuple[str, list]:
    """Clause WHERE commune à la liste et à l'export : même recherche, mêmes filtres."""
    where, params = [], []
    for token in normalize(q or "").split():
        where.append("f.content_norm LIKE ? ESCAPE '\\'")
        params.append(_like(token))
    for column, value in (("a.sentiment", sentiment), ("a.topic_key", topic), ("f.status", status)):
        if value:
            where.append(f"{column} = ?")
            params.append(value)
    return ((" WHERE " + " AND ".join(where)) if where else ""), params


@router.get("/feedback", tags=["feedback"])
def list_feedback(
    q: str | None = None,
    sentiment: str | None = None,
    topic: str | None = None,
    status: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    conn=Depends(get_db),
):
    """Recherche insensible aux accents et à la casse, filtres combinables."""
    clause, params = _filters(q, sentiment, topic, status)
    total = conn.execute(
        "SELECT COUNT(*) AS n FROM feedback f "
        "LEFT JOIN analysis a ON a.feedback_id = f.id AND a.is_current = 1" + clause,
        params,
    ).fetchone()["n"]
    rows = conn.execute(
        _SELECT + clause + " ORDER BY f.created_at DESC, f.id DESC LIMIT ? OFFSET ?",
        [*params, limit, offset],
    ).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "items": [dict(r) for r in rows]}


@router.get("/feedback/{fid}", tags=["feedback"])
def get_feedback(fid: int, conn=Depends(get_db)):
    row = conn.execute(_SELECT + " WHERE f.id = ?", (fid,)).fetchone()
    if not row:
        raise ApiError(404, "not_found", f"Retour {fid} introuvable.")
    history = conn.execute(
        """SELECT run_no, sentiment, sentiment_score, topic_key, urgency, summary,
                  predicted_by, model, prompt_version, is_current, created_at
           FROM analysis WHERE feedback_id = ? ORDER BY run_no DESC""",
        (fid,),
    ).fetchall()
    payload = dict(row)
    payload["history"] = [dict(h) for h in history]
    return payload


@router.post(
    "/feedback/{fid}/reanalyze",
    status_code=202,
    tags=["feedback"],
    dependencies=[Depends(require_api_key)],
)
def reanalyze(fid: int, conn=Depends(get_db)):
    """Remet un retour en file : le worker produira une nouvelle version d'analyse."""
    row = conn.execute("SELECT id FROM feedback WHERE id=?", (fid,)).fetchone()
    if row is None:
        raise ApiError(404, "not_found", f"Retour {fid} introuvable.")
    with tx(conn):
        conn.execute(
            "UPDATE feedback SET status='queued', attempts=0, last_error=NULL WHERE id=?", (fid,)
        )
    return {"id": fid, "status": "queued"}


def _sniff_delimiter(first_line: str) -> str:
    """Un export Excel en français arrive souvent en point-virgule."""
    return ";" if first_line.count(";") > first_line.count(",") else ","


@router.post("/import/csv", tags=["feedback"], dependencies=[Depends(require_api_key)])
async def import_csv(request: Request, conn=Depends(get_db)):
    """Corps = contenu CSV brut (Content-Type: text/csv).

    Colonnes reconnues : content (obligatoire), rating, created_at, source,
    external_id. Une ligne invalide est rejetée avec son motif ; les autres sont
    importées. Le rapport dit exactement combien de lignes sont entrées.
    """
    raw = await request.body()
    text = raw.decode("utf-8-sig", errors="replace").strip()
    if not text:
        raise ApiError(422, "validation_error", "Corps vide : envoyez le contenu CSV.")

    delimiter = _sniff_delimiter(text.split("\n", 1)[0])
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    headers = [(name or "").strip().lower() for name in (reader.fieldnames or [])]
    if "content" not in headers:
        raise ApiError(
            422, "validation_error", "Colonne 'content' manquante dans l'en-tête CSV.", "content"
        )
    reader.fieldnames = headers

    read = accepted = duplicates = 0
    rejected: list[dict] = []

    with tx(conn):
        for line_number, row in enumerate(reader, start=2):
            read += 1
            if read > MAX_IMPORT_ROWS:
                raise ApiError(
                    422,
                    "validation_error",
                    f"Maximum {MAX_IMPORT_ROWS} lignes par import : découpez le fichier.",
                    "content",
                )
            try:
                content = (row.get("content") or "").strip()
                if not content:
                    raise ValueError("content vide")
                if len(content) > MAX_CONTENT_CHARS:
                    raise ValueError(f"content trop long (max {MAX_CONTENT_CHARS})")

                rating_raw = (row.get("rating") or "").strip()
                rating = int(rating_raw) if rating_raw else None
                if rating is not None and not 1 <= rating <= 5:
                    raise ValueError("rating hors 1-5")

                source = (row.get("source") or "").strip() or "csv"
                if len(source) > 100:
                    raise ValueError("source trop long (max 100)")

                external_id = (row.get("external_id") or "").strip() or None
                created_at = to_iso((row.get("created_at") or "").strip() or None)
            except ValueError as exc:
                rejected.append({"line": line_number, "reason": str(exc)})
                continue

            _, duplicate = insert_feedback(
                conn,
                content=content,
                source=source,
                external_id=external_id,
                rating=rating,
                created_at=created_at,
            )
            duplicates += duplicate
            accepted += not duplicate

    return {
        "read": read,
        "accepted": accepted,
        "deduplicated": duplicates,
        "rejected": len(rejected),
        "errors": rejected[:20],
        "delimiter": delimiter,
    }


@router.get("/export/feedback.csv", tags=["feedback"])
def export_csv(
    q: str | None = None,
    sentiment: str | None = None,
    topic: str | None = None,
    status: str | None = None,
    conn=Depends(get_db),
):
    """Export complet, ou filtré avec les mêmes paramètres que la liste.

    Le BOM UTF-8 en tête est là pour qu'Excel affiche les accents correctement.
    """
    clause, params = _filters(q, sentiment, topic, status)
    rows = conn.execute(_SELECT + clause + " ORDER BY f.id", params).fetchall()

    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer, fieldnames=_EXPORT_FIELDS, extrasaction="ignore", lineterminator="\n"
    )
    writer.writeheader()
    for row in rows:
        writer.writerow({field: row[field] for field in _EXPORT_FIELDS})

    today = datetime.now(UTC).strftime("%Y%m%d")
    return Response(
        "\ufeff" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="feedback-{today}.csv"'},
    )
