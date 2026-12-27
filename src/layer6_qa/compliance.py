from __future__ import annotations

from typing import Any, Dict

from src.layer6_qa.exceptions import ValidationError

BANKING_DOMAINS = frozenset({"banking_wealth_management", "payment_processing"})


def validate_compliance(domain_metadata: Dict[str, Any]) -> None:
    domain = domain_metadata.get("domain")
    if domain in BANKING_DOMAINS and not domain_metadata.get("banking_system"):
        raise ValidationError(
            "Compliance validation failed: banking_system required for banking domain"
        )