from __future__ import annotations

from langgraph.graph import END, StateGraph

from src.layer4_workflow.error_handler import (
    route_after_approval,
    route_after_input,
    route_after_orchestration,
    route_after_qa,
)
from src.layer4_workflow.nodes import (
    abort_node,
    aggregate_results_node,
    generate_esql_node,
    generate_xsd_node,
    human_gate_node,
    layer1_input_node,
    layer2_nlp_node,
    layer3_agents_node,
    layer4_orchestration_node,
    layer6_qa_node,
    layer7_package_node,
    retrieve_context_node,
)
from src.layer4_workflow.state import PipelineState
from src.layer4_workflow.state_manager import build_initial_state


def _route_after_input(state: PipelineState) -> str:
    return route_after_input(state)


def _route_after_orchestration(state: PipelineState) -> str:
    return route_after_orchestration(state)


def build_orchestration_graph():
    workflow = StateGraph(PipelineState)

    workflow.add_node("Layer1_Input", layer1_input_node)
    workflow.add_node("Layer2_NLP", layer2_nlp_node)
    workflow.add_node("Layer3_Agents", layer3_agents_node)
    workflow.add_node("Layer4_Orchestration", layer4_orchestration_node)
    workflow.add_node("Retrieve_Context", retrieve_context_node)
    workflow.add_node("Generate_ESQL", generate_esql_node)
    workflow.add_node("Generate_XSD", generate_xsd_node)
    workflow.add_node("Aggregate_Results", aggregate_results_node)
    workflow.add_node("Layer6_QA", layer6_qa_node)
    workflow.add_node("Human_Gate", human_gate_node)
    workflow.add_node("Layer7_Package", layer7_package_node)
    workflow.add_node("Abort", abort_node)

    workflow.set_entry_point("Layer1_Input")

    workflow.add_conditional_edges(
        "Layer1_Input",
        _route_after_input,
        {
            "continue": "Layer2_NLP",
            "abort": "Abort",
        },
    )
    workflow.add_edge("Abort", END)

    workflow.add_edge("Layer2_NLP", "Layer3_Agents")
    workflow.add_edge("Layer3_Agents", "Layer4_Orchestration")

    workflow.add_conditional_edges(
        "Layer4_Orchestration",
        _route_after_orchestration,
        {
            "continue": "Retrieve_Context",
            "skip_generation": "Layer6_QA",
        },
    )

    workflow.add_edge("Retrieve_Context", "Generate_ESQL")
    workflow.add_edge("Retrieve_Context", "Generate_XSD")
    workflow.add_edge("Generate_ESQL", "Aggregate_Results")
    workflow.add_edge("Generate_XSD", "Aggregate_Results")
    workflow.add_edge("Aggregate_Results", "Layer6_QA")

    workflow.add_conditional_edges(
        "Layer6_QA",
        route_after_qa,
        {
            "approval": "Human_Gate",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "Human_Gate",
        route_after_approval,
        {
            "package": "Layer7_Package",
            "end": END,
        },
    )
    workflow.add_edge("Layer7_Package", END)

    return workflow.compile()


def run_pipeline(raw_input: str, app=None, **state_overrides: object) -> PipelineState:
    app = app or build_orchestration_graph()
    initial = build_initial_state(raw_input)
    for key, value in state_overrides.items():
        if value is not None:
            initial[key] = value  # type: ignore[literal-required]
    return app.invoke(initial)
