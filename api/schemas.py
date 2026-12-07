"""Schémas d'entrée de l'API."""

from pydantic import BaseModel, Field, field_validator

from api.config import MAX_BATCH, MAX_CONTENT_CHARS
from api.textutil import to_iso


class FeedbackIn(BaseModel):
    content: str = Field(min_length=1, max_length=MAX_CONTENT_CHARS)
    source: str = Field(default="api", min_length=1, max_length=100)
    external_id: str | None = Field(default=None, max_length=200)
    rating: int | None = Field(default=None, ge=1, le=5)
    created_at: str | None = None

    @field_validator("content")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Le champ 'content' ne peut pas être vide.")
        return v.strip()

    @field_validator("created_at")
    @classmethod
    def _iso(cls, v: str | None) -> str | None:
        if v is not None:
            try:
                to_iso(v)
            except ValueError:
                raise ValueError("created_at doit être une date ISO 8601.") from None
        return v


class BatchIn(BaseModel):
    items: list[FeedbackIn] = Field(min_length=1, max_length=MAX_BATCH)


class ProviderIn(BaseModel):
    """Fournisseur LLM fourni par l'utilisateur (BYOK)."""

    kind: str = Field(pattern="^(gemini|openai_compat|ollama|fake)$")
    label: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    base_url: str | None = Field(default=None, max_length=300)
    api_key: str | None = Field(default=None, max_length=500)
    make_default: bool = True

    @field_validator("base_url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        if v and not v.startswith(("http://", "https://")):
            raise ValueError("base_url doit commencer par http:// ou https://")
        return v.rstrip("/") if v else v


class LoginIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class TopicPatch(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
