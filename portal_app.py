from __future__ import annotations

import requests
import streamlit as st

from config.settings import LOCAL_LLM_BASE_URL, QDRANT_URL
from main import build_orchestration_graph, run_pipeline
from src.layer7_approval import PENDING, process_approval
from src.layer7_packaging import assemble_service_package
from src.layer5_generators.vector_db import ensure_collection, seed_demo_patterns

EXAMPLE_REQUIREMENT = (
    "Transform customer inbound XML message from MQ channel for account "
    "ACC-12345 into a JSON REST payload."
)


def check_service(url: str) -> bool:
    try:
        requests.get(url, timeout=2)
        return True
    except requests.RequestException:
        return False


@st.cache_resource
def get_pipeline():
    ensure_collection()
    seed_demo_patterns()
    return build_orchestration_graph()


st.set_page_config(page_title="ACE Integration Generator", page_icon="\U0001F50C")

with st.sidebar:
    st.subheader("Local services")
    st.write(("\U0001F7E2" if check_service(QDRANT_URL) else "\U0001F534") + f" Qdrant ({QDRANT_URL})")
    st.write(
        ("\U0001F7E2" if check_service(f"{LOCAL_LLM_BASE_URL}/api/tags") else "\U0001F534")
        + f" Ollama ({LOCAL_LLM_BASE_URL})"
    )
    st.caption("Both must be running before you generate artifacts.")

st.title("IBM ACE Integration Generator")
st.caption(
    "Describe an integration requirement in plain English. The pipeline runs "
    "Layers 1–6 (QA), Human Gate approval, and Layer 7 packaging when approved."
)

raw_input = st.text_area(
    "Integration requirement",
    height=150,
    placeholder=EXAMPLE_REQUIREMENT,
)

if st.button("Generate Integration Artifacts", type="primary"):
    if not raw_input.strip():
        st.warning("Please describe an integration requirement first.")
    else:
        try:
            pipeline = get_pipeline()
        except Exception as exc:
            st.error(f"Could not reach Qdrant at {QDRANT_URL}. Is it running? Details: {exc}")
        else:
            with st.spinner("Running pipeline..."):
                try:
                    result = run_pipeline(raw_input, app=pipeline)
                except Exception as exc:
                    st.error(f"Pipeline failed: {exc}")
                    result = None

            if result:
                st.session_state["pipeline_result"] = result

if "pipeline_result" in st.session_state:
    result = st.session_state["pipeline_result"]

    st.subheader("Redacted input (Layer 1)")
    st.code(result["cleaned_input"], language="text")

    qa_report = result.get("qa_report", {})
    if qa_report:
        with st.expander("QA report (Layer 6)"):
            st.json(qa_report)

    if result.get("errors"):
        st.error("Validation or pipeline errors:")
        for err in result["errors"]:
            st.write(f"- {err}")
    else:
        st.success("Pipeline completed successfully.")
        artifacts = result.get("generated_artifacts", {})
        if artifacts.get("esql"):
            st.subheader("Generated ESQL")
            st.code(artifacts["esql"], language="sql")
        if artifacts.get("xsd"):
            st.subheader("Generated XSD")
            st.code(artifacts["xsd"], language="xml")
        if artifacts.get("protocol_config"):
            st.caption(f"Protocol config: {artifacts['protocol_config']}")

    approval = result.get("approval_bundle", {})
    if approval:
        with st.expander("Approval (Human Gate)"):
            st.write(approval.get("risk_summary", ""))
            st.write(f"Status: **{approval.get('approval_status', 'unknown')}**")

    package_path = result.get("service_package_path")
    if package_path:
        st.subheader("Service package (Layer 7)")
        st.code(package_path, language="text")
        try:
            with open(package_path, "rb") as package_file:
                st.download_button(
                    "Download package (.zip)",
                    data=package_file,
                    file_name=package_path.split("\\")[-1].split("/")[-1],
                    mime="application/zip",
                )
        except OSError:
            st.warning("Package file is not readable from disk.")

    if (
        not result.get("errors")
        and qa_report.get("passed")
        and approval.get("approval_status") == PENDING
    ):
        st.warning("Banking-domain artifacts require reviewer approval before packaging.")
        reviewer = st.text_input("Reviewer name")
        if st.button("Approve and build package") and reviewer.strip():
            merged = dict(result)
            merged.update(process_approval(result, reviewer=reviewer.strip(), approved=True))
            package_path = assemble_service_package(merged)
            merged["service_package_path"] = package_path
            st.session_state["pipeline_result"] = merged
            st.rerun()

    with st.expander("Agent logs"):
        for log in result.get("agent_logs", []):
            st.write(f"- {log}")