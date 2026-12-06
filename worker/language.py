"""Détection grossière de langue (fr / en / other) par mots-outils."""

import re

from api.textutil import normalize

_FR = {
    "le",
    "la",
    "les",
    "un",
    "une",
    "des",
    "et",
    "est",
    "pas",
    "pour",
    "que",
    "je",
    "mais",
    "avec",
    "dans",
    "tres",
    "de",
    "du",
    "au",
    "ce",
    "mon",
    "ma",
    "il",
    "elle",
    "nous",
    "vous",
}
_EN = {
    "the",
    "and",
    "is",
    "was",
    "for",
    "with",
    "not",
    "but",
    "this",
    "that",
    "my",
    "very",
    "it",
    "to",
    "of",
    "are",
    "have",
    "had",
    "i",
}


def detect_language(text: str) -> str:
    tokens = re.findall(r"[a-z]+", normalize(text))
    fr = sum(t in _FR for t in tokens)
    en = sum(t in _EN for t in tokens)
    if fr == 0 and en == 0:
        return "other"
    return "fr" if fr >= en else "en"
