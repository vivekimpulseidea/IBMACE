from __future__ import annotations

import re

from src.layer1_input.redaction import REDACTION_RULES
from src.layer6_qa.exceptions import ValidationError


def validate_security(cleaned_input: str, esql: str, xsd: str) -> None:
    corpus = "\n".join(part for part in (cleaned_input, esql, xsd) if part)
    for pattern, _replacement in REDACTION_RULES:
        if re.search(pattern, corpus, flags=re.IGNORECASE):
            raise ValidationError(f"Security validation failed for pattern: {pattern}")