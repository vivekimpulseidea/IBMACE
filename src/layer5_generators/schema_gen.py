from __future__ import annotations

import re
from typing import Dict, Any, List

from src.layer5_generators.local_llm import LocalLLMClient

def _direction_line(domain_metadata: Dict[str, Any]) -> str:
    if not domain_metadata.get("direction_attributed"):
        return ""
    source = domain_metadata.get("source", {})
    target = domain_metadata.get("target", {})
    src = "/".join(source.get("protocols", []) + source.get("formats", []))
    tgt = "/".join(target.get("protocols", []) + target.get("formats", []))
    return f"\n    Source: {src}\n    Target: {tgt}\n"


def build_schema_prompt(
    cleaned_input: str,
    domain_metadata: Dict[str, Any],
    retrieved_examples: List[str] | None = None,
) -> str:
    retrieved_examples = retrieved_examples or []

    examples_block = "\n".join(
        [f"# Example {i+1}:\n{example}" for i, example in enumerate(retrieved_examples)])

    return f"""
    Generate an XSD schema for the following integration requirement.
    {_direction_line(domain_metadata)}
    Request:
    {cleaned_input}

    Domain metadata:
    {domain_metadata}

    Reference examples:
    {examples_block if examples_block else 'No retrieved examples available.'}

    Return only valid XSD.
    Constraints:
    - Start with <xsd:schema>
    - Use xsd namespace
    - No markdown
    - No explanation
    """.strip()

def generate_schema_artifact(
    cleaned_input: str,
    domain_metadata: Dict[str, Any],
    retrieved_examples: List[str] | None = None,
    llm: LocalLLMClient | None = None,
) -> str:
    llm = llm or LocalLLMClient()

    system_prompt = (
        "You are an expert enterprise integration schema generator. "
        "Generate concise, syntactically plausible XSD schemas."
        "Follow these constraints:"
        "- Start with <xsd:schema>"
        "- Use xsd namespace"
        "- No markdown"
        "- No explanation"
        "- Use the domain metadata to guide the schema generation."
        "- Use the retrieved examples to guide the schema generation."
        "- Return only valid XSD."
    )

    prompt = build_schema_prompt(
        cleaned_input=cleaned_input, 
        domain_metadata=domain_metadata, 
        retrieved_examples=retrieved_examples
    )

    return llm.generate(prompt=prompt, system=system_prompt)