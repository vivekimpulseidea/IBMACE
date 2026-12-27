from __future__ import annotations

from typing import Any, Dict

import textstat


def assess_complexity(text: str, intents_and_entities: Dict[str, Any] | None = None) -> Dict[str, Any]:
    intents_and_entities = intents_and_entities or {}
    word_count = textstat.lexicon_count(text)
    sentence_count = max(textstat.sentence_count(text), 1)
    flesch = textstat.flesch_reading_ease(text)

    score = 0
    if word_count >= 25:
        score += 1
    if sentence_count >= 3:
        score += 1
    if len(intents_and_entities.get("protocols", [])) > 1:
        score += 1
    if len(intents_and_entities.get("formats", [])) > 1:
        score += 1
    if len(intents_and_entities.get("actions", [])) > 1:
        score += 1
    if flesch < 45:
        score += 1

    if score >= 4:
        level = "HIGH"
    elif score >= 2:
        level = "MEDIUM"
    else:
        level = "LOW"

    return {
        "complexity_assessment": level,
        "complexity_score": score,
        "text_metrics": {
            "word_count": word_count,
            "sentence_count": sentence_count,
            "flesch_reading_ease": round(flesch, 2),
        },
    }
