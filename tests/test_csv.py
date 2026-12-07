"""Import et export CSV : comptes exacts, rejets motivés, filtres partagés."""

from api.db import connect
from tests.conftest import HEADERS
from worker.llm.fake import FakeAnalyzer
from worker.pipeline import run_pending

CSV = """content,rating,created_at,source,external_id
Livraison en retard de trois jours,2,2026-11-01T10:00:00Z,mail,resp-1
Produit conforme et rapide,5,2026-11-02T09:00:00Z,mail,resp-2
,3,,mail,resp-3
Trop cher pour la qualité,9,,mail,resp-4
"""


def _import(client, text: str):
    return client.post(
        "/v1/import/csv",
        content=text.encode("utf-8"),
        headers={**HEADERS, "Content-Type": "text/csv"},
    )


def test_import_reports_exact_counts(client):
    body = _import(client, CSV).json()
    assert (body["read"], body["accepted"], body["rejected"]) == (4, 2, 2)
    assert body["delimiter"] == ","
    reasons = [error["reason"] for error in body["errors"]]
    assert reasons[0] == "content vide"
    assert "rating hors 1-5" in reasons[1]


def test_import_is_idempotent(client):
    _import(client, CSV)
    second = _import(client, CSV).json()
    assert second["accepted"] == 0
    assert second["deduplicated"] == 2
    assert client.get("/v1/feedback").json()["total"] == 2


def test_import_accepts_semicolon_delimiter(client):
    body = _import(client, "content;rating;source\nLivraison en retard;1;csv\n").json()
    assert body["delimiter"] == ";"
    assert body["accepted"] == 1


def test_import_requires_content_column(client):
    response = _import(client, "texte,note\nbonjour,5\n")
    assert response.status_code == 422
    assert response.json()["error"]["field"] == "content"


def test_import_requires_api_key(client):
    response = client.post(
        "/v1/import/csv", content=b"content\nx\n", headers={"Content-Type": "text/csv"}
    )
    assert response.status_code == 401


def test_imported_rows_are_analyzed_by_the_worker(client):
    _import(client, CSV)
    assert run_pending(connect(), FakeAnalyzer()) == 2
    items = client.get("/v1/feedback?status=analyzed").json()["items"]
    assert len(items) == 2
    assert items[0]["sentiment"] in {"positive", "negative", "neutral", "mixed"}


def test_export_has_bom_and_every_row(client):
    _import(client, CSV)
    response = client.get("/v1/export/feedback.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="feedback-' in response.headers["content-disposition"]
    text = response.text
    assert text.startswith("\ufeff"), "BOM UTF-8 attendu pour Excel"
    assert text.count("\n") == 3  # en-tête + 2 lignes valides
    assert "Livraison en retard de trois jours" in text


def test_export_applies_the_same_filters_as_the_list(client):
    _import(client, CSV)
    text = client.get("/v1/export/feedback.csv?q=retard").text
    assert "Livraison en retard" in text
    assert "Produit conforme" not in text
