from __future__ import annotations

from typing import Dict, List, Set

from src.layer4_workflow.dependency_manager import get_ready_tasks


def identify_parallel_batch(
    task_names: List[str],
    completed: Set[str],
    parallel_groups: List[List[str]],
) -> List[str]:
    ready = get_ready_tasks(task_names, completed)
    if not ready:
        return []

    for group in parallel_groups:
        batch = [task for task in group if task in ready]
        if len(batch) > 1:
            return batch

    return [ready[0]]


def mark_completed(task_status: Dict[str, str], tasks: List[str]) -> Dict[str, str]:
    updated = dict(task_status)
    for task in tasks:
        updated[task] = "completed"
    return updated
