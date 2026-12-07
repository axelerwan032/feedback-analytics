"""Chiffrement des clés API fournies par l'utilisateur (BYOK).

La clé maîtresse vit dans .env (MASTER_ENCRYPTION_KEY). Sans elle, aucune clé
ne peut être enregistrée : mieux vaut refuser que stocker un secret en clair.
"""

from cryptography.fernet import Fernet, InvalidToken

from api.config import master_key
from api.errors import ApiError


class CryptoNotConfigured(ApiError):
    def __init__(self) -> None:
        super().__init__(
            503,
            "crypto_not_configured",
            "MASTER_ENCRYPTION_KEY absente : impossible de chiffrer une clé API. "
            "Générez-la avec : .venv/Scripts/python.exe -c "
            '"from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"',
        )


def _fernet() -> Fernet:
    key = master_key()
    if not key:
        raise CryptoNotConfigured()
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError) as exc:
        raise ApiError(
            503, "crypto_not_configured", f"MASTER_ENCRYPTION_KEY invalide ({exc})."
        ) from exc


def encrypt(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ApiError(
            409,
            "key_unreadable",
            "La clé enregistrée ne peut plus être déchiffrée : la clé maîtresse a "
            "changé. Réenregistrez le fournisseur.",
        ) from exc


def mask(secret: str) -> str:
    """Forme affichable : 4 premiers et 4 derniers caractères."""
    if not secret:
        return ""
    if len(secret) <= 12:
        return secret[:2] + "…" + secret[-2:]
    return f"{secret[:4]}…{secret[-4:]}"
