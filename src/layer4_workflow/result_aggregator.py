from __future__ import annotations

from typing import Any, Dict

from src.layer4_workflow.state import PipelineState


def aggregate_results(state: PipelineState) -> Dict[str, Any]:
    artifacts = dict(state.get("generated_artifacts", {}))
    retrieved = state.get("retrieved_context", {})
    workflow = state.get("workflow_metadata", {})

    protocol_config = (
        state.get("agent_context", {})
        .get("reasoning", {})
        .get("protocol_config", "GENERIC_INTEGRATION_CONFIG")
    )
    artifacts.setdefault("protocol_config", protocol_config)

    task_status = dict(workflow.get("task_status", {}))
    for task in ("generate_esql", "generate_xsd", "generate_protocol_config"):
        if task in workflow.get("task_names", []):
            task_status[task] = "completed"

    return {
        "generated_artifacts": artifacts,
        "workflow_metadata": {
            **workflow,
            "task_status": task_status,
            "aggregation_summary": {
                "esql_generated": "esql" in artifacts,
                "xsd_generated": "xsd" in artifacts,
                "esql_patterns_retrieved": len(retrieved.get("esql_examples", [])),
                "schema_patterns_retrieved": len(retrieved.get("schema_examples", [])),
            },
        },
        "agent_logs": [
            "Result Aggregator: merged parallel generator outputs.",
        ],
    }
