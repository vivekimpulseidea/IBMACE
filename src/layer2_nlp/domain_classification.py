from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, List, Optional

DOMAIN_LABELS = [
    "banking wealth management integration",
    "payment processing integration",
    "insurance integration",
    "general enterprise integration",
]

DOMAIN_LABEL_MAP = {
    "banking wealth management integration": "banking_wealth_management",
    "payment processing integration": "payment_processing",
    "insurance integration": "insurance",
    "general enterprise integration": "general_integration",
}

DOMAIN_KEYWORDS = {
    "banking_wealth_management": [
        "account",
        "customer",
        "wealth",
        "portfolio",
        "banking",
        "core-wm",
        "investment",
    ],
    "payment_processing": [
        "payment",
        "settlement",
        "ach",
        "wire",
        "sepa",
        "mt103",
        "transaction",
    ],
    "insurance": ["policy", "claim", "underwriting", "insurance", "premium"],
}

DEFAULT_DOMAIN = "general_integration"

# Keyword confidence (0.5-0.95, derived from a hit count) and zero-shot NLI
# confidence are not calibrated to the same scale -- comparing them directly
# (e.g. 0.75 keyword vs 0.349 BERT) treats "more keyword hits" and "more
# certain about a label" as the same quantity. Keyword scoring is treated as
# the prior; BERT only overrides it when it clears a high absolute bar of its
# own, not merely a higher number than an unrelated heuristic's score.
BERT_OVERRIDE_THRESHOLD = 0.75


@lru_cache(maxsize=1)
def _get_domain_classifier() -> Optional[Any]:
    try:
        from transformers import pipeline

        return pipeline(
            "zero-shot-classification",
            model="typeform/distilbert-base-uncased-mnli",
        )
    except Exception:
        return None


def _classify_by_keywords(text: str) -> Dict[str, Any]:
    text_lower = text.lower()
    scores = {
        domain: sum(1 for keyword in keywords if keyword in text_lower)
        for domain, keywords in DOMAIN_KEYWORDS.items()
    }
    best_domain = max(scores, key=scores.get)
    best_score = scores[best_domain]

    if best_score == 0:
        return {
            "domain": DEFAULT_DOMAIN,
            "domain_confidence": 0.5,
            "domain_method": "keywords",
        }

    confidence = min(0.95, 0.55 + (best_score * 0.1))
    return {
        "domain": best_domain,
        "domain_confidence": round(confidence, 3),
        "domain_method": "keywords",
    }


def _classify_by_bert(text: str) -> Optional[Dict[str, Any]]:
    classifier = _get_domain_classifier()
    if classifier is None:
        return None

    result = classifier(text, DOMAIN_LABELS, multi_label=False)
    label = DOMAIN_LABEL_MAP.get(result["labels"][0], DEFAULT_DOMAIN)
    return {
        "domain": label,
        "domain_confidence": round(float(result["scores"][0]), 3),
        "domain_method": "bert_zero_shot",
    }


def classify_domain(text: str) -> Dict[str, Any]:
    keyword_result = _classify_by_keywords(text)
    bert_result = _classify_by_bert(text)

    if bert_result is None:
        return keyword_result

    if (
        bert_result["domain_confidence"] >= BERT_OVERRIDE_THRESHOLD
        and bert_result["domain_confidence"] >= keyword_result["domain_confidence"]
    ):
        return bert_result

    return {
        **keyword_result,
        "domain_bert_candidate": bert_result["domain"],
        "domain_bert_confidence": bert_result["domain_confidence"],
    }
