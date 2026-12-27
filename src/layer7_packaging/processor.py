from __future__ import annotations

from typing import Any, Dict

from src.layer7_approval import APPROVED
from src.layer7_packaging.assembler import assemble_service_package


def process_packaging(state: Dict[str, Any]) -> Dict[str, Any]:
    approval = state.get("approval_bundle", {})
    if approval.get("approval_status") != APPROVED:
        return {
            "agent_logs": [
                "Layer 7 Package: skipped (approval not granted).",
            ],
        }

    package_path = assemble_service_package(state)
    return {
        "service_package_path": package_path,
        "agent_logs": [f"Layer 7 Package: assembled at {package_path}"],
    }