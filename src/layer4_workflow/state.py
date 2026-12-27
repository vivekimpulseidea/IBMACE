from __future__ import annotations

import operator
from typing import Annotated, Any, Dict, List, TypedDict


def merge_dicts(left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(left or {})
    merged.update(right or {})
    return merged


class PipelineState(TypedDict):
    raw_input: str
    cleaned_input: str
    intents_and_entities: Dict[str, Any]
    domain_metadata: Dict[str, Any]
    embeddings: List[float]
    execution_plan: List[str]
    agent_logs: Annotated[List[str], operator.add]
    agent_context: Dict[str, Any]
    workflow_metadata: Dict[str, Any]
    retrieved_context: Dict[str, Any]
    errors: Annotated[List[str], operator.add]
    generated_artifacts: Annotated[Dict[str, str], merge_dicts]
    qa_report: Dict[str, Any]
    approval_bundle: Dict[str, Any]
    service_package_path: str
