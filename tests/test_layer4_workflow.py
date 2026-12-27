from src.layer3_agents.memory_agent import reset_memory_store
from src.layer3_agents.processor import process_agents
from src.layer4_workflow.dependency_manager import get_parallel_groups, validate_dependencies
from src.layer4_workflow.error_handler import route_after_input, should_abort_pipeline
from src.layer4_workflow.parallel_executor import identify_parallel_batch
from src.layer4_workflow.result_aggregator import aggregate_results
from src.layer4_workflow.state_manager import build_initial_state
from src.layer4_workflow.task_scheduler import schedule_workflow


def _sample_agent_context():
    reset_memory_store()
    _, result = _run_agents()
    return result["agent_context"]


def _run_agents():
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
    result = process_agents(cleaned, intents, domain_metadata)
    return cleaned, result


def setup_function():
    reset_memory_store()


def test_build_initial_state_has_workflow_fields():
    state = build_initial_state("sample requirement")

    assert state["workflow_metadata"] == {}
    assert state["retrieved_context"] == {}
    assert state["generated_artifacts"] == {}
    assert state["qa_report"] == {}
    assert state["approval_bundle"] == {}


def test_validate_dependencies_flags_missing_fetch():
    checks = validate_dependencies(["generate_esql", "generate_xsd"])

    assert checks["generate_esql"] is False
    assert checks["generate_xsd"] is False


def test_schedule_workflow_builds_parallel_groups():
    agent_context = _sample_agent_context()

    workflow = schedule_workflow(agent_context)

    assert "generate_esql" in workflow["task_names"]
    assert "generate_xsd" in workflow["task_names"]
    assert workflow["dependencies_valid"] is True
    assert ["generate_esql", "generate_xsd"] in workflow["parallel_groups"]


def test_schedule_workflow_xsd_only_plan_is_not_blocked():
    # Regression test: generate_protocol_config used to declare a dependency
    # on BOTH generate_esql and generate_xsd, so a plan that only scheduled
    # one of them (e.g. a schema-only intent) got dependencies_valid=False
    # and skipped generation entirely -- even though result_aggregator never
    # actually needs the generated artifacts to compute protocol_config.
    agent_context = {
        "reasoning": {"protocol_config": "XML_TO_JSON_TRANSFORM"},
        "execution_tasks": [
            {"task": "fetch_context_qdrant", "artifact": "retrieved_patterns", "priority": 1},
            {"task": "generate_xsd", "artifact": "xsd", "priority": 2},
            {"task": "generate_protocol_config", "artifact": "protocol_config", "priority": 3},
            {"task": "run_fail_fast_qa", "artifact": "validation_report", "priority": 4},
        ],
    }

    workflow = schedule_workflow(agent_context)

    assert "generate_esql" not in workflow["task_names"]
    assert workflow["dependency_checks"]["generate_protocol_config"] is True
    assert workflow["dependencies_valid"] is True


def test_identify_parallel_batch_returns_esql_and_xsd():
    tasks = [
        "fetch_context_qdrant",
        "generate_esql",
        "generate_xsd",
        "generate_protocol_config",
    ]
    groups = get_parallel_groups(tasks)

    batch = identify_parallel_batch(tasks, {"fetch_context_qdrant"}, groups)

    assert set(batch) == {"generate_esql", "generate_xsd"}


def test_should_abort_pipeline_on_empty_cleaned_input_with_errors():
    state = build_initial_state("")
    state["errors"] = ["Integration requirement is empty."]
    state["cleaned_input"] = ""

    assert should_abort_pipeline(state) is True
    assert route_after_input(state) == "abort"


def test_aggregate_results_merges_protocol_config():
    state = build_initial_state("Transform XML to JSON")
    state["agent_context"] = {
        "reasoning": {"protocol_config": "MQ_TO_HTTP_CONFIG"},
    }
    state["generated_artifacts"] = {
        "esql": "CREATE COMPUTE MODULE Demo Main(); END MODULE;",
        "xsd": "<xsd:schema xmlns:xsd='http://www.w3.org/2001/XMLSchema'></xsd:schema>",
    }
    state["retrieved_context"] = {
        "esql_examples": ["example"],
        "schema_examples": ["schema"],
    }
    state["workflow_metadata"] = {
        "task_names": ["generate_esql", "generate_xsd", "generate_protocol_config"],
        "task_status": {},
    }

    result = aggregate_results(state)

    assert result["generated_artifacts"]["protocol_config"] == "MQ_TO_HTTP_CONFIG"
    assert result["workflow_metadata"]["aggregation_summary"]["esql_generated"] is True
