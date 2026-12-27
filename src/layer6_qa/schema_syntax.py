from __future__ import annotations

from src.layer6_qa.exceptions import ValidationError


def validate_schema_present(xsd: str) -> None:
    if not xsd or not xsd.strip():
        raise ValidationError("XSD artifact is empty but was required")


def validate_schema(xsd: str) -> None:
    validate_schema_present(xsd)
    if "<xsd:schema" not in xsd:
        raise ValidationError("XSD missing <xsd:schema>")
    if "xmlns:xsd" not in xsd:
        raise ValidationError("XSD missing xsd namespace")