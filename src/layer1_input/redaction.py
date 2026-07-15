from __future__ import annotations

import re
from typing import List, Tuple

REDACTION_RULES: List[Tuple[str, str]] = [
    (r"ACC-\d+", "[REDACTED_ACCOUNT]"),
    (r"\b\d{3}-\d{2}-\d{4}\b", "[REDACTED_SSN]"),
    (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[REDACTED_EMAIL]"),
    (r"\b(?:password|passwd|pwd)\s*[:=]\s*\S+", "[REDACTED_PASSWORD]"),
    (r"\b(?:secret|api[_-]?key|token)\s*[:=]\s*\S+", "[REDACTED_SECRET]"),
    (r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "[REDACTED_CARD]"),
    (r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", "[REDACTED_PHONE]"),
]


def redact_pii(text: str) -> tuple[str, list[dict]]:
    redacted = text
    redactions: list[dict] = []

    for pattern, replacement in REDACTION_RULES:
        matches = re.findall(pattern, redacted, flags=re.IGNORECASE)
        if matches:
            redactions.append({"type": replacement.strip("[]"), "count": len(matches)})
            redacted = re.sub(pattern, replacement, redacted, flags=re.IGNORECASE)

    return redacted, redactions
