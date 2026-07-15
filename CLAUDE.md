# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A proof-of-concept "agentic" generator that turns a natural-language integration request into IBM App Connect Enterprise (ACE) / IBM Integration Bus artifacts (ESQL + XSD). It runs entirely local/laptop-friendly: LangGraph for pipeline orchestration, Qdrant (Docker) as the vector store, Ollama as the local LLM endpoint, sentence-transformers for embeddings, and pytest for validation.

The pipeline implements Layers 1–6 of a larger blueprint (input redaction → NLP analysis → agent planning → retrieval-augmented code generation → fail-fast QA); a human approval gate and production telemetry loops are still future extensions.

## Commands

```powershell
# Activate the existing venv (already created at .venv)
.\.venv\Scripts\Activate.ps1

# Install/update deps
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm

# Run the pipeline end-to-end (requires Qdrant + Ollama running, see below)
python main.py

# Run the local portal (Streamlit UI collecting the requirement that kicks off Layer 1)
streamlit run portal_app.py

# Run tests
pytest -q
# Run a single test file / test
pytest -q tests/test_esql_gen.py
pytest -q tests/test_fail_fast_validators.py::test_validate_security_fails_on_raw_account_id
```

External services `main.py` depends on at runtime:
- Qdrant in Docker on `http://localhost:6333` (data persisted to `D:\docker-data\qdrant`): `docker run -d --name qdrant -p 6333:6333 -p 6334:6334 -v D:\docker-data\qdrant:/qdrant/storage qdrant/qdrant`
- Ollama serving a local model on `http://localhost:11434`: `ollama run llama3`

Config is read from `.env` via `config/settings.py` (`QDRANT_URL`, `QDRANT_COLLECTION`, `LOCAL_LLM_BASE_URL`, `LOCAL_LLM_MODEL`, `LOCAL_LLM_TIMEOUT`, `LOCAL_LLM_TEMPERATURE`). Note: the `LOCAL_LLM_*` settings are currently **not wired up** — `LocalLLMClient` (`src/layer5_generators/local_llm.py`) always constructs its own `LocalLLMConfig` with hardcoded defaults (`llama3.2:3b`, etc.) unless a caller explicitly passes a `LocalLLMConfig`, and neither `esql_gen.py` nor `schema_gen.py` do so. Changing `.env` won't currently change which model/host is used.

## Architecture

`main.py` builds a `LangGraph` `StateGraph` over a single shared `PipelineState` (TypedDict, defined in `src/layer4_workflow/state.py`) and runs six nodes in sequence: `Layer1_Input → Layer2_NLP → Layer3_Agents → Layer5_Generators → Layer6_QA → END`. Each node function takes the whole state dict and returns a partial dict of fields that LangGraph merges back in. All node logic lives directly in `main.py`; the `src/layer1_input/`, `src/layer3_agents/`, and `src/layer4_workflow/` packages are otherwise empty (the latter only holds the state schema) — there is no Layer 4 node in the graph despite the package name.

- **Layer 1 (input)** — `layer1_input_processing` does naive PII redaction (hardcoded literal replace of `"ACC-12345"`) and stubs an intent.
- **Layer 2 (NLP)** — `layer2_nlp_processing` does a crude length-based complexity heuristic and calls `embed_text` (`src/layer2_nlp/embedding.py`, backed by `sentence-transformers/all-MiniLM-L6-v2`, 384-dim, cached via `lru_cache`) to produce a real embedding vector for the cleaned input.
- **Layer 3 (agents)** — `layer3_agentic_intelligence` returns a hardcoded plan/log; no real agent/LLM reasoning happens here yet.
- **Layer 5 (generators)** — `layer5_specialized_generators` retrieves reference patterns from Qdrant via `search_examples` (`src/layer5_generators/vector_db.py`), separately for `kind="esql_pattern"` and `kind="schema_pattern"`, then builds ESQL via `generate_esql_artifact` (`esql_gen.py`) and XSD via `generate_schema_artifact` (`schema_gen.py`) — both are thin prompt-builders that call `LocalLLMClient.generate()` (Ollama `/api/generate` wrapper).
- **Layer 6 (QA)** — `layer6_fail_fast_qa` runs `run_fail_fast_validation` (`src/layer5_generators/qa_validators.py`): ESQL syntax check, XSD syntax check, a regex-based security check that rejects raw account numbers / passwords / secrets / API keys leaking into the generated output, and a compliance check that `domain_metadata` includes `banking_system`. On failure it accumulates into `state["errors"]` rather than raising past the graph; `main.py`'s `__main__` block checks `final_output.get("errors")` and prints validation errors instead of the artifacts when QA fails.

`src/layer5_generators/vector_db.py` also owns Qdrant collection setup: `ensure_collection()` creates the collection (384-dim, cosine) if missing, and `seed_demo_patterns()` seeds a handful of demo `esql_pattern`/`schema_pattern` documents — both are called unconditionally at the top of `main.py`'s `__main__` block before each run.

### Entry points

`main.py` exposes `build_orchestration_graph()` (compiles the LangGraph) and `run_pipeline(raw_input: str, app=None) -> PipelineState` (builds the initial state and invokes the graph) as reusable functions — both the CLI (`main.py`'s `__main__` block) and the portal below call through these rather than duplicating pipeline setup.

`portal_app.py` (root-level, run via `streamlit run portal_app.py`) is a local Streamlit UI: a single free-text box for the integration requirement — this is exactly `state["raw_input"]`, so Layer 1 kicks off from it unchanged — a sidebar that pings Qdrant/Ollama and shows reachability, and a results view rendering `cleaned_input`, the generated ESQL/XSD, and any Layer 6 validation errors. It caches the compiled graph and the Qdrant `ensure_collection`/`seed_demo_patterns` setup via `st.cache_resource` so they only run once per Streamlit session, not on every button click.

### Tests

- `tests/test_esql_gen.py` — prompt construction only (`build_esql_prompt`), not the LLM call.
- `tests/test_fail_fast_validators.py` — the individual Layer 6 validators (`validate_esql_syntax`, `validate_schema`, `validate_security`, `validate_compliance`) in isolation.

Neither test file exercises Qdrant, Ollama, or the compiled LangGraph — there's no test coverage for the full `main.py` pipeline or the retrieval path.
