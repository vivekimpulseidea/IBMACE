from __future__ import annotations

from typing import Any, Dict, List, Set

DEFAULT_ARTIFACTS = ["esql", "xsd"]


def resolve_artifacts_required(state: Dict[str, Any]) -> Set[str]:
    intents = state.get("intents_and_entities", {})
    required = intents.get("artifacts_required", DEFAULT_ARTIFACTS)
    normalized = {item.lower() for item in required if item in {"esql", "xsd"}}
    return normalized or set(DEFAULT_ARTIFACTS)


def scheduled_generators(state: Dict[str, Any]) -> Set[str]:
    task_names = state.get("workflow_metadata", {}).get("task_names", [])
    scheduled: Set[str] = set()
    if "generate_esql" in task_names:
        scheduled.add("esql")
    if "generate_xsd" in task_names:
        scheduled.add("xsd")
    return scheduled


def validation_targets(state: Dict[str, Any]) -> List[str]:
    required = resolve_artifacts_required(state)
    scheduled = scheduled_generators(state)
    if scheduled:
        return sorted(required & scheduled)
    return sorted(required)