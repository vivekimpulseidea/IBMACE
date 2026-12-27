from __future__ import annotations

import re
from typing import Any, Dict, List

from src.layer1_input.intent_extraction import FORMAT_KEYWORDS, PROTOCOL_KEYWORDS

# Same trailing noun vocabulary for both directions -- what makes a phrase
# "source" vs "target" is the leading preposition (from vs into/to), not a
# different set of nouns (a queue/API/service can equally be where a message
# comes from or where it's going).
_ENDPOINT_NOUNS = r"(?:channel|queue|topic|service|API|payload|message|format|endpoint|request|response)"

SOURCE_PATTERNS = [
    re.compile(rf"\bfrom\s+(?:the\s+)?([\w\s]+?)\s+{_ENDPOINT_NOUNS}\b", re.IGNORECASE),
    re.compile(r"\b(?:inbound|incoming)\s+([\w\s]+?)\s+(?:message|payload|request)\b", re.IGNORECASE),
]
TARGET_PATTERNS = [
    re.compile(rf"\b(?:into|to)\s+(?:a\s+|the\s+)?([\w\s]+?)\s+{_ENDPOINT_NOUNS}\b", re.IGNORECASE),
]


def _classify_tokens(phrase: str) -> Dict[str, List[str]]:
    """Re-classifies a captured span (e.g. "JSON REST") against the exact
    same keyword vocabularies Layer 1 uses, so "MQ" means the same thing
    everywhere in the pipeline."""
    phrase_lower = phrase.lower().strip()
    protocols: List[str] = []
    formats: List[str] = []

    # Multi-word keys (e.g. "ibm mq") checked against the whole phrase first.
    for key, value in PROTOCOL_KEYWORDS.items():
        if " " in key and key in phrase_lower:
            protocols.append(value)
    for key, value in FORMAT_KEYWORDS.items():
        if " " in key and key in phrase_lower:
            formats.append(value)

    # Then single-word keys, checked token by token.
    for token in phrase_lower.split():
        if token in PROTOCOL_KEYWORDS:
            protocols.append(PROTOCOL_KEYWORDS[token])
        if token in FORMAT_KEYWORDS:
            formats.append(FORMAT_KEYWORDS[token])

    return {"protocols": sorted(set(protocols)), "formats": sorted(set(formats))}


def _collect(text: str, patterns: List[re.Pattern]) -> Dict[str, List[str]]:
    protocols: List[str] = []
    formats: List[str] = []
    for pattern in patterns:
        for match in pattern.finditer(text):
            hit = _classify_tokens(match.group(1))
            protocols += hit["protocols"]
            formats += hit["formats"]
    return {"protocols": sorted(set(protocols)), "formats": sorted(set(formats))}


def attribute_source_target(text: str) -> Dict[str, Any]:
    """Best-effort attribution of protocols/formats to source vs target
    roles, using directional phrasing ("from X", "into/to Y"). Never
    guesses: direction_attributed is only True when BOTH sides resolved at
    least one protocol or format, so callers can safely fall back to the
    existing flat protocols/formats lists whenever the text doesn't
    actually support a confident split."""
    source = _collect(text, SOURCE_PATTERNS)
    target = _collect(text, TARGET_PATTERNS)

    direction_attributed = bool(
        (source["protocols"] or source["formats"]) and (target["protocols"] or target["formats"])
    )

    return {
        "source": source,
        "target": target,
        "direction_attributed": direction_attributed,
    }
