from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, List

import spacy
from spacy.language import Language

PROTOCOL_KEYWORDS = {
    "mq": "MQ",
    "ibm mq": "MQ",
    "http": "HTTP",
    "https": "HTTP",
    "rest": "REST",
    "soap": "SOAP",
    "kafka": "Kafka",
    "ftp": "FTP",
    "sftp": "SFTP",
}

FORMAT_KEYWORDS = {
    "xml": "XML",
    "json": "JSON",
    "csv": "CSV",
    "xsd": "XSD",
    "yaml": "YAML",
}

ACTION_KEYWORDS = {
    "transform": "transform",
    "convert": "transform",
    "map": "map",
    "route": "route",
    "enrich": "enrich",
    "validate": "validate",
}

CHANNEL_PATTERN = re.compile(r"\b(?:MQ|HTTP|REST|SOAP|Kafka)\s+channel\b", re.IGNORECASE)


@lru_cache(maxsize=1)
def get_nlp() -> Language:
    try:
        return spacy.load("en_core_web_sm")
    except OSError:
        return spacy.blank("en")


def _detect_artifacts_required(text_lower: str) -> List[str]:
    """Multi-label: a requirement can need both ESQL and XSD generation at
    once. Checked independently rather than as an if/elif priority chain --
    a requirement mentioning both "transform" and "the customer schema"
    correctly requires both artifacts instead of one keyword suppressing
    the other (the previous single-intent design's core defect)."""
    artifacts: List[str] = []
    if any(kw in text_lower for kw in ("transform", "convert", "map", "route")):
        artifacts.append("esql")
    if any(kw in text_lower for kw in ("schema", "xsd", "validate")):
        artifacts.append("xsd")
    if not artifacts:
        # No specific signal either way -- generate both rather than
        # guessing a single one.
        artifacts = ["esql", "xsd"]
    return artifacts


def _summarize_intent(artifacts_required: List[str]) -> str:
    """Derived, human-readable label kept for logging/memory continuity.
    No longer the control-flow signal -- planning branches on
    artifacts_required directly, see _detect_artifacts_required."""
    has_esql = "esql" in artifacts_required
    has_xsd = "xsd" in artifacts_required
    if has_esql and has_xsd:
        return "generate_integration_artifacts"
    if has_xsd:
        return "generate_schema"
    return "generate_esql_mapping"


def _detect_keywords(text_lower: str, mapping: Dict[str, str]) -> List[str]:
    found = {value for key, value in mapping.items() if key in text_lower}
    return sorted(found)


def _extract_spacy_entities(doc: Any) -> List[Dict[str, str]]:
    return [{"text": ent.text, "label": ent.label_} for ent in doc.ents]


def _extract_channel_entities(text: str) -> List[Dict[str, str]]:
    return [
        {"text": match.group(0), "label": "CHANNEL"}
        for match in CHANNEL_PATTERN.finditer(text)
    ]


def extract_intents_and_entities(text: str) -> Dict[str, Any]:
    doc = get_nlp()(text)
    text_lower = text.lower()

    entities = _extract_spacy_entities(doc) + _extract_channel_entities(text)
    artifacts_required = _detect_artifacts_required(text_lower)

    return {
        "artifacts_required": artifacts_required,
        "intent": _summarize_intent(artifacts_required),
        "entities": entities,
        "protocols": _detect_keywords(text_lower, PROTOCOL_KEYWORDS),
        "formats": _detect_keywords(text_lower, FORMAT_KEYWORDS),
        "actions": _detect_keywords(text_lower, ACTION_KEYWORDS),
    }
