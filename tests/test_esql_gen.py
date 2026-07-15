from src.layer5_generators.esql_gen import build_esql_prompt

def test_prompt_contains_requirements():
    prompt = build_esql_prompt(
        cleaned_input="Transform XML to JSON",
        domain_metadata={"banking_system": "Core-WM", "complexity_assessment": "LOW"},
        retrieved_examples=["CREATE COMPUTE MODULE Demo"],
    )

    assert "Transform XML to JSON" in prompt
    assert "CREATE COMPUTE MODULE" in prompt