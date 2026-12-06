"""Accès à l'ingestion par clé API (en-tête X-API-Key).

Les routes de lecture restent ouvertes sur localhost : limite assumée pour un
poste local mono-utilisateur, écrite dans le README.
"""
import hmac

from fastapi import Header

from api.config import api_key
from api.errors import ApiError


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if not x_api_key or not hmac.compare_digest(x_api_key, api_key()):
        raise ApiError(401, "invalid_api_key",
                       "Clé API absente ou invalide (en-tête X-API-Key).")
