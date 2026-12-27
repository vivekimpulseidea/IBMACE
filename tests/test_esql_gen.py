from src.layer5_generators.esql_gen import build_esql_prompt

def test_prompt_contains_requirements():
    prompt = build_esql_prompt(
        cleaned_input="Transform XML to JSON",
        domain_metadata={"banking_system": "Core-WM", "complexity_assessment": "LOW"},
        retrieved_examples=["CREATE COMPUTE MODULE Demo"],
    )

    assert "Transform XML to JSON" in prompt
    assert "CREATE COMPUTE MODULE" in prompt


def test_prompt_omits_direction_line_when_not_attributed():
    prompt = build_esql_prompt(
        cleaned_input="Transform XML to JSON",
        domain_metadata={"banking_system": "Core-WM", "complexity_assessment": "LOW"},
    )
    assert "Source:" not in prompt


def test_prompt_includes_direction_line_when_attributed():
    prompt = build_esql_prompt(
        cleaned_input="Transform XML to JSON",
        domain_metadata={
            "direction_attributed": True,
            "source": {"protocols": ["MQ"], "formats": ["XML"]},
            "target": {"protocols": ["REST"], "formats": ["JSON"]},
        },
    )
    assert "Source: MQ/XML" in prompt
    assert "Target: REST/JSON" in prompt