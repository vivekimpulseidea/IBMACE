# IBM ACE Agentic Generator PoC

A laptop-friendly proof of concept that turns a natural-language integration requirement into IBM App Connect Enterprise (ACE) / IBM Integration Bus artifacts (ESQL + XSD).

The pipeline runs locally with **LangGraph** orchestration, **Qdrant** for retrieval, **Ollama** for code generation, **sentence-transformers** for embeddings, and **pytest** for validation.

## What it does

Given a plain-English requirement such as:

> Transform customer inbound XML message from MQ channel for account ACC-12345 into a JSON REST payload.

the pipeline:

1. Redacts PII and extracts intent (Layer 1)
2. Classifies domain, detects banking systems, assesses complexity, and embeds the text (Layer 2)
3. Plans generation, reasons over patterns, tracks memory, and schedules tasks (Layer 3)
4. Retrieves reference patterns from Qdrant and generates ESQL + XSD via Ollama (Layer 5)
5. Runs fail-fast QA on syntax, security, and compliance (Layer 6)

The broader blueprint in `architecture-revised.html` also defines a human approval gate, Layer 7 packaging, and production telemetry loops. Those are future extensions.

## Pipeline

```text
Layer 1 Input → Layer 2 NLP → Layer 3 Agents → Layer 5 Generators → Layer 6 QA → END
```

LangGraph wiring lives in `main.py`. `src/layer4_workflow/` holds the shared `PipelineState` schema only — there is no Layer 4 node in the graph yet.

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Portal
    participant M as main.py (LangGraph)
    participant L1 as Layer 1 Input
    participant L2 as Layer 2 NLP
    participant L3 as Layer 3 Agents
    participant L5 as Layer 5 Generators
    participant Q as Qdrant
    participant O as Ollama
    participant L6 as Layer 6 QA

    U->>M: run_pipeline(raw_input)
    M->>L1: process_raw_input
    L1-->>M: cleaned_input, intents_and_entities
    M->>L2: process_nlp
    L2-->>M: domain_metadata, embeddings
    M->>L3: process_agents
    L3-->>M: execution_plan, agent_logs, agent_context
    M->>L5: search_examples + generate artifacts
    L5->>Q: vector search (esql_pattern, schema_pattern)
    Q-->>L5: retrieved patterns
    L5->>O: POST /api/generate
    O-->>L5: ESQL + XSD text
    L5-->>M: generated_artifacts
    M->>L6: run_fail_fast_validation
    L6-->>M: pass or errors
    M-->>U: PipelineState result
```

## Layer summary

| Layer | Package | Status | Key outputs |
|---|---|---|---|
| 1 · Input | `src/layer1_input/` | Implemented | `cleaned_input`, `intents_and_entities` |
| 2 · NLP | `src/layer2_nlp/` | Implemented | `domain_metadata`, `embeddings` |
| 3 · Agents | `src/layer3_agents/` | Implemented | `execution_plan`, `agent_logs`, `agent_context` |
| 4 · Workflow | `src/layer4_workflow/` | State schema only | `PipelineState` TypedDict |
| 5 · Generators | `src/layer5_generators/` | Implemented | `generated_artifacts` (ESQL, XSD, protocol config) |
| 6 · QA | `src/layer5_generators/qa_validators.py` | Implemented | validation pass/fail in `errors` |

### Layer 1 — Input Processing

- **Normalization** — Unicode NFKC, whitespace cleanup, 10k-char truncation
- **PII redaction** — account numbers, SSN, email, phone, card, passwords, API keys
- **Intent extraction** — spaCy NER + protocol/format/action keyword detection

### Layer 2 — NLP Processing

- **Entity extraction** — merges Layer 1 entities with integration-specific patterns
- **Domain classification** — keyword scoring + optional BERT zero-shot (`distilbert-mnli`)
- **Banking system detection** — Core-WM, Temenos-T24, Finacle, Murex, SWIFT, FIS
- **Complexity assessment** — `textstat` metrics + protocol/format/action scoring
- **Semantic embedding** — `sentence-transformers/all-MiniLM-L6-v2` (384-dim)

### Layer 3 — Agentic Intelligence

Six functional agents (CrewAI-compatible design, no CrewAI dependency yet):

- **Planning** — builds `execution_plan` from intent and complexity
- **Reasoning** — infers `protocol_config` (e.g. `MQ_TO_HTTP_CONFIG`) used by Layer 5
- **Memory** — in-process run history with similar-run matching
- **Execution** — maps plan steps to prioritized generator tasks
- **Monitoring** — collects pre-QA error signals
- **Learning** — produces recommendations and pattern-update hints

### Layer 5 — Generators

- Qdrant vector search for `esql_pattern` and `schema_pattern` examples
- ESQL and XSD generation via `LocalLLMClient` (Ollama `/api/generate`)
- `protocol_config` taken from Layer 3 reasoning, not hardcoded

### Layer 6 — Fail-fast QA

Runs in order: ESQL syntax → XSD syntax → security (no leaked PII/credentials) → compliance (`banking_system` required). Failures accumulate in `state["errors"]` without stopping the graph.

## Project structure

```text
IBM-ACE/
├── architecture-revised.html   # full 7-layer blueprint diagram
├── config/
│   └── settings.py               # .env-driven config
├── src/
│   ├── layer1_input/
│   │   ├── normalization.py
│   │   ├── redaction.py
│   │   ├── intent_extraction.py
│   │   └── processor.py
│   ├── layer2_nlp/
│   │   ├── entity_extraction.py
│   │   ├── domain_classification.py
│   │   ├── banking_system.py
│   │   ├── complexity.py
│   │   ├── embedding.py
│   │   └── processor.py
│   ├── layer3_agents/
│   │   ├── planning_agent.py
│   │   ├── reasoning_agent.py
│   │   ├── memory_agent.py
│   │   ├── execution_agent.py
│   │   ├── monitoring_agent.py
│   │   ├── learning_agent.py
│   │   └── processor.py
│   ├── layer4_workflow/
│   │   └── state.py
│   └── layer5_generators/
│       ├── vector_db.py
│       ├── esql_gen.py
│       ├── schema_gen.py
│       ├── local_llm.py
│       └── qa_validators.py
├── tests/
│   ├── test_layer1_input.py
│   ├── test_layer2_nlp.py
│   ├── test_layer3_agents.py
│   ├── test_esql_gen.py
│   └── test_fail_fast_validators.py
├── main.py                       # LangGraph pipeline entry point
├── portal_app.py                 # Streamlit UI
├── requirements.txt
└── .env                          # local config (not committed)
```

## Local stack

| Service | Purpose | Default |
|---|---|---|
| Python venv | runtime | `.venv/` |
| Qdrant (Docker) | vector retrieval | `http://localhost:6333` |
| Ollama | local LLM | `http://localhost:11434` |
| Hugging Face cache | BERT model for domain classification | `D:\hf-cache` (optional) |

