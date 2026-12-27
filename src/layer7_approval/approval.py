from __future__ import annotations

from typing import Any, Dict

from config.settings import AUTO_APPROVE_LOCAL
from src.layer7_approval.compliance import requires_human_approval

APPROVED = "approved"
PENDING = "pending"
REJECTED = "rejected"


def build_risk_summary(state: Dict[str, Any]) -> str:
    reasoning = state.get("agent_context", {}).get("reasoning", {})
    domain = state.get("domain_metadata", {}).get("domain", "unknown")
    protocol = reasoning.get("protocol_config", "GENERIC_INTEGRATION_CONFIG")
    qa = state.get("qa_report", {})
    artifacts = state.get("generated_artifacts", {})

    lines = [
        f"Domain: {domain}",
        f"Protocol config: {protocol}",
        f"QA passed: {qa.get('passed', False)}",
        f"ESQL generated: {'esql' in artifacts}",
        f"XSD generated: {'xsd' in artifacts}",
        reasoning.get("summary", ""),
    ]
    return "\n".join(line for line in lines if line)


def process_approval(
    state: Dict[str, Any],
    reviewer: str | None = None,
    approved: bool | None = None,
) -> Dict[str, Any]:
    summary = build_risk_summary(state)
    needs_gate = requires_human_approval(state)

    if approved is True:
        status = APPROVED
    elif approved is False:
        status = REJECTED
    elif not needs_gate or AUTO_APPROVE_LOCAL:
        status = APPROVED
    else:
        status = PENDING

    bundle = {
        "risk_summary": summary,
        "approval_status": status,
        "reviewer": reviewer or ("auto" if status == APPROVED else None),
        "requires_human_gate": needs_gate,
    }

    logs = [f"Human Gate: approval status is {status}."]
    if status == PENDING:
        logs.append("Human Gate: packaging blocked until a reviewer approves.")

    return {"approval_bundle": bundle, "agent_logs": logs}