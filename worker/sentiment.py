"""Repli heuristique : sentiment par lexique, thème par mots-clés.

Ces trois modules servent quand aucune clé n'est configurée, quand le
fournisseur échoue, et dans les tests (déterminisme, aucun réseau).
"""

import re
from typing import Literal

from api.textutil import normalize

Sentiment = Literal["positive", "negative", "neutral", "mixed"]

POSITIVE = set(
    [
        "excellent",
        "excellente",
        "super",
        "parfait",
        "parfaite",
        "genial",
        "geniale",
        "rapide",
        "satisfait",
        "satisfaite",
        "content",
        "contente",
        "ravi",
        "ravie",
        "top",
        "recommande",
        "bon",
        "bonne",
        "bien",
        "merci",
        "agreable",
        "efficace",
        "impeccable",
        "formidable",
        "sympa",
        "serieux",
        "fiable",
        "conforme",
        "great",
        "good",
        "love",
        "loved",
        "fast",
        "perfect",
        "amazing",
        "happy",
        "helpful",
        "awesome",
        "nice",
    ]
)

NEGATIVE = set(
    [
        "retard",
        "retards",
        "nul",
        "nulle",
        "mauvais",
        "mauvaise",
        "decu",
        "decue",
        "deception",
        "horrible",
        "lent",
        "lente",
        "arnaque",
        "casse",
        "casses",
        "abime",
        "abimee",
        "abimes",
        "endommage",
        "endommagee",
        "probleme",
        "problemes",
        "panne",
        "bug",
        "inadmissible",
        "catastrophe",
        "inacceptable",
        "injoignable",
        "mecontent",
        "insatisfait",
        "honteux",
        "defectueux",
        "manquant",
        "erreur",
        "cher",
        "chere",
        "bad",
        "terrible",
        "awful",
        "late",
        "broken",
        "slow",
        "worst",
        "disappointed",
        "damaged",
        "scam",
        "rude",
        "impoli",
        "desagreable",
        "plante",
    ]
)

NEGATORS = {"pas", "jamais", "aucun", "aucune", "sans", "not", "never", "no", "non"}


def _clauses(text: str) -> list[list[str]]:
    """La négation ne traverse ni la ponctuation ni « mais / but »."""
    parts = re.split(r"[,;.!?:;\n]|\bmais\b|\bbut\b", normalize(text))
    return [re.findall(r"[a-z]+", p) for p in parts if p.strip()]


def score_sentiment(text: str, rating: int | None = None) -> tuple[Sentiment, float]:
    """Retourne (label, score dans [-1, 1])."""
    positive = negative = 0
    for tokens in _clauses(text):
        for index, token in enumerate(tokens):
            if token not in POSITIVE and token not in NEGATIVE:
                continue
            negated = any(t in NEGATORS for t in tokens[max(0, index - 3) : index])
            is_positive = (token in POSITIVE) != negated
            positive += is_positive
            negative += not is_positive

    hits = positive + negative
    lexicon = max(-1.0, min(1.0, (positive - negative) / 3))
    note = (rating - 3) / 2 if rating else None

    if note is None:
        score = lexicon
    elif hits == 0:
        score = note * 0.8
    else:
        score = 0.65 * lexicon + 0.35 * note

    score = round(max(-1.0, min(1.0, score)), 3)
    if positive >= 1 and negative >= 1 and abs(score) < 0.35:
        return "mixed", score
    if score >= 0.15:
        return "positive", score
    if score <= -0.15:
        return "negative", score
    return "neutral", score