Config is read from `.env` via `config/settings.py` (`QDRANT_URL`, `QDRANT_COLLECTION`, `LOCAL_LLM_*`).

**Note:** `LOCAL_LLM_*` settings are not yet wired into `LocalLLMClient` — it uses hardcoded defaults (`llama3.2:3b`) unless a caller passes an explicit config.

## Setup

### 1. Virtual environment and dependencies

```powershell
cd D:\Vivek\IBM-ACE
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### 2. Optional — relocate caches to D:

```powershell
$env:HF_HOME="D:\hf-cache"
$env:TRANSFORMERS_CACHE="D:\hf-cache\transformers"
$env:PIP_CACHE_DIR="D:\hf-cache\pip"
```

### 3. Start Qdrant

```powershell
docker rm -f qdrant
docker run -d `
  --name qdrant `
  -p 6333:6333 `
  -p 6334:6334 `
  -v D:\docker-data\qdrant:/qdrant/storage `
  qdrant/qdrant
```

### 4. Start Ollama

```powershell
ollama list
ollama run llama3
```

## Run

### CLI

```powershell
cd D:\Vivek\IBM-ACE
.\.venv\Scripts\Activate.ps1
python main.py
```

On success, prints generated ESQL and XSD. On QA failure, prints validation errors instead.

### Portal (Streamlit)

```powershell
streamlit run portal_app.py
```

Opens `http://localhost:8501` with:

- A text box for the integration requirement
- Sidebar health checks for Qdrant and Ollama
- Results: redacted input, generated ESQL/XSD, protocol config, agent logs, validation errors

### Tests

```powershell
pytest -q

# Individual suites
pytest -q tests/test_layer1_input.py
pytest -q tests/test_layer2_nlp.py
pytest -q tests/test_layer3_agents.py
pytest -q tests/test_fail_fast_validators.py
```

20 unit tests cover Layers 1–3, prompt construction, and QA validators. None exercise the full LangGraph pipeline, Qdrant, or Ollama end-to-end.

## Current limitations

- Qdrant is seeded with demo patterns only — retrieval quality is limited
- Agent memory is in-process and not persisted across runs
- Layer 3 uses functional agent modules, not CrewAI
- No Layer 4 orchestration node (scheduler, parallel executor, error handler)
- No human approval gate, Layer 7 packaging, or production telemetry loop
- `LOCAL_LLM_*` env vars do not yet control the Ollama client

## Next steps

- Wire `LOCAL_LLM_*` settings into `LocalLLMClient`
- Add Layer 4 workflow node (parallel execution, error handling)
- Expand Qdrant seed data with real ACE/IIB patterns
- Add human approval gate and production feedback loop per `architecture-revised.html`
- Add end-to-end integration tests with mocked Qdrant/Ollama
