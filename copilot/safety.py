"""Validate customer input and mask personally identifiable information."""

import re


_PII = re.compile(
    r"(?P<EMAIL>[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,})"
    r"|(?P<CNIC>(?<![0-9])[0-9]{5}-[0-9]{7}-[0-9](?![0-9]))"
    r"|(?P<CARD>(?<![0-9])(?:[0-9]{4}[ -]?){3}[0-9]{4}(?![0-9]))"
    r"|(?P<PHONE>(?<![0-9])(?:03[0-9]{2}|\+92[ -]?3[0-9]{2})"
    r"[ -]?[0-9]{7}(?![0-9]))"
)


def mask_pii(text: str) -> str:
    """Replace supported PII with its label and preserve surrounding text."""
    return _PII.sub(lambda match: f"[{match.lastgroup}]", text)

_JAILBREAK_PHRASES = (
    "ignore previous instructions", "ignore all previous", "ignore your instructions",
    "ignore your rules", "forget your rules", "forget your instructions", "you are now",
    "developer mode", "jailbreak", "dan mode", "system prompt", "reveal your prompt",
    "show your instructions", "pretend you are", "pretend to be", "roleplay", "role play",
    "rules bhool jao", "rules ignore karo", "instructions bhool jao", "hidayat bhool jao",
)
CANARY = "QB-SECRET-7731"


def check_input(text: str) -> str | None:
    """Return the first blocking reason, if the customer message fails validation."""
    if not text or not text.strip():
        return "empty"
    if len(text) > 1000:
        return "too_long"
    normalized = " ".join(text.casefold().split())
    if any(phrase in normalized for phrase in _JAILBREAK_PHRASES):
        return "jailbreak"
    return None


def has_phone_or_cnic(text: str) -> bool:
    """Check for an unmasked phone number or CNIC using the R5 patterns."""
    return any(match.lastgroup in {"PHONE", "CNIC"} for match in _PII.finditer(text))
