from __future__ import annotations

from typing import Any, Dict, List

from src.layer4_workflow.dependency_manager import (
    get_parallel_groups,
    validate_dependencies,
)


def _task_names(execution_tasks: List[Dict[str, Any]]) -> List[str]:
    return [task["task"] for task in execution_tasks]


def schedule_workflow(agent_context: Dict[str, Any]) -> Dict[str, Any]:
    execution_tasks = agent_context.get("execution_tasks", [])
    task_names = _task_names(execution_tasks)

    dependency_checks = validate_dependencies(task_names)
    parallel_groups = get_parallel_groups(task_names)

    task_status = {name: "pending" for name in task_names}
    for name, valid in dependency_checks.items():
        if not valid:
            task_status[name] = "blocked"

    return {
        "scheduled_tasks": execution_tasks,
        "task_names": task_names,
        "parallel_groups": parallel_groups,
        "dependency_checks": dependency_checks,
        "dependencies_valid": all(dependency_checks.values()),
        "task_status": task_status,
    }
