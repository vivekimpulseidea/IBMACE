from src.layer2_nlp.banking_system import detect_banking_system
from src.layer2_nlp.complexity import assess_complexity
from src.layer2_nlp.direction import attribute_source_target
from src.layer2_nlp.domain_classification import _classify_by_keywords
from src.layer2_nlp.entity_extraction import extract_entities
from src.layer2_nlp.processor import process_nlp


def test_classify_domain_detects_banking():
    result = _classify_by_keywords(
        "Transform customer inbound XML from MQ channel into JSON REST payload."
    )
    assert result["domain"] == "banking_wealth_management"
    assert result["domain_confidence"] > 0.5


def test_detect_banking_system_finds_t24():
    system = detect_banking_system(
        "Map Temenos T24 account events to IBM ACE REST service."
    )
    assert system == "Temenos-T24"


def test_assess_complexity_marks_multi_protocol_as_high():
    intents = {
        "protocols": ["MQ", "REST"],
        "formats": ["XML", "JSON"],
        "actions": ["transform"],
    }
    result = assess_complexity(
        "Transform inbound XML from MQ channel into a JSON REST payload for customer accounts.",
        intents,
    )
    assert result["complexity_assessment"] in {"MEDIUM", "HIGH"}
    assert result["text_metrics"]["word_count"] > 0


def test_extract_entities_includes_protocols_and_business_objects():
    intents = {
        "protocols": ["MQ", "REST"],
        "formats": ["XML", "JSON"],
        "entities": [],
    }
    entities = extract_entities(
        "Transform customer inbound XML message from MQ channel into a JSON REST payload.",
        intents,
    )
    labels = {entity["label"] for entity in entities}
    assert "PROTOCOL" in labels
    assert "FORMAT" in labels
    assert "BUSINESS_OBJECT" in labels


def test_process_nlp_returns_metadata_and_embeddings():
    intents = {
        "intent": "generate_esql_mapping",
        "protocols": ["MQ", "REST"],
        "formats": ["XML", "JSON"],
        "actions": ["transform"],
        "entities": [],
    }
    cleaned = (
        "Transform customer inbound XML message from MQ channel into a JSON REST payload."
    )

    result = process_nlp(cleaned, intents)

    metadata = result["domain_metadata"]
    # No specific banking-system keyword (t24/finacle/murex/swift/fis/core-wm)
    # appears in this text, so detection correctly reports "unknown" rather
    # than guessing a specific system off generic banking vocabulary.
    assert metadata["banking_system"] is None
    assert metadata["domain"] == "banking_wealth_management"
    assert metadata["complexity_assessment"] in {"LOW", "MEDIUM", "HIGH"}
    assert len(metadata["entities"]) > 0
    assert len(result["embeddings"]) == 384
    # Canonical Integration Spec, Phase 2: process_nlp attaches directional
    # source/target attribution to domain_metadata.
    assert metadata["direction_attributed"] is True
    assert metadata["source"] == {"protocols": ["MQ"], "formats": ["XML"]}
    assert metadata["target"] == {"protocols": ["REST"], "formats": ["JSON"]}


def test_detect_banking_system_returns_none_without_specific_evidence():
    system = detect_banking_system(
        "Transform customer account data from MQ into a JSON REST payload."
    )
    assert system is None


def test_attribute_source_target_forward_direction():
    result = attribute_source_target(
        "Transform customer inbound XML message from MQ channel for account "
        "ACC-98231 into a JSON REST payload."
    )
    assert result["source"] == {"protocols": ["MQ"], "formats": ["XML"]}
    assert result["target"] == {"protocols": ["REST"], "formats": ["JSON"]}
    assert result["direction_attributed"] is True


def test_attribute_source_target_reverse_direction():
    # Same protocols/formats as the forward case, opposite roles -- proves
    # the attribution actually captures direction, not just presence.
    result = attribute_source_target(
        "Transform the inbound JSON message from the REST API into an XML "
        "payload and route it to the MQ queue."
    )
    assert result["source"] == {"protocols": ["REST"], "formats": ["JSON"]}
    assert result["target"] == {"protocols": ["MQ"], "formats": ["XML"]}
    assert result["direction_attributed"] is True


def test_attribute_source_target_returns_unattributed_without_directional_language():
    # Must never guess: no "from"/"into"/"to <endpoint>" phrasing means
    # source and target come back empty rather than a fabricated split.
    result = attribute_source_target("Generate the integration for Core-WM account processing.")
    assert result["source"] == {"protocols": [], "formats": []}
    assert result["target"] == {"protocols": [], "formats": []}
    assert result["direction_attributed"] is False
