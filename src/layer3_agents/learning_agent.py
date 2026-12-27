from __future__ import annotations

from typing import Any, Dict, List


def derive_learning_signals(
    monitoring: Dict[str, Any],
    reasoning: Dict[str, Any],
) -> Dict[str, Any]:
    recommendations: List[Dict[str, str]] = []
    pattern_updates: List[Dict[str, str]] = []

    for signal in monitoring.get("signals", []):
        if signal.get("level") == "error":
            recommendations.append(
                {
                    "action": "review_security_and_syntax_patterns",
                    "reason": "Pipeline errors detected before or during QA.",
                }
            )
            pattern_updates.append(
                {
                    "kind": "esql_pattern",
                    "action": "review",
                    "focus": reasoning.get("pattern_focus", ["generic_esql"])[0],
                }
            )

    if any(signal.get("source") == "production" for signal in monitoring.get("signals", [])):
        recommendations.append(
            {
                "action": "ingest_production_telemetry",
                "reason": "Production feedback available for pattern refinement.",
            }
        )

    if not recommendations:
        recommendations.append(
            {
                "action": "continue_baseline_generation",
                "reason": "No corrective signals yet; use current retrieved patterns.",
            }
        )

    return {
        "recommendations": recommendations,
        "pattern_updates": pattern_updates,
    }
