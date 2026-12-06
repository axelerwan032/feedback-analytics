"""Accès : clé d'ingestion + cookie de session signé (HMAC, stdlib).

Deux niveaux, volontairement simples pour un poste local mono-utilisateur :
- écriture de retours : en-tête X-API-Key
- administration (clés LLM) : X-API-Key **ou** cookie de session
Les lectures restent ouvertes sur localhost : limite assumée, notée au README.
"""

import base64
import hashlib
import hmac
import time

from fastapi import Cookie, Header

from api.config import SESSION_COOKIE, SESSION_TTL_S, admin_password, api_key, secret_key
from api.errors import ApiError


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if not x_api_key or not hmac.compare_digest(x_api_key, api_key()):
        raise ApiError(401, "invalid_api_key", "Clé API absente ou invalide (en-tête X-API-Key).")


def _sign(payload: str) -> str:
    return hmac.new(secret_key().encode(), payload.encode(), hashlib.sha256).hexdigest()


def issue_session() -> str:
    """Jeton = expiration signée. Aucun état côté serveur."""
    expires = str(int(time.time()) + SESSION_TTL_S)
    return base64.urlsafe_b64encode(f"{expires}.{_sign(expires)}".encode()).decode()


def session_valid(token: str | None) -> bool:
    if not token:
        return False
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        expires, signature = raw.split(".", 1)
    except (ValueError, UnicodeDecodeError):
        return False
    if not hmac.compare_digest(signature, _sign(expires)):
        return False
    return int(expires) > int(time.time())


def require_admin(
    x_api_key: str | None = Header(default=None),
    session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> None:
    """X-API-Key valide ou cookie de session valide : les deux ouvrent l'administration."""
    if x_api_key and hmac.compare_digest(x_api_key, api_key()):
        return
    if session_valid(session):
        return
    raise ApiError(
        401,
        "unauthorized",
        "Administration : fournissez X-API-Key ou connectez-vous sur POST /v1/auth/login.",
    )


def check_password(password: str) -> None:
    if not hmac.compare_digest(password, admin_password()):
        raise ApiError(401, "unauthorized", "Mot de passe incorrect.")
