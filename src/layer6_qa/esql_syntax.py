from __future__ import annotations

from src.layer6_qa.exceptions import ValidationError


def validate_esql_present(esql: str) -> None:
    if not esql or not esql.strip():
        raise ValidationError("ESQL artifact is empty but was required")


def validate_esql_syntax(esql: str) -> None:
    validate_esql_present(esql)
    if "CREATE COMPUTE MODULE" not in esql:
        raise ValidationError("ESQL missing CREATE COMPUTE MODULE")
    if "Main" not in esql:
        raise ValidationError("ESQL missing Main() function")