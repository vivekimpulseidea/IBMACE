from __future__ import annotations

from typing import Any, Dict

BANKING_DOMAINS = frozenset({"banking_wealth_management", "payment_processing"})


def requires_human_approval(state: Dict[str, Any]) -> bool:
    domain = state.get("domain_metadata", {}).get("domain")
    return domain in BANKING_DOMAINS