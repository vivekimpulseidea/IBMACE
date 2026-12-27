from pathlib import Path

from src.layer7_approval import process_approval
from src.layer7_packaging import assemble_service_package


def test_assemble_service_package_creates_zip(tmp_path):
    base_state = {
        "domain_metadata": {"domain": "banking_wealth_management"},
        "qa_report": {"passed": True},
        "generated_artifacts": {},
        "agent_context": {},
    }
    state = {
        "cleaned_input": "Transform XML to JSON via MQ",
        "domain_metadata": {
            "domain": "banking_wealth_management",
            "banking_system": "Core-WM",
        },
        "generated_artifacts": {
            "esql": "CREATE COMPUTE MODULE Demo Main() END MODULE;",
            "xsd": "<xsd:schema xmlns:xsd='http://www.w3.org/2001/XMLSchema'></xsd:schema>",
            "protocol_config": "MQ_TO_HTTP_CONFIG",
        },
        "qa_report": {"passed": True},
        "agent_context": {"reasoning": {"protocol_config": "MQ_TO_HTTP_CONFIG"}},
        **process_approval(base_state, reviewer="tester", approved=True),
    }

    zip_path = assemble_service_package(state, output_dir=tmp_path)

    assert zip_path.endswith(".zip")
    assert Path(zip_path).is_file()