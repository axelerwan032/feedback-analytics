"""Pseudonymisation par expressions régulières, appliquée AVANT tout appel LLM.

C'est la seule barrière qui empêche un email ou un IBAN de sortir de la machine.
Le test `test_pii_never_reaches_provider` la vérifie avec un fournisseur espion.
"""

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
_PHONE = re.compile(r"(?<![\w+])(?:\+|00)?\d(?:[\d .-]{7,}\d)(?!\w)")


def pseudonymize(text: str) -> str:
    text = _EMAIL.sub("<EMAIL>", text)
    text = _IBAN.sub("<IBAN>", text)
    return _PHONE.sub("<PHONE>", text)
