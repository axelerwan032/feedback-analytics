"""Session d'administration : mot de passe unique, cookie signé, aucun état serveur."""

import hmac

from fastapi import APIRouter, Cookie, Header, Response

from api.config import SESSION_COOKIE, SESSION_TTL_S, api_key
from api.schemas import LoginIn
from api.security import check_password, issue_session, session_valid

router = APIRouter(prefix="/v1/auth", tags=["auth"])


@router.post("/login")
def login(body: LoginIn, response: Response):
    check_password(body.password)
    response.set_cookie(
        SESSION_COOKIE, issue_session(), httponly=True, samesite="lax", max_age=SESSION_TTL_S
    )
    return {"authenticated": True}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"authenticated": False}


@router.get("/me")
def me(
    session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
    x_api_key: str | None = Header(default=None),
):
    """Indique si la requête porte une session ou une clé API valide."""
    by_key = bool(x_api_key) and hmac.compare_digest(x_api_key, api_key())
    return {"authenticated": session_valid(session) or by_key}
