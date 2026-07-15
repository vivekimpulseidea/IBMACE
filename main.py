from typing import Dict, Any

from langgraph.graph import StateGraph, START, END

from src.layer1_input import InputValidationError, process_raw_input
from src.layer2_nlp.embedding import embed_text
from src.layer5_generators.schema_gen import generate_schema_artifact
from src.layer5_generators.esql_gen import generate_esql_artifact
from src.layer4_workflow.state import PipelineState
from src.layer5_generators.qa_validators import run_fail_fast_validation, ValidationError
from src.layer5_generators.vector_db import ensure_collection, seed_demo_patterns, search_examples

def layer1_input_processing(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 1] Redacting PII & extracting basic intent...")
    try:
        return process_raw_input(state["raw_input"])
    except InputValidationError as exc:
        return {
            "cleaned_input": "",
            "intents_and_entities": {},
            "errors": state.get("errors", []) + [str(exc)],
        }

def layer2_nlp_processing(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 2] Analyzing domain complexity & embedding text...")
    text = state["cleaned_input"]
    complexity = "HIGH" if len(text) > 50 else "LOW"

    return {
        "domain_metadata": {
            "banking_system": "Core-WM",
            "complexity_assessment": complexity
        },
        "embeddings": embed_text(text),
    }

def layer3_agentic_intelligence(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 3] Orchestrating agents (Planning & Reasoning)...")
    plan = ["fetch_context_qdrant", "generate_esql", "generate_xsd"]

    return {
        "execution_plan": plan,
        "agent_logs": ["Planning Agent: Created a 4-step generation route."]
    }

def layer5_specialized_generators(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 5] Interfacing with Qdrant & compiling Code Artifacts...")

    query_text = state["cleaned_input"]
    esql_examples = search_examples(query_text=query_text, kind="esql_pattern", limit=3)
    schema_examples = search_examples(query_text=query_text, kind="schema_pattern", limit=2)

    esql_code = generate_esql_artifact(
        cleaned_input=state["cleaned_input"],
        domain_metadata=state["domain_metadata"],
        retrieved_examples=esql_examples,
    )

    xsd_schema = generate_schema_artifact(
        cleaned_input=state["cleaned_input"],
        domain_metadata=state["domain_metadata"],
        retrieved_examples=schema_examples,
    )

    return {
        "generated_artifacts": {
            "esql": esql_code,
            "xsd": xsd_schema,
            "protocol_config": "MQ_TO_HTTP_CONFIG"
        }
    }

def layer6_fail_fast_qa(state: PipelineState) -> Dict[str, Any]:
    print("[Layer 6] Running fail-fast QA validators...")

    esql = state["generated_artifacts"].get("esql", "")
    xsd = state["generated_artifacts"].get("xsd", "")

    try:
        run_fail_fast_validation(
            cleaned_input=state["cleaned_input"],
            domain_metadata=state["domain_metadata"],
            esql=esql,
            xsd=xsd,
        )
        logs = state.get("agent_logs", []) + ["QA: All fail-fast validators passed."]
        return {"agent_logs": logs}
    except ValidationError as exc:
        errors = state.get("errors", []) + [str(exc)]
        logs = state.get("agent_logs", []) + [f"QA failed: {exc}"]
        return {"errors": errors, "agent_logs": logs}

def build_orchestration_graph():
    workflow = StateGraph(PipelineState)

    workflow.add_node("Layer1_Input", layer1_input_processing)
    workflow.add_node("Layer2_NLP", layer2_nlp_processing)
    workflow.add_node("Layer3_Agents", layer3_agentic_intelligence)
    workflow.add_node("Layer5_Generators", layer5_specialized_generators)
    workflow.add_node("Layer6_QA", layer6_fail_fast_qa)

    workflow.set_entry_point("Layer1_Input")
    workflow.add_edge("Layer1_Input", "Layer2_NLP")
    workflow.add_edge("Layer2_NLP", "Layer3_Agents")
    workflow.add_edge("Layer3_Agents", "Layer5_Generators")
    workflow.add_edge("Layer5_Generators", "Layer6_QA")
    workflow.add_edge("Layer6_QA", END)

    return workflow.compile()

def build_initial_state(raw_input: str) -> PipelineState:
    return {
        "raw_input": raw_input,
        "cleaned_input": "",
        "intents_and_entities": {},
        "domain_metadata": {},
        "embeddings": [],
        "execution_plan": [],
        "agent_logs": [],
        "errors": [],
        "generated_artifacts": {}
    }

def run_pipeline(raw_input: str, app=None) -> PipelineState:
    app = app or build_orchestration_graph()
    return app.invoke(build_initial_state(raw_input))

if __name__ == "__main__":
    ensure_collection()
    seed_demo_patterns()

    app = build_orchestration_graph()

    print("--- Starting Generation Pipeline ---")
    final_output = run_pipeline(
        "Transform customer inbound XML message from MQ channel for account ACC-12345 into a JSON REST payload.",
        app=app,
    )
    print("\n--- Pipeline Completed ---")

    if final_output.get("errors"):
        print("\nValidation errors:")
        for err in final_output["errors"]:
            print(f"- {err}")
    else:
        print("\nGenerated ESQL:\n")
        print(final_output["generated_artifacts"]["esql"])
        print("\nGenerated XSD:\n")
        print(final_output["generated_artifacts"]["xsd"])