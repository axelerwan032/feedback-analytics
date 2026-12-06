"""Normalisation du texte et clé de dédoublonnage (CF-01)."""

import hashlib
import re
import unicodedata
from datetime import UTC, datetime

ISO_FMT = "%Y-%m-%dT%H:%M:%SZ"


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def normalize(s: str) -> str:
    """Minuscules, sans accents, espaces compactés."""
    return re.sub(r"\s+", " ", strip_accents(s.lower())).strip()


def content_hash(s: str) -> str:
    return hashlib.sha256(normalize(s).encode("utf-8")).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(UTC).strftime(ISO_FMT)


def to_iso(value: str | None) -> str:
    """Normalise une date ISO 8601 en UTC. Lève ValueError si invalide."""
    if not value:
        return utc_now_iso()
    dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).strftime(ISO_FMT)


def dedup_key(source: str, external_id: str | None, text_hash: str, created_at: str) -> str:
    """Clé d'unicité d'un retour.

    Avec external_id : la source fait foi, donc deux clients distincts gardent
    deux lignes même si le texte est identique (CF-01).
    Sans external_id : texte + jour, pour ne pas fusionner un « Merci ! » de
    mars avec celui de novembre.
    """
    if external_id:
        return f"{source}|{external_id}"
    return f"{source}|{text_hash}|{created_at[:10]}"
