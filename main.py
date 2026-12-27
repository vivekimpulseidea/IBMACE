"""
main.py
───────
IBM ACE Agentic Code Generator — CLI entry point.

Wires together the Layer 1-6 LangGraph pipeline defined in
src.layer4_workflow (Layer1_Input -> Layer2_NLP -> Layer3_Agents ->
Layer4_Orchestration -> Retrieve_Context -> {Generate_ESQL, Generate_XSD}
-> Aggregate_Results -> Layer6_QA) and exposes build_orchestration_graph /
run_pipeline for other callers such as portal_app.py.

Usage:
  python main.py
  python main.py --input path\\to\\requirements.txt
"""
from __future__ import annotations

import argparse

from dotenv import load_dotenv

load_dotenv()

from src.layer4_workflow import PipelineState, build_orchestration_graph, run_pipeline  # noqa: E402
from src.layer5_generators.vector_db import ensure_collection, seed_demo_patterns  # noqa: E402

__all__ = ["build_orchestration_graph", "run_pipeline"]


SAMPLE_INPUT = """
I need to build an IBM ACE integration that reads ISO 20022 pain.001 payment
messages from IBM MQ, validates them against the schema, applies currency
conversion using a REST lookup service, transforms the validated XML to JSON,
and publishes to a downstream MQ queue for settlement processing.

The flow must handle malformed messages by routing to a dead-letter queue,
log all transactions for audit (SOX requirement), and mask card numbers in
all log output (PCI-DSS). Error handling subflows must be added to every node.

Please generate: the ESQL compute module, the message flow, the XSD validation
schema, and a BAR deployment file with externalised MQ connection properties.
"""


def _print_result(result: PipelineState) -> None:
    sep = "-" * 60
    print(f"\n{sep}")
    print("Cleaned input (Layer 1):")
    print(result.get("cleaned_input", ""))

    domain_metadata = result.get("domain_metadata", {})
    if domain_metadata:
        print(f"\n{sep}")
        print(f"Domain     : {domain_metadata.get('domain')}")
        print(f"Systems    : {domain_metadata.get('banking_system')}")
        print(f"Complexity : {domain_metadata.get('complexity_assessment')}")

    artifacts = result.get("generated_artifacts", {})
    if artifacts.get("esql"):
        print(f"\n{sep}")
        print("Generated ESQL:")
        print(artifacts["esql"])

    if artifacts.get("xsd"):
        print(f"\n{sep}")
        print("Generated XSD:")
        print(artifacts["xsd"])

    if artifacts.get("protocol_config"):
        print(f"\n{sep}")
        print(f"Protocol config: {artifacts['protocol_config']}")

    agent_logs = result.get("agent_logs", [])
    if agent_logs:
        print(f"\n{sep}")
        print("Agent logs:")
        for log in agent_logs:
            print(f"  - {log}")

    qa_report = result.get("qa_report", {})
    if qa_report:
        print(f"\n{sep}")
        print(f"QA passed: {qa_report.get('passed')} (stage: {qa_report.get('stage')})")

    approval = result.get("approval_bundle", {})
    if approval:
        print(f"\n{sep}")
        print(f"Approval status: {approval.get('approval_status')}")

    package_path = result.get("service_package_path")
    if package_path:
        print(f"\n{sep}")
        print(f"Service package: {package_path}")

    errors = result.get("errors", [])
    if errors:
        print(f"\n{sep}")
        print("Errors:")
        for e in errors:
            print(f"  x {e}")

    print(sep + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="IBM ACE Agentic Code Generator")
    parser.add_argument(
        "--input",
        type=str,
        default=None,
        help="Path to a requirements .txt file. Uses built-in sample if omitted.",
    )
    args = parser.parse_args()

    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            user_input = f.read()
    else:
        print("No --input provided; using built-in sample requirements.")
        user_input = SAMPLE_INPUT

    ensure_collection()
    seed_demo_patterns()

    app = build_orchestration_graph()
    result = run_pipeline(user_input, app=app)
    _print_result(result)
