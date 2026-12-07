"""Worker : analyse, repli heuristique, historique des analyses, confidentialité."""

from api.db import connect
from tests.conftest import HEADERS
from worker.llm.base import ProviderError
from worker.llm.fake import FakeAnalyzer
from worker.pipeline import claim_next, recover_stuck, run_pending

LIVRAISON = "Commande arrivée avec 5 jours de retard, aucun message pour prévenir."


def _post(client, content: str = LIVRAISON, **kwargs):
    body = {"content": content, "source": "t", "rating": 2, **kwargs}
    return client.post("/v1/feedback", json=body, headers=HEADERS)


def test_fake_provider_analyzes(client):
    fid = _post(client).json()["id"]
    assert run_pending(connect(), FakeAnalyzer()) == 1

    body = client.get(f"/v1/feedback/{fid}").json()
    assert body["status"] == "analyzed"
    assert body["sentiment"] == "negative"
    assert body["topic_key"] == "livraison.delais"
    assert body["predicted_by"] == "llm"
    assert body["summary"]
    assert body["history"][0]["run_no"] == 1


def test_without_provider_uses_heuristic(client):
    fid = _post(client).json()["id"]
    run_pending(connect(), None)

    body = client.get(f"/v1/feedback/{fid}").json()
    assert body["status"] == "analyzed"
    assert body["predicted_by"] == "heuristic"
    assert body["model"] == "heuristique-v1"
    assert body["topic_key"] == "livraison.delais"


def test_provider_failure_falls_back_and_is_traced(client):
    class Quota(FakeAnalyzer):
        def analyze(self, *args, **kwargs):
            raise ProviderError("quota fournisseur (429)", retryable=True)

    fid = _post(client).json()["id"]
    run_pending(connect(), Quota())

    body = client.get(f"/v1/feedback/{fid}").json()
    assert body["status"] == "analyzed"
    assert body["predicted_by"] == "heuristic"
    conn = connect()
    row = conn.execute(
        "SELECT fallback_reason FROM analysis WHERE feedback_id=?", (fid,)
    ).fetchone()
    assert "429" in row["fallback_reason"]


def test_reanalysis_appends_history(client):
    fid = _post(client).json()["id"]
    conn = connect()
    run_pending(conn, FakeAnalyzer())
    conn.execute("UPDATE feedback SET status='queued', attempts=0 WHERE id=?", (fid,))
    run_pending(conn, FakeAnalyzer())

    body = client.get(f"/v1/feedback/{fid}").json()
    assert [h["run_no"] for h in body["history"]] == [2, 1]
    assert sum(h["is_current"] for h in body["history"]) == 1


def test_pii_never_reaches_analyzer(client):
    seen = []

    class Spy(FakeAnalyzer):
        def analyze(self, text, **kwargs):
            seen.append(text)
            return super().analyze(text, **kwargs)

    _post(client, content="Contactez-moi : jean.dupont@mail.com, retard de livraison")
    run_pending(connect(), Spy())

    assert seen and "@" not in seen[0]
    assert "<EMAIL>" in seen[0]


def test_no_loss_when_worker_stops(client):
    fid = _post(client).json()["id"]
    conn = connect()
    row = claim_next(conn)  # le worker prend le job puis « meurt »
    assert row["id"] == fid
    assert (
        conn.execute("SELECT status FROM feedback WHERE id=?", (fid,)).fetchone()[0] == "processing"
    )
    assert recover_stuck(conn) == 1
    run_pending(conn, FakeAnalyzer())
    assert client.get(f"/v1/feedback/{fid}").json()["status"] == "analyzed"


def test_failed_after_three_attempts(client):
    class Boom(FakeAnalyzer):
        def analyze(self, *args, **kwargs):
            raise RuntimeError("panne inattendue")

    fid = _post(client).json()["id"]
    conn = connect()
    for _ in range(3):
        run_pending(conn, Boom())

    body = client.get(f"/v1/feedback/{fid}").json()
    assert body["status"] == "failed"
    assert body["attempts"] == 3
    assert "panne inattendue" in body["last_error"]


def test_analysis_topic_always_exists_in_taxonomy(client):
    """La clé de thème écrite doit exister : la base le garantit par clé étrangère."""
    _post(client).json()
    run_pending(connect(), FakeAnalyzer())
    conn = connect()
    orphans = conn.execute(
        "SELECT COUNT(*) AS n FROM analysis a "
        "LEFT JOIN topic t ON t.key = a.topic_key WHERE t.key IS NULL"
    ).fetchone()["n"]
    assert orphans == 0


def test_reanalyze_puts_the_feedback_back_in_queue(client):
    """EF-14 : un retour analysé ou en échec doit pouvoir être relancé à la main."""
    fid = _post(client).json()["id"]
    conn = connect()
    run_pending(conn, FakeAnalyzer())

    response = client.post(f"/v1/feedback/{fid}/reanalyze", headers=HEADERS)
    assert response.status_code == 202
    assert response.json()["status"] == "queued"

    run_pending(conn, FakeAnalyzer())
    body = client.get(f"/v1/feedback/{fid}").json()
    assert [run["run_no"] for run in body["history"]] == [2, 1]


def test_reanalyze_unknown_id_returns_404(client):
    response = client.post("/v1/feedback/999999/reanalyze", headers=HEADERS)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
