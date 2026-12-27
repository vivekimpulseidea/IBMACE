from __future__ import annotations

from typing import Any, Dict, List

from src.layer4_workflow.state import PipelineState


def build_initial_state(raw_input: str) -> PipelineState:
    return {
        "raw_input": raw_input,
        "cleaned_input": "",
        "intents_and_entities": {},
        "domain_metadata": {},
        "embeddings": [],
        "execution_plan": [],
        "agent_logs": [],
        "agent_context": {},
        "workflow_metadata": {},
        "retrieved_context": {},
        "errors": [],
        "generated_artifacts": {},
        "qa_report": {},
        "approval_bundle": {},
        "service_package_path": "",
    }


def merge_partial_state(state: PipelineState, partial: Dict[str, Any]) -> PipelineState:
    merged = dict(state)
    for key, value in partial.items():
        if key in {"agent_logs", "errors"} and isinstance(value, list):
            merged[key] = list(state.get(key, [])) + value
        elif key == "generated_artifacts" and isinstance(value, dict):
            merged[key] = {**state.get(key, {}), **value}
        else:
            merged[key] = value
    return merged
