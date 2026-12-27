from __future__ import annotations

from typing import Any, Dict, List


def create_execution_plan(
    intents_and_entities: Dict[str, Any],
    domain_metadata: Dict[str, Any],
) -> List[str]:
    artifacts_required = intents_and_entities.get("artifacts_required", ["esql", "xsd"])
    complexity = domain_metadata.get("complexity_assessment", "LOW")

    plan = [
        "load_memory_context",
        "fetch_context_qdrant",
        "reason_over_patterns",
    ]

    if complexity == "HIGH":
        plan.append("expand_pattern_search")

    if "esql" in artifacts_required:
        plan.append("generate_esql")

    if "xsd" in artifacts_required:
        plan.append("generate_xsd")

    plan.extend(["generate_protocol_config", "run_fail_fast_qa", "emit_monitoring_signals"])

    return plan
