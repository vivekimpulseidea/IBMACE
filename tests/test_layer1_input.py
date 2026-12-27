import pytest

from src.layer1_input.normalization import InputValidationError, normalize_input
from src.layer1_input.processor import process_raw_input
from src.layer1_input.redaction import redact_pii


def test_normalize_input_strips_and_collapses_whitespace():
    text, warnings = normalize_input("  Transform   XML\r\n\r\n\r\ninto JSON  ")
    assert text == "Transform XML\n\ninto JSON"
    assert warnings == []


def test_normalize_input_rejects_empty():
    with pytest.raises(InputValidationError):
        normalize_input("   ")


def test_normalize_input_truncates_long_input():
    text, warnings = normalize_input("a" * 10_500)
    assert len(text) == 10_000
    assert any("truncated" in warning.lower() for warning in warnings)


def test_redact_pii_masks_account_and_credentials():
    raw = (
        "Transform XML for account ACC-12345. "
        "password=SuperSecret123 api_key=abc-123"
    )
    cleaned, redactions = redact_pii(raw)

    assert "ACC-12345" not in cleaned
    assert "[REDACTED_ACCOUNT]" in cleaned
    assert "SuperSecret123" not in cleaned
    assert "abc-123" not in cleaned
    assert any(item["type"] == "REDACTED_ACCOUNT" for item in redactions)


def test_process_raw_input_extracts_integration_metadata():
    result = process_raw_input(
        "Transform customer inbound XML message from MQ channel for account "
        "ACC-12345 into a JSON REST payload."
    )

    assert "ACC-12345" not in result["cleaned_input"]
    assert "[REDACTED_ACCOUNT]" in result["cleaned_input"]

    intents = result["intents_and_entities"]
    assert intents["intent"] == "generate_esql_mapping"
    assert intents["artifacts_required"] == ["esql"]
    assert "MQ" in intents["protocols"]
    assert "REST" in intents["protocols"]
    assert "XML" in intents["formats"]
    assert "JSON" in intents["formats"]
    assert intents["actions"] == ["transform"]
    assert any(item["type"] == "REDACTED_ACCOUNT" for item in intents["redactions"])


def test_artifacts_required_is_multi_label_not_mutually_exclusive():
    # Regression test: a requirement mentioning both transformation and
    # schema validation must require both artifacts, not have "schema"
    # silently suppress ESQL generation the way the old single-intent
    # priority chain did.
    result = process_raw_input(
        "Transform the inbound XML message and validate it against the customer schema."
    )
    intents = result["intents_and_entities"]

    assert intents["artifacts_required"] == ["esql", "xsd"]
    assert intents["intent"] == "generate_integration_artifacts"


def test_artifacts_required_defaults_to_both_with_no_specific_signal():
    result = process_raw_input("Generate the integration for Core-WM account processing.")
    intents = result["intents_and_entities"]

    assert intents["artifacts_required"] == ["esql", "xsd"]
