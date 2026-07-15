from __future__ import annotations

from typing import Dict, Any
import re


class ValidationError(Exception):
    pass


def validate_esql_syntax(esql: str) -> None:
    if "CREATE COMPUTE MODULE" not in esql:
        raise ValidationError("ESQL missing CREATE COMPUTE MODULE")
    if "Main" not in esql:
        raise ValidationError("ESQL missing Main() function")


def validate_schema(xsd: str) -> None:
    if "<xsd:schema" not in xsd:
        raise ValidationError("XSD missing <xsd:schema>")
    if "xmlns:xsd" not in xsd:
        raise ValidationError("XSD missing xsd namespace")


def validate_security(cleaned_input: str, esql: str, xsd: str) -> None:
    forbidden = [r"ACC-\d+", r"password", r"secret", r"api[_-]?key"]
    corpus = "\n".join([cleaned_input, esql, xsd])
    for pattern in forbidden:
        if re.search(pattern, corpus, flags=re.IGNORECASE):
            raise ValidationError(f"Security validation failed for pattern: {pattern}")


def validate_compliance(domain_metadata: Dict[str, Any]) -> None:
    if "banking_system" not in domain_metadata:
        raise ValidationError("Compliance validation failed: banking_system missing")


def run_fail_fast_validation(cleaned_input: str, domain_metadata: Dict[str, Any], esql: str, xsd: str) -> None:
    validate_esql_syntax(esql)
    validate_schema(xsd)
    validate_security(cleaned_input, esql, xsd)
    validate_compliance(domain_metadata)