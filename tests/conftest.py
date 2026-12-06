import os
import tempfile

# Doit être posé AVANT l'import de l'application.
_tmp = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(_tmp, "test.db")
os.environ["API_KEY"] = "test-key"

import pytest
from fastapi.testclient import TestClient

from api.db import connect, init_db
from api.main import app

HEADERS = {"X-API-Key": "test-key"}


@pytest.fixture()
def client():
    init_db()
    conn = connect()
    conn.executescript("DELETE FROM analysis; DELETE FROM feedback;")
    conn.close()
    with TestClient(app) as c:
        yield c
