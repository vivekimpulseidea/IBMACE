from __future__ import annotations

from typing import Dict, List, Set

TASK_DEPENDENCIES: Dict[str, List[str]] = {
    "fetch_context_qdrant": [],
    "expand_pattern_search": ["fetch_context_qdrant"],
    "generate_esql": ["fetch_context_qdrant"],
    "generate_xsd": ["fetch_context_qdrant"],
    # result_aggregator.aggregate_results() derives protocol_config from Layer 3's
    # reasoning output alone, never from generated ESQL/XSD text -- declaring a
    # dependency on both generator tasks here made any plan that only scheduled
    # one of them (e.g. an XSD-only intent) get marked dependencies_valid=False
    # and skip generation entirely, even though nothing it actually needs was missing.
    "generate_protocol_config": [],
    "run_fail_fast_qa": ["generate_protocol_config"],
}

PARALLEL_GROUPS: List[List[str]] = [
    ["generate_esql", "generate_xsd"],
]


def validate_dependencies(tasks: List[str]) -> Dict[str, bool]:
    task_set = set(tasks)
    results: Dict[str, bool] = {}

    for task in tasks:
        deps = TASK_DEPENDENCIES.get(task, [])
        results[task] = all(dep in task_set for dep in deps)

    return results


def get_ready_tasks(tasks: List[str], completed: Set[str]) -> List[str]:
    ready: List[str] = []
    for task in tasks:
        if task in completed:
            continue
        deps = TASK_DEPENDENCIES.get(task, [])
        if all(dep in completed for dep in deps):
            ready.append(task)
    return ready


def get_parallel_groups(tasks: List[str]) -> List[List[str]]:
    task_set = set(tasks)
    groups: List[List[str]] = []

    for group in PARALLEL_GROUPS:
        active = [task for task in group if task in task_set]
        if len(active) > 1:
            groups.append(active)

    return groups
