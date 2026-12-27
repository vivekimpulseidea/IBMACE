from __future__ import annotations

import hashlib
from typing import Any, Dict, List

_MEMORY_STORE: List[Dict[str, Any]] = []


def reset_memory_store() -> None:
    _MEMORY_STORE.clear()


def _fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def record_context(
    cleaned_input: str,
    intents_and_entities: Dict[str, Any],
    domain_metadata: Dict[str, Any],
    reasoning: Dict[str, Any],
) -> Dict[str, Any]:
    entry = {
        "fingerprint": _fingerprint(cleaned_input),
        "domain": domain_metadata.get("domain"),
        "banking_system": domain_metadata.get("banking_system"),
        "intent": intents_and_entities.get("intent"),
        "protocol_config": reasoning.get("protocol_config"),
        "complexity": domain_metadata.get("complexity_assessment"),
    }
    _MEMORY_STORE.append(entry)

    similar_runs = [
        item
        for item in _MEMORY_STORE[:-1]
        if item.get("domain") == entry["domain"]
        or item.get("intent") == entry["intent"]
    ]

    return {
        "session_entries": len(_MEMORY_STORE),
        "similar_runs": len(similar_runs),
        "context_summary": (
            f"Tracked {len(_MEMORY_STORE)} run(s); "
            f"{len(similar_runs)} prior run(s) share domain or intent."
        ),
        "latest_entry": entry,
    }
