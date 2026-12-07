"""Base SQLite : sept tables, aucun service à installer.

La file de jobs est la colonne `feedback.status` : `claim_next()` passe en
BEGIN IMMEDIATE pour que deux workers ne prennent jamais la même ligne, et
`recover_stuck()` remet en file les jobs d'un worker arrêté en plein travail.
"""

import sqlite3
from contextlib import closing, contextmanager

from api.config import db_path

SCHEMA = """
PRAGMA journal_mode=WAL;

-- ─────────── Fournisseurs LLM (BYOK) ───────────
CREATE TABLE IF NOT EXISTS provider_credential (
  id                INTEGER PRIMARY KEY,
  kind              TEXT NOT NULL
                      CHECK (kind IN ('gemini','openai_compat','ollama','fake')),
  label             TEXT NOT NULL,
  base_url          TEXT,
  model             TEXT NOT NULL,
  api_key_encrypted TEXT,
  masked_key        TEXT,
  status            TEXT NOT NULL DEFAULT 'unverified'
                      CHECK (status IN ('unverified','valid','invalid','quota_exceeded')),
  last_check_at     TEXT,
  last_error        TEXT,
  is_default        INTEGER NOT NULL DEFAULT 0,
  created_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_provider_default
  ON provider_credential(is_default) WHERE is_default = 1;

-- ─────────── Taxonomie ───────────
CREATE TABLE IF NOT EXISTS topic (
  key         TEXT PRIMARY KEY,
  label       TEXT NOT NULL,
  family      TEXT,
  description TEXT
);

-- ─────────── Retours ───────────
CREATE TABLE IF NOT EXISTS feedback (
  id           INTEGER PRIMARY KEY,
  external_id  TEXT,
  source       TEXT NOT NULL DEFAULT 'api',
  content      TEXT NOT NULL,
  content_norm TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  dedup_key    TEXT NOT NULL,
  language     TEXT,
  rating       INTEGER CHECK (rating BETWEEN 1 AND 5),
  created_at   TEXT NOT NULL,
  ingested_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  status       TEXT NOT NULL DEFAULT 'queued'
                 CHECK (status IN ('queued','processing','analyzed','failed')),
  attempts     INTEGER NOT NULL DEFAULT 0,
  last_error   TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_feedback_dedup ON feedback(dedup_key);
CREATE INDEX IF NOT EXISTS ix_feedback_status  ON feedback(status, id);
CREATE INDEX IF NOT EXISTS ix_feedback_created ON feedback(created_at);

-- ─────────── Analyses (historisées) ───────────
-- Une ré-analyse AJOUTE une ligne et déplace is_current : rien n'est écrasé.
CREATE TABLE IF NOT EXISTS analysis (
  id               INTEGER PRIMARY KEY,
  feedback_id      INTEGER NOT NULL REFERENCES feedback(id) ON DELETE CASCADE,
  run_no           INTEGER NOT NULL DEFAULT 1,
  sentiment        TEXT NOT NULL
                     CHECK (sentiment IN ('positive','negative','neutral','mixed')),
  sentiment_score  REAL NOT NULL CHECK (sentiment_score BETWEEN -1 AND 1),
  sentiment_conf   REAL,
  topic_key        TEXT NOT NULL REFERENCES topic(key),
  topic_confidence REAL,
  urgency          TEXT CHECK (urgency IN ('low','medium','high')),
  summary          TEXT,
  predicted_by     TEXT NOT NULL CHECK (predicted_by IN ('heuristic','llm')),
  fallback_reason  TEXT,
  provider         TEXT,
  model            TEXT NOT NULL,
  prompt_version   TEXT NOT NULL,
  tokens_in        INTEGER,
  tokens_out       INTEGER,
  latency_ms       INTEGER,
  is_current       INTEGER NOT NULL DEFAULT 1,
  created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (feedback_id, run_no)
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_analysis_current
  ON analysis(feedback_id) WHERE is_current = 1;
CREATE INDEX IF NOT EXISTS ix_analysis_sentiment ON analysis(sentiment, created_at);
CREATE INDEX IF NOT EXISTS ix_analysis_topic     ON analysis(topic_key);

-- ─────────── Consommation ───────────
CREATE TABLE IF NOT EXISTS usage_daily (
  day        TEXT NOT NULL,
  provider   TEXT NOT NULL,
  model      TEXT NOT NULL,
  requests   INTEGER NOT NULL DEFAULT 0,
  tokens_in  INTEGER NOT NULL DEFAULT 0,
  tokens_out INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, provider, model)
);

-- ─────────── État interne (heartbeat du worker) ───────────
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
"""


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


@contextmanager
def tx(conn: sqlite3.Connection, immediate: bool = False):
    """Transaction explicite (la connexion est en autocommit)."""
    conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
    try:
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def get_db():
    """Dépendance FastAPI : une connexion par requête."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Crée le fichier et les tables si besoin, puis synchronise la taxonomie."""
    from api.taxonomy import sync_taxonomy  # import local : évite le cycle db → taxonomy → db

    with closing(connect()) as conn:
        conn.executescript(SCHEMA)
        sync_taxonomy(conn)
