"""Backward-compatible shim; Layer 6 lives in src.layer6_qa."""

from __future__ import annotations

from typing import Any, Dict

from src.layer6_qa.compliance import validate_compliance
from src.layer6_qa.esql_syntax import validate_esql_syntax
from src.layer6_qa.exceptions import ValidationError
from src.layer6_qa.runner import run_fail_fast_validation as _run_report
from src.layer6_qa.schema_syntax import validate_schema
from src.layer6_qa.security import validate_security

__all__ = [
    "ValidationError",
    "validate_esql_syntax",
    "validate_schema",
    "validate_security",
    "validate_compliance",
    "run_fail_fast_validation",
]


def run_fail_fast_validation(
    cleaned_input: str,
    domain_metadata: Dict[str, Any],
    esql: str,
    xsd: str,
) -> None:
    report = _run_report(
        cleaned_input=cleaned_input,
        domain_metadata=domain_metadata,
        esql=esql,
        xsd=xsd,
        artifacts_required=["esql", "xsd"],
    )
    if not report["passed"]:
        raise ValidationError(report.get("error") or "QA validation failed")