"""Agrégats et taxonomie : ce que le tableau de bord affiche."""

from api.db import connect
from tests.conftest import HEADERS
from worker.llm.fake import FakeAnalyzer
from worker.pipeline import run_pending


def _post(client, content: str, **kwargs):
    body = {"content": content, "source": "t", "rating": 1, **kwargs}
    return client.post("/v1/feedback", json=body, headers=HEADERS)


def test_overview_reflects_the_analysis(client):
    _post(client, "Livraison en retard, colis abîmé et aucun suivi.")
    run_pending(connect(), FakeAnalyzer())

    body = client.get("/v1/analytics/overview?days=30").json()
    assert body["totals"] == {"feedback": 1, "analyzed": 1, "pending": 0, "failed": 0}
    assert body["sentiment"]["negative"] == 1.0
    assert body["routing"]["llm"] == 1
    assert body["top_negative_topics"][0]["key"] == "livraison.delais"
    assert body["satisfaction_score"] is not None


def test_timeseries_returns_days(client):
    _post(client, "Produit conforme et livraison rapide.")
    body = client.get("/v1/analytics/timeseries?days=30").json()
    assert len(body["points"]) == 1
    assert body["points"][0]["volume"] == 1


def test_topics_lists_the_whole_taxonomy(client):
    items = client.get("/v1/topics").json()["items"]
    assert len(items) == 41  # 40 thèmes + other
    assert {"key", "label", "family", "count"} <= set(items[0])


def test_topic_can_be_renamed_and_keeps_the_new_label(client):
    response = client.patch(
        "/v1/topics/livraison.delais", json={"label": "Délais constatés"}, headers=HEADERS
    )
    assert response.status_code == 200
    assert response.json()["label"] == "Délais constatés"
    # La synchronisation de démarrage ne doit pas écraser la modification.
    from api.db import init_db

    init_db()
    labels = {item["key"]: item["label"] for item in client.get("/v1/topics").json()["items"]}
    assert labels["livraison.delais"] == "Délais constatés"


def test_unknown_topic_returns_404(client):
    response = client.patch("/v1/topics/inexistant", json={"label": "x"}, headers=HEADERS)
    assert response.status_code == 404
