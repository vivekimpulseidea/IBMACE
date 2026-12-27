from __future__ import annotations

from typing import Literal

from src.layer4_workflow.state import PipelineState

RouteDecision = Literal["continue", "skip_generation", "abort"]
QARoute = Literal["approval", "end"]
ApprovalRoute = Literal["package", "end"]


def should_abort_pipeline(state: PipelineState) -> bool:
    return bool(state.get("errors")) and not state.get("cleaned_input", "").strip()


def should_skip_generation(state: PipelineState) -> bool:
    workflow = state.get("workflow_metadata", {})
    if not workflow.get("dependencies_valid", True):
        return True
    if should_abort_pipeline(state):
        return True
    return not workflow.get("task_names")


def route_after_input(state: PipelineState) -> RouteDecision:
    if should_abort_pipeline(state):
        return "abort"
    return "continue"


def route_after_orchestration(state: PipelineState) -> RouteDecision:
    if should_skip_generation(state):
        return "skip_generation"
    return "continue"


def handle_node_error(state: PipelineState, node: str, error: str) -> dict:
    return {
        "errors": [f"{node}: {error}"],
        "agent_logs": [f"Error Handler: {node} failed — {error}"],
    }


def qa_passed(state: PipelineState) -> bool:
    return bool(state.get("qa_report", {}).get("passed"))


def route_after_qa(state: PipelineState) -> QARoute:
    if qa_passed(state):
        return "approval"
    return "end"


def route_after_approval(state: PipelineState) -> ApprovalRoute:
    status = state.get("approval_bundle", {}).get("approval_status")
    if status == "approved":
        return "package"
    return "end"
