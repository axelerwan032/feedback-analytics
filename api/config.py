"""Configuration : un seul endroit lit l'environnement.

Valeurs lues à l'appel (pas à l'import) pour que les tests puissent les
surcharger après le démarrage de l'interpréteur.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Charge .env sans écraser ce qui est déjà défini dans l'environnement."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()

# Limites d'entrée (EF-02, EF-06)
MAX_CONTENT_CHARS = 5000
MAX_BATCH = 500

# Traitement
MAX_ATTEMPTS = 3
PROMPT_VERSION = "v1"


def db_path() -> Path:
    """Fichier SQLite. Surchargeable par DB_PATH (utilisé par les tests)."""
    return Path(os.getenv("DB_PATH", str(ROOT / "data" / "app.db")))


def api_key() -> str:
    """Clé d'ingestion attendue dans l'en-tête X-API-Key."""
    return os.getenv("API_KEY", "dev-key")
