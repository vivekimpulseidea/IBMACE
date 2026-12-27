from __future__ import annotations

from typing import Dict, Any,List

from src.layer5_generators.local_llm import LocalLLMClient

def _direction_line(domain_metadata: Dict[str, Any]) -> str:
    if not domain_metadata.get("direction_attributed"):
        return ""
    source = domain_metadata.get("source", {})
    target = domain_metadata.get("target", {})
    src = "/".join(source.get("protocols", []) + source.get("formats", []))
    tgt = "/".join(target.get("protocols", []) + target.get("formats", []))
    return f"\nSource: {src}\nTarget: {tgt}\n"


def build_esql_prompt(
    cleaned_input: str,
    domain_metadata: Dict[str, Any],
    retrieved_examples: List[str] | None = None,
) -> str:
    retrieved_examples = retrieved_examples or []

    examples_block = "\n\n".join(
        f"Example {idx + 1}:\n{example}" for idx, example in enumerate(retrieved_examples)
    )

    return f"""
Generate IBM App Connect Enterprise / IBM Integration Bus ESQL for the request below.
{_direction_line(domain_metadata)}
Request:
{cleaned_input}

Domain metadata:
{domain_metadata}

Reference examples:
{examples_block if examples_block else "No retrieved examples available."}

Return only ESQL code.
Constraints:
- Include CREATE COMPUTE MODULE
- Include Main() function
- Use clear mapping statements
- No markdown
- No explanation
""".strip()


def generate_esql_artifact(
    cleaned_input: str,
    domain_metadata: Dict[str, Any],
    retrieved_examples: List[str] | None = None,
    llm: LocalLLMClient | None = None,
) -> str:
    llm = llm or LocalLLMClient()

    system_prompt = (
        "You are an expert IBM App Connect Enterprise and ESQL generator. "
        "Generate concise, syntactically plausible ESQL for enterprise integration."
    )

    prompt = build_esql_prompt(
        cleaned_input=cleaned_input,
        domain_metadata=domain_metadata,
        retrieved_examples=retrieved_examples,
    )

    return llm.generate(prompt=prompt, system=system_prompt)