"""Mask personally identifiable information in free text."""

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
