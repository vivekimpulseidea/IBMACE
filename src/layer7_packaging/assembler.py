from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from config.settings import PACKAGE_OUTPUT_DIR

PROTOCOL_TEMPLATE = """# Derived from Layer 3 reasoning
protocol_config: {protocol_config}
domain: {domain}
banking_system: {banking_system}
"""


def _run_id(state: Dict[str, Any]) -> str:
    cleaned = state.get("cleaned_input", "")
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:10]
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"ace-{ts}-{digest}"


def assemble_service_package(state: Dict[str, Any], output_dir: str | Path | None = None) -> str:
    base = Path(output_dir or PACKAGE_OUTPUT_DIR)
    base.mkdir(parents=True, exist_ok=True)

    run_id = _run_id(state)
    package_dir = base / run_id
    package_dir.mkdir(parents=True, exist_ok=True)

    artifacts = state.get("generated_artifacts", {})
    domain_metadata = state.get("domain_metadata", {})
    protocol_config = artifacts.get(
        "protocol_config",
        state.get("agent_context", {}).get("reasoning", {}).get(
            "protocol_config", "GENERIC_INTEGRATION_CONFIG"
        ),
    )

    (package_dir / "requirements.txt").write_text(
        state.get("cleaned_input", ""), encoding="utf-8"
    )

    esql_dir = package_dir / "esql"
    schema_dir = package_dir / "schemas"
    config_dir = package_dir / "config"
    docs_dir = package_dir / "docs"
    for folder in (esql_dir, schema_dir, config_dir, docs_dir):
        folder.mkdir(exist_ok=True)

    if artifacts.get("esql"):
        (esql_dir / "integration.esql").write_text(artifacts["esql"], encoding="utf-8")
    if artifacts.get("xsd"):
        (schema_dir / "integration.xsd").write_text(artifacts["xsd"], encoding="utf-8")

    (config_dir / "protocol_config.yaml").write_text(
        PROTOCOL_TEMPLATE.format(
            protocol_config=protocol_config,
            domain=domain_metadata.get("domain", "unknown"),
            banking_system=domain_metadata.get("banking_system", "unknown"),
        ),
        encoding="utf-8",
    )

    manifest = {
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "protocol_config": protocol_config,
        "domain_metadata": {
            "domain": domain_metadata.get("domain"),
            "banking_system": domain_metadata.get("banking_system"),
            "complexity_assessment": domain_metadata.get("complexity_assessment"),
        },
        "qa_report": state.get("qa_report"),
        "approval_bundle": state.get("approval_bundle"),
        "artifacts": list(artifacts.keys()),
    }
    (package_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    readme = [
        "# IBM ACE Integration Package",
        "",
        f"- Run ID: `{run_id}`",
        f"- Protocol: `{protocol_config}`",
        "",
        "## Contents",
        "- `esql/` — generated ESQL module",
        "- `schemas/` — XSD schema",
        "- `config/protocol_config.yaml` — integration routing metadata",
        "- `requirements.txt` — redacted requirement text",
        "",
        "## QA",
        f"- Passed: {state.get('qa_report', {}).get('passed', False)}",
    ]
    (docs_dir / "README.md").write_text("\n".join(readme), encoding="utf-8")

    zip_path = base / f"{run_id}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in package_dir.rglob("*"):
            if file_path.is_file():
                archive.write(file_path, file_path.relative_to(package_dir))

    return str(zip_path.resolve())