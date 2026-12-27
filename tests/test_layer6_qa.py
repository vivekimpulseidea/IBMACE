from src.layer6_qa.runner import run_fail_fast_validation


def test_xsd_only_skips_esql_syntax():
    report = run_fail_fast_validation(
        cleaned_input="Define XSD for customer payload",
        domain_metadata={"domain": "general_integration"},
        esql="",
        xsd="<xsd:schema xmlns:xsd='http://www.w3.org/2001/XMLSchema'></xsd:schema>",
        artifacts_required=["xsd"],
    )
    assert report["passed"] is True
    assert report["artifacts_validated"] == ["xsd"]
    names = [check["name"] for check in report["checks"]]
    assert "validate_esql_syntax" not in names
    assert "validate_schema" in names


def test_esql_only_skips_empty_xsd_requirement():
    esql = (
        "CREATE COMPUTE MODULE Demo CREATE FUNCTION Main() RETURNS BOOLEAN "
        "BEGIN RETURN TRUE; END; END MODULE;"
    )
    report = run_fail_fast_validation(
        cleaned_input="Transform payload",
        domain_metadata={"domain": "general_integration"},
        esql=esql,
        xsd="",
        artifacts_required=["esql"],
    )
    assert report["passed"] is True
    assert "validate_schema" not in [c["name"] for c in report["checks"]]