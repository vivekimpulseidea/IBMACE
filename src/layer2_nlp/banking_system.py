from __future__ import annotations

from typing import Any, Dict, Optional

BANKING_SYSTEM_KEYWORDS = {
    "Core-WM": ["core-wm", "core wm", "wealth management", "wealthmgmt"],
    "Temenos-T24": ["t24", "temenos", "temenos t24"],
    "Finacle": ["finacle", "infosys finacle"],
    "Murex": ["murex"],
    "SWIFT": ["swift", "mt103", "mt202", "iso 20022"],
    "FIS": ["fis", "fidelity national"],
}


def detect_banking_system(text: str, intents_and_entities: Dict[str, Any] | None = None) -> Optional[str]:
    """Returns a specific banking system name only when a real keyword/entity
    match names one. Returns None rather than guessing -- a generic banking
    domain or vocabulary like "account"/"customer" says the requirement is
    banking-related, not which of six specific systems it targets, and a
    guessed name would let Layer 6's compliance check pass on no real evidence."""
    text_lower = text.lower()
    intents_and_entities = intents_and_entities or {}

    for system, keywords in BANKING_SYSTEM_KEYWORDS.items():
        if any(keyword in text_lower for keyword in keywords):
            return system

    entities = intents_and_entities.get("entities", [])
    for entity in entities:
        entity_text = entity.get("text", "").lower()
        for system, keywords in BANKING_SYSTEM_KEYWORDS.items():
            if any(keyword in entity_text for keyword in keywords):
                return system

    return None
