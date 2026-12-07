"""Gestion des fournisseurs LLM (BYOK) : ajouter, tester, activer, révoquer.

Les clés sont chiffrées avant écriture, ne ressortent jamais en clair et ne sont
pas journalisées : `GET /v1/providers` ne renvoie qu'un masque.
"""

import logging
import time

from fastapi import APIRouter, Depends

from api.crypto import encrypt, mask
from api.db import get_db, tx
from api.errors import ApiError
from api.schemas import ProviderIn
from api.security import require_admin
from api.taxonomy import prompt_catalog
from api.textutil import utc_now_iso
from worker.llm.registry import build

log = logging.getLogger("providers")

router = APIRouter(prefix="/v1/providers", tags=["providers"])

_PUBLIC = (
    "id, kind, label, base_url, model, masked_key, status, "
    "last_check_at, last_error, is_default, created_at"
)
_SAMPLE = "Commande livrée avec quatre jours de retard, sans aucun suivi."


def _get(conn, provider_id: int):
    row = conn.execute("SELECT * FROM provider_credential WHERE id=?", (provider_id,)).fetchone()
    if row is None:
        raise ApiError(404, "not_found", f"Fournisseur {provider_id} introuvable.")
    return row


@router.get("")
def list_providers(conn=Depends(get_db), _=Depends(require_admin)):
    rows = conn.execute(f"SELECT {_PUBLIC} FROM provider_credential ORDER BY id").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("", status_code=201)
def create_provider(body: ProviderIn, conn=Depends(get_db), _=Depends(require_admin)):
    if body.kind in ("gemini", "openai_compat") and not body.api_key:
        raise ApiError(
            422, "validation_error", "Une clé API est requise pour ce fournisseur.", "api_key"
        )

    token = encrypt(body.api_key) if body.api_key else None
    with tx(conn):
        if body.make_default:
            conn.execute("UPDATE provider_credential SET is_default=0")
        cursor = conn.execute(
            """INSERT INTO provider_credential
                   (kind, label, base_url, model, api_key_encrypted, masked_key, is_default)
               VALUES (?,?,?,?,?,?,?)""",
            (
                body.kind,
                body.label,
                body.base_url,
                body.model,
                token,
                mask(body.api_key or ""),
                1 if body.make_default else 0,
            ),
        )

    row = conn.execute(
        f"SELECT {_PUBLIC} FROM provider_credential WHERE id=?", (cursor.lastrowid,)
    ).fetchone()
    return dict(row)


@router.post("/{provider_id}/test")
def test_provider(provider_id: int, conn=Depends(get_db), _=Depends(require_admin)):
    """Envoie un retour d'exemple au fournisseur et enregistre le verdict."""
    row = _get(conn, provider_id)
    started = time.monotonic()
    status, error, sample = "valid", None, None
    try:
        analyzer = build(row)
        output, usage = analyzer.analyze(_SAMPLE, catalog=prompt_catalog(), rating=2)
        sample = {
            "sentiment": output.sentiment,
            "topic_key": output.topic_key,
            "urgency": output.urgency,
            "summary": output.summary,
            "tokens_in": usage.tokens_in,
            "tokens_out": usage.tokens_out,
        }
    except Exception as exc:  # noqa: BLE001 — tout échec devient un statut lisible
        message = str(exc)[:200]
        status = "quota_exceeded" if ("429" in message or "quota" in message.lower()) else "invalid"
        error = message

    latency_ms = int((time.monotonic() - started) * 1000)
    conn.execute(
        "UPDATE provider_credential SET status=?, last_check_at=?, last_error=? WHERE id=?",
        (status, utc_now_iso(), error, provider_id),
    )
    return {
        "id": provider_id,
        "status": status,
        "latency_ms": latency_ms,
        "error": error,
        "sample": sample,
    }


@router.post("/{provider_id}/default")
def set_default(provider_id: int, conn=Depends(get_db), _=Depends(require_admin)):
    _get(conn, provider_id)
    with tx(conn):
        conn.execute("UPDATE provider_credential SET is_default=0")
        conn.execute("UPDATE provider_credential SET is_default=1 WHERE id=?", (provider_id,))
    return {"id": provider_id, "is_default": True}


@router.delete("/{provider_id}")
def delete_provider(provider_id: int, conn=Depends(get_db), _=Depends(require_admin)):
    _get(conn, provider_id)
    conn.execute("DELETE FROM provider_credential WHERE id=?", (provider_id,))
    return {"id": provider_id, "deleted": True}
