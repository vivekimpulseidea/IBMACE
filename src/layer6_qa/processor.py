from __future__ import annotations

from typing import Any, Dict

from src.layer6_qa.runner import run_qa_from_state


def process_qa(state: Dict[str, Any]) -> Dict[str, Any]:
    qa_report = run_qa_from_state(state)
    result: Dict[str, Any] = {"qa_report": qa_report}

    if qa_report["passed"]:
        result["agent_logs"] = [
            (
                "QA: All fail-fast validators passed "
                f"({', '.join(qa_report['artifacts_validated']) or 'none'})."
            ),
        ]
        return result

    message = qa_report.get("error") or "QA validation failed"
    result["errors"] = [f"Layer6_QA: {message}"]
    result["agent_logs"] = [f"QA failed at {qa_report['stage']}: {message}"]
    return result