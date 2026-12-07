"""Taxonomie : chargement du YAML, liste fermée pour le LLM, synchronisation en base."""

from functools import lru_cache

import yaml

from api.config import ROOT
from api.db import tx

TAXONOMY_PATH = ROOT / "docs" / "taxonomy.yml"


@lru_cache(maxsize=1)
def load_taxonomy() -> dict:
    return yaml.safe_load(TAXONOMY_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def family_labels() -> dict[str, str]:
    return {f["key"]: f["label"] for f in load_taxonomy().get("families", [])}


def topic_keys() -> list[str]:
    return [t["key"] for t in load_taxonomy()["topics"]]


def prompt_catalog() -> str:
    """Liste fermée remise au LLM : il choisit une clé existante, il n'en invente pas."""
    lines = []
    for t in load_taxonomy()["topics"]:
        if t.get("reserved"):
            continue
        lines.append(f"- {t['key']} : {t.get('description') or t['label']}")
    lines.append("- other : retour non rattachable à un thème connu")
    return "\n".join(lines)


def sync_taxonomy(conn) -> None:
    """Amorce les thèmes du YAML dans la base, sans écraser ceux déjà présents.

    Le YAML reste la source du prompt (liste fermée) ; la base porte le libellé
    affiché, qu'un analyste peut renommer. Une évolution du YAML sur une clé
    déjà en base ne se propage donc pas : supprimer la ligne, ou repartir d'une
    base vierge.
    """
    tax = load_taxonomy()
    families = {f["key"]: f["label"] for f in tax.get("families", [])}
    with tx(conn):
        for t in tax["topics"]:
            conn.execute(
                """INSERT INTO topic(key, label, family, description) VALUES (?,?,?,?)
                   ON CONFLICT(key) DO NOTHING""",
                (t["key"], t["label"], families.get(t.get("family")), t.get("description")),
            )
