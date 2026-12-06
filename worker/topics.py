"""Assignation de thème par mots-clés de la taxonomie (repli sans LLM)."""

import re
from functools import lru_cache

from api.taxonomy import load_taxonomy
from api.textutil import normalize


@lru_cache(maxsize=1)
def _compiled() -> list[tuple[str, re.Pattern]]:
    """Compile les mots-clés une fois. « * » en fin de mot = préfixe."""
    compiled = []
    for topic in load_taxonomy()["topics"]:
        if topic.get("reserved"):
            continue
        keywords = topic.get("keywords") or []
        if not keywords:
            continue
        parts = [re.escape(normalize(k)).replace(r"\*", r"\w*") for k in keywords]
        compiled.append((topic["key"], re.compile(r"\b(?:" + "|".join(parts) + r")\b")))
    return compiled


def assign_topic(text: str) -> tuple[str, float]:
    """Retourne (clé du thème, confiance). 'other' si aucun mot-clé ne matche."""
    norm = normalize(text)
    best_key, best_hits = "other", 0
    for key, pattern in _compiled():
        hits = len(pattern.findall(norm))
        if hits > best_hits:
            best_key, best_hits = key, hits
    if best_hits == 0:
        return "other", 0.0
    return best_key, round(min(1.0, 0.4 + 0.2 * (best_hits - 1)), 2)
