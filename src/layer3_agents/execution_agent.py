from __future__ import annotations

from typing import Any, Dict, List


def build_execution_tasks(
    execution_plan: List[str],
    reasoning: Dict[str, Any],
) -> List[Dict[str, Any]]:
    task_map = {
        "fetch_context_qdrant": {
            "task": "fetch_context_qdrant",
            "artifact": "retrieved_patterns",
            "priority": 1,
        },
        "expand_pattern_search": {
            "task": "expand_pattern_search",
            "artifact": "retrieved_patterns",
            "priority": 1,
        },
        "generate_esql": {
            "task": "generate_esql",
            "artifact": "esql",
            "priority": 2,
        },
        "generate_xsd": {
            "task": "generate_xsd",
            "artifact": "xsd",
            "priority": 2,
        },
        "generate_protocol_config": {
            "task": "generate_protocol_config",
            "artifact": "protocol_config",
            "priority": 3,
            "config": reasoning.get("protocol_config"),
        },
        "run_fail_fast_qa": {
            "task": "run_fail_fast_qa",
            "artifact": "validation_report",
            "priority": 4,
        },
    }

    tasks: List[Dict[str, Any]] = []
    for step in execution_plan:
        if step in task_map:
            tasks.append(task_map[step])

    return tasks
