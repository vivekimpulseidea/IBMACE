from __future__ import annotations

from typing import Any, Dict

from src.layer1_input import InputValidationError, process_raw_input
from src.layer2_nlp import process_nlp
from src.layer3_agents import process_agents
from src.layer4_workflow.error_handler import handle_node_error
from src.layer4_workflow.result_aggregator import aggregate_results
from src.layer4_workflow.state import PipelineState
from src.layer4_workflow.task_scheduler import schedule_workflow
from src.layer5_generators.esql_gen import generate_esql_artifact
from src.layer5_generators.schema_gen import generate_schema_artifact
from src.layer6_qa import process_qa
from src.layer7_approval import process_approval
from src.layer7_packaging import process_packaging
from src.layer5_generators.vector_db import search_examples


def _should_run_task(state: PipelineState, task_name: str) -> bool:
    return task_name in state.get("workflow_metadata", {}).get("task_names", [])


def layer1_input_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 1] Redacting PII & extracting basic intent...")
    try:
        return process_raw_input(state["raw_input"])
    except InputValidationError as exc:
        return handle_node_error(state, "Layer1_Input", str(exc)) | {
            "cleaned_input": "",
            "intents_and_entities": {},
        }


def layer2_nlp_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 2] Analyzing domain complexity & embedding text...")
    return process_nlp(
        cleaned_input=state["cleaned_input"],
        intents_and_entities=state.get("intents_and_entities", {}),
    )


def layer3_agents_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 3] Orchestrating agents (Planning & Reasoning)...")
    return process_agents(
        cleaned_input=state["cleaned_input"],
        intents_and_entities=state.get("intents_and_entities", {}),
        domain_metadata=state.get("domain_metadata", {}),
        errors=state.get("errors", []),
    )


def layer4_orchestration_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 4] Scheduling workflow & validating dependencies...")
    workflow_metadata = schedule_workflow(state.get("agent_context", {}))
    parallel_count = sum(len(group) for group in workflow_metadata.get("parallel_groups", []))

    logs = [
        (
            f"Task Scheduler: {len(workflow_metadata['task_names'])} task(s) scheduled."
        ),
        (
            "Dependency Manager: "
            + (
                "all dependencies satisfied."
                if workflow_metadata["dependencies_valid"]
                else "dependency violations detected."
            )
        ),
        f"Parallel Executor: {parallel_count} task(s) eligible for parallel execution.",
        "State Manager: workflow metadata attached to pipeline state.",
    ]

    return {
        "workflow_metadata": workflow_metadata,
        "agent_logs": logs,
    }


def retrieve_context_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 4] Retrieving reference patterns from Qdrant...")
    if not _should_run_task(state, "fetch_context_qdrant"):
        return {}

    query_text = state["cleaned_input"]
    esql_limit = 5 if _should_run_task(state, "expand_pattern_search") else 3

    try:
        esql_examples = search_examples(
            query_text=query_text, kind="esql_pattern", limit=esql_limit
        )
        schema_examples = search_examples(
            query_text=query_text, kind="schema_pattern", limit=2
        )
    except Exception as exc:
        return handle_node_error(state, "Retrieve_Context", str(exc))

    task_status = dict(state.get("workflow_metadata", {}).get("task_status", {}))
    task_status["fetch_context_qdrant"] = "completed"
    if _should_run_task(state, "expand_pattern_search"):
        task_status["expand_pattern_search"] = "completed"

    return {
        "retrieved_context": {
            "esql_examples": esql_examples,
            "schema_examples": schema_examples,
        },
        "workflow_metadata": {
            **state.get("workflow_metadata", {}),
            "task_status": task_status,
        },
        "agent_logs": [
            f"Retrieve Context: fetched {len(esql_examples)} ESQL and "
            f"{len(schema_examples)} schema pattern(s).",
        ],
    }


def generate_esql_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 5] Generating ESQL artifact...")
    if not _should_run_task(state, "generate_esql"):
        return {}

    try:
        esql_code = generate_esql_artifact(
            cleaned_input=state["cleaned_input"],
            domain_metadata=state["domain_metadata"],
            retrieved_examples=state.get("retrieved_context", {}).get("esql_examples", []),
        )
    except Exception as exc:
        return handle_node_error(state, "Generate_ESQL", str(exc))

    return {
        "generated_artifacts": {"esql": esql_code},
        "agent_logs": ["Generate ESQL: artifact produced."],
    }


def generate_xsd_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 5] Generating XSD artifact...")
    if not _should_run_task(state, "generate_xsd"):
        return {}

    try:
        xsd_schema = generate_schema_artifact(
            cleaned_input=state["cleaned_input"],
            domain_metadata=state["domain_metadata"],
            retrieved_examples=state.get("retrieved_context", {}).get("schema_examples", []),
        )
    except Exception as exc:
        return handle_node_error(state, "Generate_XSD", str(exc))

    return {
        "generated_artifacts": {"xsd": xsd_schema},
        "agent_logs": ["Generate XSD: artifact produced."],
    }


def aggregate_results_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 4] Aggregating generator results...")
    return aggregate_results(state)


def layer6_qa_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 6] Running fail-fast QA validators...")
    if not _should_run_task(state, "run_fail_fast_qa"):
        return {
            "qa_report": {
                "passed": False,
                "stage": "skipped",
                "artifacts_validated": [],
                "checks": [],
                "error": "QA task not scheduled",
            },
            "agent_logs": ["Layer 6 QA: skipped (not scheduled)."],
        }

    return process_qa(state)


def human_gate_node(state: PipelineState) -> Dict[str, Any]:
    print("[Human Gate] Evaluating approval...")
    existing = state.get("approval_bundle", {})
    if existing.get("approval_status") == "approved" and existing.get("reviewer"):
        return {
            "agent_logs": [
                f"Human Gate: pre-approved by {existing.get('reviewer')}.",
            ],
        }
    return process_approval(state)


def layer7_package_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 7] Assembling service package...")
    return process_packaging(state)


def abort_node(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 4] Aborting pipeline due to input errors.")
    return {
        "agent_logs": ["Error Handler: pipeline aborted after Layer 1 validation failure."],
    }
