"""Pipeline : pseudonymisation, appel du fournisseur, repli heuristique, écriture.

Règle d'or : seul le texte pseudonymisé sort de la machine, et seulement vers
l'adaptateur choisi par l'utilisateur.
"""

import logging

from api.config import MAX_ATTEMPTS, PROMPT_VERSION
from api.db import tx
from api.taxonomy import prompt_catalog
from worker.llm.base import ProviderError
from worker.llm.fake import FakeAnalyzer
from worker.pii import pseudonymize

log = logging.getLogger("worker")

# Le repli heuristique et le fournisseur `fake` partagent exactement la même
# implémentation : un seul comportement à maintenir, testé une seule fois.
_HEURISTIC = FakeAnalyzer()
HEURISTIC_MODEL = "heuristique-v1"


def _heuristic(text: str, rating: int | None):
    output, _ = _HEURISTIC.analyze(text, catalog="", rating=rating)
    return output


def analyze_text(text: str, rating: int | None, analyzer) -> dict:
    """Produit le dictionnaire d'analyse, avec ou sans fournisseur."""
    clean = pseudonymize(text)
    fallback_reason = None

    if analyzer is not None:
        try:
            output, usage = analyzer.analyze(clean, catalog=prompt_catalog(), rating=rating)
            return {
                "sentiment": output.sentiment,
                "sentiment_score": output.sentiment_score,
                "sentiment_conf": output.sentiment_conf,
                "topic_key": output.topic_key,
                "topic_confidence": output.confidence,
                "urgency": output.urgency,
                "summary": output.summary,
                "language": output.language,
                "predicted_by": "llm",
                "fallback_reason": None,
                "provider": analyzer.kind,
                "model": analyzer.model,
                "tokens_in": usage.tokens_in,
                "tokens_out": usage.tokens_out,
                "latency_ms": usage.latency_ms,
            }
        except ProviderError as exc:
            # On ne bloque pas la file : le retour est analysé, mais l'échec est tracé.
            log.warning("fournisseur en échec, repli heuristique : %s", exc)
            fallback_reason = f"{type(exc).__name__}: {exc}"[:200]
    else:
        fallback_reason = "aucun fournisseur configuré"

    output = _heuristic(clean, rating)
    return {
        "sentiment": output.sentiment,
        "sentiment_score": output.sentiment_score,
        "sentiment_conf": output.sentiment_conf,
        "topic_key": output.topic_key,
        "topic_confidence": output.confidence,
        "urgency": output.urgency,
        "summary": output.summary,
        "language": output.language,
        "predicted_by": "heuristic",
        "fallback_reason": fallback_reason,
        "provider": None,
        "model": HEURISTIC_MODEL,
        "tokens_in": 0,
        "tokens_out": 0,
        "latency_ms": 0,
    }


def recover_stuck(conn) -> int:
    """Au démarrage : les jobs laissés en 'processing' par un worker mort repassent en file."""
    return conn.execute("UPDATE feedback SET status='queued' WHERE status='processing'").rowcount


def claim_next(conn):
    """Réserve un job. BEGIN IMMEDIATE : deux workers ne prennent pas la même ligne."""
    with tx(conn, immediate=True):
        row = conn.execute(
            "SELECT id, content, rating, attempts FROM feedback "
            "WHERE status='queued' ORDER BY id LIMIT 1"
        ).fetchone()
        if row:
            conn.execute(
                "UPDATE feedback SET status='processing', attempts=attempts+1 WHERE id=?",
                (row["id"],),
            )
    return row


def process_one(conn, row, analyzer) -> bool:
    """Analyse un retour. Retourne True si l'analyse est écrite."""
    try:
        result = analyze_text(row["content"], row["rating"], analyzer)
    except Exception as exc:  # noqa: BLE001 — erreur inattendue : on trace et on réessaie
        attempts = row["attempts"] + 1
        status = "failed" if attempts >= MAX_ATTEMPTS else "queued"
        conn.execute(
            "UPDATE feedback SET status=?, last_error=? WHERE id=?",
            (status, f"{type(exc).__name__}: {exc}"[:300], row["id"]),
        )
        return False

    with tx(conn):
        run_no = conn.execute(
            "SELECT COALESCE(MAX(run_no), 0) + 1 AS n FROM analysis WHERE feedback_id=?",
            (row["id"],),
        ).fetchone()["n"]
        conn.execute("UPDATE analysis SET is_current=0 WHERE feedback_id=?", (row["id"],))
        conn.execute(
            """INSERT INTO analysis(feedback_id, run_no, sentiment, sentiment_score,
                   sentiment_conf, topic_key, topic_confidence, urgency, summary,
                   predicted_by, fallback_reason, provider, model, prompt_version,
                   tokens_in, tokens_out, latency_ms)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                row["id"],
                run_no,
                result["sentiment"],
                result["sentiment_score"],
                result["sentiment_conf"],
                result["topic_key"],
                result["topic_confidence"],
                result["urgency"],
                result["summary"],
                result["predicted_by"],
                result["fallback_reason"],
                result["provider"],
                result["model"],
                PROMPT_VERSION,
                result["tokens_in"],
                result["tokens_out"],
                result["latency_ms"],
            ),
        )
        conn.execute(
            "UPDATE feedback SET status='analyzed', language=?, last_error=NULL WHERE id=?",
            (result["language"], row["id"]),
        )
    return True


def run_pending(conn, analyzer, limit: int | None = None) -> int:
    """Traite la file jusqu'à épuisement ou jusqu'à `limit`."""
    done = 0
    while limit is None or done < limit:
        row = claim_next(conn)
        if row is None:
            break
        process_one(conn, row, analyzer)
        done += 1
    return done
