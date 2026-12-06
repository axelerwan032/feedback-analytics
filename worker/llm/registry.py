"""Construction de l'analyseur à partir de la ligne `provider_credential` active.

Le worker relit la base à chaque cycle : activer un fournisseur dans l'interface
change le comportement sans redémarrage.
"""

from api.crypto import decrypt
from worker.llm.base import Analyzer
from worker.llm.fake import FakeAnalyzer
from worker.llm.gemini import GeminiAnalyzer
from worker.llm.openai_compat import OpenAICompatAnalyzer

OLLAMA_BASE = "http://localhost:11434/v1"


def build(row) -> Analyzer:
    """Instancie l'adaptateur correspondant à une ligne de provider_credential."""
    kind = row["kind"]
    if kind == "fake":
        return FakeAnalyzer()

    api_key = decrypt(row["api_key_encrypted"]) if row["api_key_encrypted"] else ""

    if kind == "gemini":
        return GeminiAnalyzer(model=row["model"], api_key=api_key, base_url=row["base_url"])
    if kind == "ollama":
        # Ollama expose une API compatible OpenAI sur /v1 ; aucune clé requise.
        return OpenAICompatAnalyzer(
            model=row["model"], api_key="ollama", base_url=row["base_url"] or OLLAMA_BASE
        )
    return OpenAICompatAnalyzer(model=row["model"], api_key=api_key, base_url=row["base_url"])


def from_db(conn) -> tuple[Analyzer | None, dict | None]:
    """Retourne (analyseur, ligne). (None, None) = aucune clé : repli heuristique."""
    row = conn.execute("SELECT * FROM provider_credential WHERE is_default=1 LIMIT 1").fetchone()
    if row is None:
        return None, None
    return build(row), dict(row)
