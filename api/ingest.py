"""Insertion idempotente d'un retour (EF-01 à EF-04)."""
import sqlite3

from api.textutil import content_hash, dedup_key, normalize, to_iso


def insert_feedback(conn, *, content: str, source: str = "api",
                    external_id: str | None = None, rating: int | None = None,
                    created_at: str | None = None) -> tuple[int, bool]:
    """Insère un retour en 'queued'. Retourne (id, dédoublonné?)."""
    text_hash = content_hash(content)
    when = to_iso(created_at)
    key = dedup_key(source, external_id, text_hash, when)

    row = conn.execute("SELECT id FROM feedback WHERE dedup_key=?", (key,)).fetchone()
    if row:
        return row["id"], True

    try:
        cur = conn.execute(
            """INSERT INTO feedback(external_id, source, content, content_norm, content_hash,
                                    dedup_key, rating, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (external_id, source, content, normalize(content), text_hash, key, rating, when),
        )
        return cur.lastrowid, False
    except sqlite3.IntegrityError:
        # Course entre deux requêtes identiques : la ligne existe déjà.
        row = conn.execute("SELECT id FROM feedback WHERE dedup_key=?", (key,)).fetchone()
        return row["id"], True
