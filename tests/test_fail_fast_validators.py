import pytest

from src.layer5_generators.qa_validators import (
    ValidationError,
    validate_esql_syntax,
    validate_schema,
    validate_security,
    validate_compliance,
)


def test_validate_esql_syntax_passes():
    esql = "CREATE COMPUTE MODULE Demo CREATE FUNCTION Main() RETURNS BOOLEAN BEGIN RETURN TRUE; END; END MODULE;"
    validate_esql_syntax(esql)



def test_validate_esql_syntax_fails_without_module():
    with pytest.raises(ValidationError):
        validate_esql_syntax("FUNCTION Main() RETURNS BOOLEAN BEGIN RETURN TRUE; END;")



def test_validate_schema_passes():
    xsd = "<xsd:schema xmlns:xsd='http://www.w3.org/2001/XMLSchema'></xsd:schema>"
    validate_schema(xsd)



def test_validate_security_fails_on_raw_account_id():
    with pytest.raises(ValidationError):
        validate_security("ACC-12345", "CREATE COMPUTE MODULE Demo Main", "<xsd:schema xmlns:xsd='http://www.w3.org/2001/XMLSchema'></xsd:schema>")



def test_validate_compliance_fails_without_banking_system_for_banking_domain():
    with pytest.raises(ValidationError):
        validate_compliance(
            {"domain": "banking_wealth_management", "complexity_assessment": "LOW"}
        )


def test_validate_compliance_allows_general_domain_without_banking_system():
    validate_compliance({"domain": "general_integration", "complexity_assessment": "LOW"})



def test_validate_compliance_fails_on_unknown_banking_system():
    with pytest.raises(ValidationError):
        validate_compliance(
            {
                "domain": "payment_processing",
                "banking_system": None,
                "complexity_assessment": "LOW",
            }
        )