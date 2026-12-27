from __future__ import annotations

from typing import Any, Dict, List


def collect_monitoring_signals(
    errors: List[str] | None = None,
    production_signals: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    errors = errors or []
    production_signals = production_signals or []

    signals: List[Dict[str, Any]] = []

    if errors:
        signals.append(
            {
                "source": "pipeline",
                "level": "error",
                "count": len(errors),
                "messages": errors,
            }
        )
    else:
        signals.append({"source": "pipeline", "level": "info", "message": "No pre-QA errors."})

    for signal in production_signals:
        signals.append({"source": "production", **signal})

    return {
        "signals": signals,
        "qa_ready": True,
        "production_feedback_enabled": bool(production_signals),
    }
