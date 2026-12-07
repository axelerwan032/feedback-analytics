"""Ingestion : idempotence, dédoublonnage (CF-01), validation, lots, recherche."""

from api.db import connect
from api.taxonomy import topic_keys
from tests.conftest import HEADERS


def _post(client, **kwargs):
    body = {
        "content": "Commande arrivée avec 5 jours de retard.",
        "source": "t",
        "rating": 2,
        **kwargs,
    }
    return client.post("/v1/feedback", json=body, headers=HEADERS)


def test_auth_required(client):
    assert client.post("/v1/feedback", json={"content": "x"}).status_code == 401


def test_create_and_dedup(client):
    first, second = _post(client), _post(client)
    assert first.status_code == 202 and first.json()["status"] == "queued"
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["deduplicated"] is True
    assert client.get("/v1/feedback").json()["total"] == 1


def test_same_content_distinct_external_ids_keeps_two_rows(client):
    """EF-04 : deux clients distincts ne doivent pas être fusionnés."""
    a = _post(client, external_id="resp-1")
    b = _post(client, external_id="resp-2")
    assert a.json()["id"] != b.json()["id"]
    assert client.get("/v1/feedback").json()["total"] == 2


def test_idempotency_key_header_is_accepted(client):
    """Une répétition avec le même external_id est dédoublonnée, pas dupliquée."""
    first = _post(client, external_id="resp-9")
    again = _post(client, external_id="resp-9")
    assert again.json()["id"] == first.json()["id"]
    assert again.json()["deduplicated"] is True


def test_validation_format(client):
    blank = client.post("/v1/feedback", json={"content": "   "}, headers=HEADERS)
    assert blank.status_code == 422
    error = blank.json()["error"]
    assert error["code"] == "validation_error" and error["field"] == "content"

    too_long = client.post("/v1/feedback", json={"content": "x" * 5001}, headers=HEADERS)
    assert too_long.status_code == 422

    bad_rating = client.post("/v1/feedback", json={"content": "ok", "rating": 9}, headers=HEADERS)
    assert bad_rating.status_code == 422


def test_batch_limits(client):
    ok = [{"content": f"avis {i}", "source": "b"} for i in range(500)]
    assert client.post("/v1/feedback/batch", json={"items": ok}, headers=HEADERS).status_code == 202

    ko = [{"content": f"avis {i}", "source": "b"} for i in range(501)]
    assert client.post("/v1/feedback/batch", json={"items": ko}, headers=HEADERS).status_code == 422


def test_batch_reports_deduplication(client):
    payload = {
        "items": [
            {"content": "même texte", "source": "b", "external_id": "x"},
            {"content": "même texte", "source": "b", "external_id": "x"},
        ]
    }
    body = client.post("/v1/feedback/batch", json=payload, headers=HEADERS).json()
    assert body["accepted"] == 1 and body["deduplicated"] == 1


def test_search_ignores_accents(client):
    _post(client, content="La réception du colis était parfaite", external_id="1")
    with_accent = client.get("/v1/feedback", params={"q": "réception"}).json()
    without_accent = client.get("/v1/feedback", params={"q": "reception"}).json()
    assert with_accent["total"] == without_accent["total"] == 1


def test_detail_404_format(client):
    response = client.get("/v1/feedback/999999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_detail_contains_history(client):
    fid = _post(client).json()["id"]
    body = client.get(f"/v1/feedback/{fid}").json()
    assert body["content"].startswith("Commande arrivée")
    assert body["history"] == []  # aucune analyse avant le worker


def test_taxonomy_is_loaded_in_db(client):
    keys = topic_keys()
    assert len(keys) == 41, f"40 thèmes + other attendus, trouvés {len(keys)}"
    conn = connect()
    stored = conn.execute("SELECT COUNT(*) AS n FROM topic").fetchone()["n"]
    assert stored == len(keys)
    labels = conn.execute("SELECT family FROM topic WHERE key='livraison.delais'").fetchone()
    assert labels["family"] == "Livraison"
