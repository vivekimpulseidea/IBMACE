from __future__ import annotations

import requests
import streamlit as st

from config.settings import LOCAL_LLM_BASE_URL, QDRANT_URL
from main import build_orchestration_graph, run_pipeline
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
    "Describe an integration requirement in plain English. Layer 1 will redact "
    "PII from it, and the pipeline (Layers 1-6) will generate ESQL and XSD artifacts."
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
            with st.spinner("Running Layers 1-6..."):
                try:
                    result = run_pipeline(raw_input, app=pipeline)
                except Exception as exc:
                    st.error(f"Pipeline failed: {exc}")
                    result = None

            if result:
                st.subheader("Redacted input (Layer 1)")
                st.code(result["cleaned_input"], language="text")

                if result.get("errors"):
                    st.error("Validation failed (Layer 6):")
                    for err in result["errors"]:
                        st.write(f"- {err}")
                else:
                    st.success("Pipeline completed successfully.")
                    st.subheader("Generated ESQL")
                    st.code(result["generated_artifacts"]["esql"], language="sql")
                    st.subheader("Generated XSD")
                    st.code(result["generated_artifacts"]["xsd"], language="xml")
                    st.caption(
                        f"Protocol config: {result['generated_artifacts'].get('protocol_config', 'n/a')}"
                    )

                with st.expander("Agent logs"):
                    for log in result.get("agent_logs", []):
                        st.write(f"- {log}")
