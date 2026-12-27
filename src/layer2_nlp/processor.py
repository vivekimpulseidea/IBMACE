from __future__ import annotations

from typing import Any, Dict, List

from src.layer2_nlp.banking_system import detect_banking_system
from src.layer2_nlp.complexity import assess_complexity
from src.layer2_nlp.direction import attribute_source_target
from src.layer2_nlp.domain_classification import classify_domain
from src.layer2_nlp.embedding import embed_text
from src.layer2_nlp.entity_extraction import extract_entities


def process_nlp(cleaned_input: str, intents_and_entities: Dict[str, Any] | None = None) -> Dict[str, Any]:
    intents_and_entities = intents_and_entities or {}

    domain_info = classify_domain(cleaned_input)
    intents_with_domain = {**intents_and_entities, "domain": domain_info["domain"]}

    complexity = assess_complexity(cleaned_input, intents_with_domain)
    entities = extract_entities(cleaned_input, intents_with_domain)
    banking_system = detect_banking_system(cleaned_input, intents_with_domain)
    direction = attribute_source_target(cleaned_input)

    domain_metadata: Dict[str, Any] = {
        "banking_system": banking_system,
        **domain_info,
        **complexity,
        "entities": entities,
        **direction,
    }

    embeddings: List[float] = embed_text(cleaned_input) if cleaned_input else []

    return {
        "domain_metadata": domain_metadata,
        "embeddings": embeddings,
    }
