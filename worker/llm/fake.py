"""Fournisseur déterministe : aucun réseau, aucun coût.

Sert aux tests, à la CI et à la démonstration sans clé. Il ne contient aucun
modèle : il applique les heuristiques locales et renvoie le schéma attendu.
"""

from api.textutil import normalize
from worker.language import detect_language
from worker.llm.base import LLMOutput, Usage
from worker.sentiment import score_sentiment
from worker.topics import assign_topic

_HIGH_URGENCY = (
    "remboursement",
    "resiliation",
    "arnaque",
    "avocat",
    "plainte",
    "plus jamais",
    "refund",
    "cancel",
    "scam",
    "inadmissible",
)


class FakeAnalyzer:
    kind = "fake"
    model = "fake-v1"

    def analyze(self, text: str, *, catalog: str, rating: int | None) -> tuple[LLMOutput, Usage]:
        sentiment, score = score_sentiment(text, rating)
        topic, confidence = assign_topic(text)
        head = text.strip().split("\n")[0]
        summary = head if len(head) <= 200 else head[:199].rstrip() + "…"
        norm = normalize(text)
        if any(word in norm for word in _HIGH_URGENCY):
            urgency = "high"
        elif score <= -0.3:
            urgency = "medium"
        else:
            urgency = "low"
        return (
            LLMOutput(
                topic_key=topic,
                sentiment=sentiment,
                sentiment_score=score,
                confidence=confidence,
                urgency=urgency,
                summary=summary,
                language=detect_language(text),
            ),
            Usage(),
        )
