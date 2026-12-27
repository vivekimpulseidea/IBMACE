from __future__ import annotations

from typing import Any, Dict, List

from src.layer6_qa.artifacts import validation_targets
from src.layer6_qa.compliance import validate_compliance
from src.layer6_qa.esql_syntax import validate_esql_syntax
from src.layer6_qa.exceptions import ValidationError
from src.layer6_qa.schema_syntax import validate_schema
from src.layer6_qa.security import validate_security


def _check(name: str, fn, *args) -> Dict[str, Any]:
    try:
        fn(*args)
        return {"name": name, "passed": True, "message": "ok"}
    except ValidationError as exc:
        return {"name": name, "passed": False, "message": str(exc)}


def run_fail_fast_validation(
    *,
    cleaned_input: str,
    domain_metadata: Dict[str, Any],
    esql: str,
    xsd: str,
    artifacts_required: List[str] | None = None,
) -> Dict[str, Any]:
    targets = artifacts_required or ["esql", "xsd"]
    checks: List[Dict[str, Any]] = []

    if "esql" in targets:
        checks.append(_check("validate_esql_syntax", validate_esql_syntax, esql))
    if "xsd" in targets:
        checks.append(_check("validate_schema", validate_schema, xsd))

    checks.append(
        _check(
            "validate_security",
            validate_security,
            cleaned_input,
            esql if "esql" in targets else "",
            xsd if "xsd" in targets else "",
        )
    )
    checks.append(_check("validate_compliance", validate_compliance, domain_metadata))

    failed = next((item for item in checks if not item["passed"]), None)
    return {
        "passed": failed is None,
        "stage": failed["name"] if failed else "complete",
        "artifacts_validated": targets,
        "checks": checks,
        "error": failed["message"] if failed else None,
    }


def run_qa_from_state(state: Dict[str, Any]) -> Dict[str, Any]:
    artifacts = validation_targets(state)
    esql = state.get("generated_artifacts", {}).get("esql", "")
    xsd = state.get("generated_artifacts", {}).get("xsd", "")

    return run_fail_fast_validation(
        cleaned_input=state.get("cleaned_input", ""),
        domain_metadata=state.get("domain_metadata", {}),
        esql=esql,
        xsd=xsd,
        artifacts_required=artifacts,
    )