"""Boucle du worker : python -m worker.run

Deux processus suffisent pour tout le système : l'API et ce worker. La file est
la table `feedback`, donc aucun broker à installer et rien à perdre au redémarrage.
"""

import logging
import time
from datetime import UTC, datetime

from api.db import connect, init_db
from worker.llm.registry import from_db
from worker.pipeline import recover_stuck, run_pending

POLL_SECONDS = 2
log = logging.getLogger("worker")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    init_db()
    conn = connect()
    log.info("worker démarré — %d job(s) repris en file", recover_stuck(conn))

    try:
        while True:
            conn.execute(
                "INSERT INTO kv(key, value) VALUES('worker_heartbeat', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (datetime.now(UTC).isoformat(),),
            )

            # Relecture à chaque cycle : un fournisseur activé est pris en compte
            # sans redémarrer le worker.
            analyzer, row = from_db(conn)
            done = run_pending(conn, analyzer, limit=50)
            if done:
                source = row["kind"] if row else "heuristique"
                log.info("%d retour(s) analysé(s) via %s", done, source)
            else:
                time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        log.info("arrêt demandé")


if __name__ == "__main__":
    main()
