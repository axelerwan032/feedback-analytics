"""Fournisseurs BYOK : chiffrement des clés, masquage, adaptateurs réseau."""

import httpx

from api.crypto import decrypt, mask
from api.db import connect
from tests.conftest import HEADERS
from worker.llm.base import OutputError, parse_output
from worker.llm.gemini import GeminiAnalyzer
from worker.llm.openai_compat import OpenAICompatAnalyzer

SECRET = "AIzaSyTESTKEY1234567890"
VALID = (
    '{"topic_key":"livraison.delais","sentiment":"negative","sentiment_score":-0.8,'
    '"confidence":0.9,"urgency":"high","summary":"Retard de livraison.","language":"fr"}'
)


def _create(client, **kwargs):
    body = {
        "kind": "gemini",
        "label": "Gemini Flash",
        "model": "gemini-2.0-flash",
        "api_key": SECRET,
        **kwargs,
    }
    return client.post("/v1/providers", json=body, headers=HEADERS)


def test_key_is_stored_encrypted_and_masked(client):
    response = _create(client)
    assert response.status_code == 201
    body = response.json()
    assert body["masked_key"] == mask(SECRET)
    assert SECRET not in str(body)

    conn = connect()
    row = conn.execute("SELECT api_key_encrypted, masked_key FROM provider_credential").fetchone()
    assert SECRET not in row["api_key_encrypted"]
    assert decrypt(row["api_key_encrypted"]) == SECRET

    listing = client.get("/v1/providers", headers=HEADERS).text
    assert SECRET not in listing


def test_gemini_requires_a_key(client):
    response = _create(client, api_key=None)
    assert response.status_code == 422
    assert response.json()["error"]["field"] == "api_key"


def test_admin_routes_need_authentication(client):
    assert client.get("/v1/providers").status_code == 401
    assert client.post("/v1/providers", json={}).status_code == 401


def test_login_issues_a_session_cookie(client):
    assert client.post("/v1/auth/login", json={"password": "mauvais"}).status_code == 401
    assert client.post("/v1/auth/login", json={"password": "test-admin"}).status_code == 200
    assert client.get("/v1/auth/me").json()["authenticated"] is True
    # La session suffit, sans en-tête X-API-Key :
    assert client.get("/v1/providers").status_code == 200


def test_only_one_default_provider(client):
    _create(client, label="Premier")
    _create(client, label="Second")
    conn = connect()
    defaults = conn.execute(
        "SELECT COUNT(*) AS n FROM provider_credential WHERE is_default=1"
    ).fetchone()["n"]
    assert defaults == 1


def test_delete_provider(client):
    pid = _create(client).json()["id"]
    assert client.delete(f"/v1/providers/{pid}", headers=HEADERS).status_code == 200
    assert client.get("/v1/providers", headers=HEADERS).json()["items"] == []


def test_openai_compatible_adapter_parses_json():
    def handler(request):
        assert request.headers["authorization"] == "Bearer sk-test"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": VALID}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 45},
            },
        )

    analyzer = OpenAICompatAnalyzer(
        model="gpt-test", api_key="sk-test", transport=httpx.MockTransport(handler)
    )
    output, usage = analyzer.analyze("retard", catalog="x", rating=2)
    assert output.topic_key == "livraison.delais"
    assert output.sentiment == "negative"
    assert (usage.tokens_in, usage.tokens_out) == (120, 45)


def test_openai_compatible_repairs_invalid_json():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        content = "voici ma réponse" if calls["n"] == 1 else VALID
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    analyzer = OpenAICompatAnalyzer(model="m", api_key="k", transport=httpx.MockTransport(handler))
    output, _ = analyzer.analyze("retard", catalog="x", rating=None)
    assert calls["n"] == 2
    assert output.topic_key == "livraison.delais"


def test_openai_compatible_retries_on_429():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={"error": "rate limited"})
        return httpx.Response(200, json={"choices": [{"message": {"content": VALID}}]})

    analyzer = OpenAICompatAnalyzer(model="m", api_key="k", transport=httpx.MockTransport(handler))
    output, _ = analyzer.analyze("retard", catalog="x", rating=None)
    assert calls["n"] == 2 and output.sentiment == "negative"


def test_gemini_adapter_parses_json():
    def handler(request):
        assert request.url.params["key"] == "gemini-key"
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": VALID}]}}],
                "usageMetadata": {"promptTokenCount": 90, "candidatesTokenCount": 30},
            },
        )

    analyzer = GeminiAnalyzer(
        model="gemini-2.0-flash", api_key="gemini-key", transport=httpx.MockTransport(handler)
    )
    output, usage = analyzer.analyze("retard", catalog="x", rating=2)
    assert output.urgency == "high"
    assert usage.tokens_in == 90


def test_unknown_topic_becomes_other():
    raw = (
        '{"topic_key":"theme.invente","sentiment":"neutral","sentiment_score":0,'
        '"confidence":0.4,"urgency":"low","summary":"x","language":"fr"}'
    )
    output = parse_output(raw, {"livraison.delais", "other"})
    assert output.topic_key == "other"


def test_output_without_json_raises():
    try:
        parse_output("je ne peux pas répondre", {"other"})
    except OutputError as exc:
        assert "JSON" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("une sortie non JSON doit lever OutputError")
