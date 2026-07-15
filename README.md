# IBM ACE Agentic Generator PoC

This proof of concept runs a local, laptop-friendly version of the agentic integration generator using LangGraph for orchestration, Qdrant as the single vector database, Ollama as the local LLM endpoint, and pytest for basic validation scaffolding.[file:1][file:2]

## What this PoC does

The PoC implements the core Layer 1 to Layer 5 flow from the blueprint: input redaction, lightweight NLP analysis, planning, retrieval from Qdrant, and ESQL generation backed by a local LLM.[file:2] The broader architecture also defines Layer 6 quality checks, a human approval gate, and production telemetry loops; those are future extensions rather than full parts of this PoC.[file:1]

## Local stack

- Python virtual environment on `D:\Vivek\IBM-ACE`
- Qdrant in Docker Desktop with persistent storage on `D:\docker-data\qdrant`
- Ollama running a local model on `http://localhost:11434`
- Project-local config via `.env` and `config/settings.py`[file:2]

## Project structure

```text
D:\Vivek\IBM-ACE
├── config/
│   └── settings.py
├── src/
│   ├── layer1_input/
│   ├── layer2_nlp/
│   ├── layer3_agents/
│   ├── layer4_workflow/
│   │   └── state.py
│   └── layer5_generators/
│       ├── local_llm.py
│       ├── vector_db.py
│       └── esql_gen.py
├── tests/
├── .env
├── main.py
├── portal_app.py
└── requirements.txt
```

The `main.py` file sits at the project root and acts as the pipeline entry point, while the `src/` tree follows the layered package structure described in the blueprint.[file:2]

## Setup steps

### 1. Create and activate the virtual environment

```powershell
D:
cd D:\Vivek\IBM-ACE
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### 2. Relocate caches to D:

```powershell
$env:HF_HOME="D:\hf-cache"
$env:TRANSFORMERS_CACHE="D:\hf-cache\transformers"
$env:PIP_CACHE_DIR="D:\hf-cache\pip"
```

### 3. Start Qdrant in Docker Desktop

```powershell
docker rm -f qdrant
docker run -d `
  --name qdrant `
  -p 6333:6333 `
  -p 6334:6334 `
  -v D:\docker-data\qdrant:/qdrant/storage `
  qdrant/qdrant
```

This matches the blueprint's Qdrant-based Layer 5 direction and the architecture's move to a single vector database.[file:1][file:2]

### 4. Start Ollama

```powershell
ollama list
ollama run llama3
```

The PoC uses a local Ollama-served model instead of the OpenAI-style provider path originally assumed in the blueprint.[file:2]

## Run the PoC

```powershell
cd D:\Vivek\IBM-ACE
.\.venv\Scripts\Activate.ps1
python main.py
pytest -q
```

A successful run should redact the example account number, derive simple domain metadata, seed/query Qdrant, and generate an ESQL artifact through the local LLM path.[file:2]

## Run the portal

`portal_app.py` is a local Streamlit UI that collects a free-text integration requirement from the user and kicks off the same pipeline (Layers 1-6) that `main.py` runs. Requires Qdrant and Ollama running, same as above.

```powershell
cd D:\Vivek\IBM-ACE
.\.venv\Scripts\Activate.ps1
streamlit run portal_app.py
```

This opens a browser tab (default `http://localhost:8501`) with a text box for the requirement, a sidebar showing whether Qdrant/Ollama are reachable, and a results view with the redacted input, generated ESQL/XSD, and Layer 6 validation errors if any.

## Sequence diagram

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant M as main.py
    participant L1 as Layer 1 Input
    participant L2 as Layer 2 NLP
    participant L3 as Layer 3 Agents
    participant V as Qdrant
    participant G as ESQL Generator
    participant O as Ollama

    U->>M: Submit natural language integration request
    M->>L1: layer1_input_processing(state)
    L1-->>M: cleaned_input + intent
    M->>L2: layer2_nlp_processing(state)
    L2-->>M: domain_metadata + embeddings
    M->>L3: layer3_agentic_intelligence(state)
    L3-->>M: execution_plan + agent_logs
    M->>V: search_examples(query_vector)
    V-->>M: retrieved ESQL patterns
    M->>G: generate_esql_artifact(...)
    G->>O: POST /api/generate
    O-->>G: generated ESQL text
    G-->>M: generated_artifacts.esql
    M-->>U: Print ESQL output
```

This reflects the PoC implementation flow, while staying consistent with the architecture's Layer 1 to Layer 5 forward path and the blueprint's LangGraph-based pipeline entry design.[file:1][file:2]

## Current limitations

- Embeddings are placeholder vectors in the current PoC, not production-quality semantic embeddings.[file:2]
- Qdrant is seeded with demo patterns only, so retrieval quality is intentionally limited.[file:2]
- The architecture's Layer 6 validators, approval gate, and production feedback loops are not fully implemented in this PoC yet.[file:1]

## Next upgrades

Recommended next steps are to replace placeholder embeddings with a real embedding model, add `schema_gen.py`, and introduce the fail-fast pytest-style validation flow that the architecture defines in Layer 6.[file:1][file:2]
