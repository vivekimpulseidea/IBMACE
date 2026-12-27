from src.layer3_agents.memory_agent import reset_memory_store
from src.layer3_agents.planning_agent import create_execution_plan
from src.layer3_agents.processor import process_agents
from src.layer3_agents.reasoning_agent import infer_integration_strategy


def _sample_state_inputs():
    intents = {
        "intent": "generate_esql_mapping",
        "artifacts_required": ["esql", "xsd"],
        "protocols": ["MQ", "REST"],
        "formats": ["XML", "JSON"],
        "actions": ["transform"],
    }
    domain_metadata = {
        "domain": "banking_wealth_management",
        "banking_system": "Core-WM",
        "complexity_assessment": "MEDIUM",
    }
    cleaned = (
        "Transform customer inbound XML message from MQ channel into a JSON REST payload."
    )
    return cleaned, intents, domain_metadata


def setup_function():
    reset_memory_store()


def test_create_execution_plan_includes_generators_for_mapping_intent():
    _, intents, domain_metadata = _sample_state_inputs()

    plan = create_execution_plan(intents, domain_metadata)

    assert "fetch_context_qdrant" in plan
    assert "generate_esql" in plan
    assert "generate_xsd" in plan
    assert "run_fail_fast_qa" in plan


def test_create_execution_plan_respects_esql_only_artifacts():
    intents = {"artifacts_required": ["esql"]}
    domain_metadata = {"complexity_assessment": "LOW"}

    plan = create_execution_plan(intents, domain_metadata)

    assert "generate_esql" in plan
    assert "generate_xsd" not in plan


def test_create_execution_plan_schedules_both_when_transform_and_schema_mentioned():
    # Regression test for the fixed defect: a requirement that mentions both
    # transformation and schema validation must schedule both artifacts, not
    # let "schema" silently suppress ESQL generation.
    from src.layer1_input.intent_extraction import extract_intents_and_entities

    intents = extract_intents_and_entities(
        "Transform the inbound XML message and validate it against the customer schema."
    )
    domain_metadata = {"complexity_assessment": "LOW"}

    assert intents["artifacts_required"] == ["esql", "xsd"]

    plan = create_execution_plan(intents, domain_metadata)

    assert "generate_esql" in plan
    assert "generate_xsd" in plan


def test_infer_integration_strategy_detects_mq_to_http():
    cleaned, intents, domain_metadata = _sample_state_inputs()

    reasoning = infer_integration_strategy(cleaned, intents, domain_metadata)

    assert reasoning["protocol_config"] == "MQ_TO_HTTP_CONFIG"
    assert reasoning["transformation_type"] == "format_transformation"
    assert "xml_mapping" in reasoning["pattern_focus"]


def test_infer_integration_strategy_uses_direction_when_attributed():
    # Canonical Integration Spec, Phase 2: with source/target attributed,
    # reasoning must distinguish REST->MQ from MQ->REST -- the flat
    # protocols/formats lists alone cannot, since both sides have the same
    # membership regardless of direction.
    from src.layer2_nlp.direction import attribute_source_target

    cleaned = (
        "Transform the inbound JSON message from the REST API into an XML "
        "payload and route it to the MQ queue."
    )
    intents = {
        "protocols": ["REST", "MQ"],
        "formats": ["JSON", "XML"],
        "actions": ["transform", "route"],
    }
    domain_metadata = {
        "domain": "banking_wealth_management",
        **attribute_source_target(cleaned),
    }

    reasoning = infer_integration_strategy(cleaned, intents, domain_metadata)

    assert reasoning["protocol_config"] == "HTTP_TO_MQ_CONFIG"


def test_infer_integration_strategy_falls_back_without_direction():
    # No direction_attributed key at all (the shape most existing callers/
    # fixtures still use) must fall back to the original flat-list heuristic
    # unchanged, not raise or silently misbehave.
    cleaned, intents, domain_metadata = _sample_state_inputs()
    assert "direction_attributed" not in domain_metadata

    reasoning = infer_integration_strategy(cleaned, intents, domain_metadata)

    assert reasoning["protocol_config"] == "MQ_TO_HTTP_CONFIG"


def test_process_agents_returns_plan_logs_and_context():
    cleaned, intents, domain_metadata = _sample_state_inputs()

    result = process_agents(cleaned, intents, domain_metadata)

    assert len(result["execution_plan"]) >= 5
    assert len(result["agent_logs"]) == 6
    assert result["agent_context"]["reasoning"]["protocol_config"] == "MQ_TO_HTTP_CONFIG"
    assert len(result["agent_context"]["execution_tasks"]) >= 3
    assert result["agent_context"]["memory"]["session_entries"] == 1


def test_process_agents_records_learning_on_errors():
    cleaned, intents, domain_metadata = _sample_state_inputs()

    result = process_agents(
        cleaned,
        intents,
        domain_metadata,
        errors=["Security validation failed"],
    )

    monitoring = result["agent_context"]["monitoring"]
    learning = result["agent_context"]["learning"]

    assert monitoring["signals"][0]["level"] == "error"
    assert any(
        rec["action"] == "review_security_and_syntax_patterns"
        for rec in learning["recommendations"]
    )
