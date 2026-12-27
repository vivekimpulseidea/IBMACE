from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, List

import spacy
from spacy.language import Language

INTEGRATION_ENTITY_PATTERNS = [
    (re.compile(r"\b(?:inbound|outbound)\s+(\w+)\s+message\b", re.I), "MESSAGE_FLOW"),
    (re.compile(r"\bfrom\s+(\w+(?:\s+\w+)?)\s+(?:channel|queue|topic)\b", re.I), "SOURCE_ENDPOINT"),
    (re.compile(r"\binto\s+(?:a\s+)?(\w+(?:\s+\w+)?)\s+(?:payload|message|format)\b", re.I), "TARGET_FORMAT"),
    (re.compile(r"\b(customer|account|transaction|payment|portfolio|trade)\b", re.I), "BUSINESS_OBJECT"),
    (re.compile(r"\b(IBM\s+ACE|App\s+Connect|Integration\s+Bus|IIB)\b", re.I), "PLATFORM"),
]

DEDUP_KEYS = ("text", "label")


@lru_cache(maxsize=1)
def get_nlp() -> Language:
    try:
        return spacy.load("en_core_web_sm")
    except OSError:
        return spacy.blank("en")


def _extract_pattern_entities(text: str) -> List[Dict[str, str]]:
    entities: List[Dict[str, str]] = []
    for pattern, label in INTEGRATION_ENTITY_PATTERNS:
        for match in pattern.finditer(text):
            value = match.group(1) if match.lastindex else match.group(0)
            entities.append({"text": value.strip(), "label": label})
    return entities


def _extract_spacy_entities(doc: Any) -> List[Dict[str, str]]:
    return [{"text": ent.text, "label": ent.label_} for ent in doc.ents]


def _merge_entities(*groups: List[Dict[str, str]]) -> List[Dict[str, str]]:
    seen = set()
    merged: List[Dict[str, str]] = []
    for group in groups:
        for entity in group:
            key = (entity["text"].lower(), entity["label"])
            if key in seen:
                continue
            seen.add(key)
            merged.append(entity)
    return merged


def extract_entities(text: str, intents_and_entities: Dict[str, Any] | None = None) -> List[Dict[str, str]]:
    intents_and_entities = intents_and_entities or {}
    doc = get_nlp()(text)

    layer1_entities = intents_and_entities.get("entities", [])
    pattern_entities = _extract_pattern_entities(text)
    spacy_entities = _extract_spacy_entities(doc)

    protocol_entities = [
        {"text": protocol, "label": "PROTOCOL"}
        for protocol in intents_and_entities.get("protocols", [])
    ]
    format_entities = [
        {"text": fmt, "label": "FORMAT"}
        for fmt in intents_and_entities.get("formats", [])
    ]

    return _merge_entities(
        layer1_entities,
        pattern_entities,
        spacy_entities,
        protocol_entities,
        format_entities,
    )
