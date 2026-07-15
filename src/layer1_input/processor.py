from __future__ import annotations

from typing import Any, Dict

from src.layer1_input.intent_extraction import extract_intents_and_entities
from src.layer1_input.normalization import normalize_input
from src.layer1_input.redaction import redact_pii


def process_raw_input(raw_input: str) -> Dict[str, Any]:
    normalized, warnings = normalize_input(raw_input)
    cleaned, redactions = redact_pii(normalized)
    intents = extract_intents_and_entities(cleaned)

    if warnings:
        intents["input_warnings"] = warnings
    if redactions:
        intents["redactions"] = redactions

    return {
        "cleaned_input": cleaned,
        "intents_and_entities": intents,
    }
