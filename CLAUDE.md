# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

> **Status:** Layers 1–7 are implemented as one LangGraph pipeline. Layer 8 (production telemetry) is not built; `architecture-revised.html` has the full blueprint. This file is more current than `README.md`, which still describes Layer 4 as state-only, Layer 7 as future work, and `LOCAL_LLM_*` as unwired.

## Commands

Run everything from the repo root with the venv active (`.\.venv\Scripts\Activate.ps1`).

```powershell
# All tests (pytest.ini puts the repo root on sys.path so `src` imports resolve)
pytest -q

# One file / one test
pytest -q tests/test_layer4_workflow.py
pytest -q tests/test_layer4_workflow.py::test_schedule_workflow_xsd_only_plan_is_not_blocked

# Run the pipeline (needs Qdrant and Ollama running, see Local Stack)
python main.py
python main.py --input path\to\requirements.txt
streamlit run portal_app.py
```

No linter, formatter, or build step is configured. Tests need neither Qdrant nor Ollama, but the Layer 2 tests load real Hugging Face models (MiniLM, optionally DistilBERT-MNLI).

---

## Project Purpose

Turns a natural-language integration requirement into IBM App Connect Enterprise
(ACE) / IBM Integration Bus (IIB) artifacts (ESQL + XSD), running locally end to
end: **LangGraph** for orchestration, **Qdrant** for pattern retrieval, **Ollama**
for code generation, **sentence-transformers** for embeddings, **pytest** for
validation.

---

## Architecture Overview

The implemented pipeline is a single LangGraph state machine built by
`src/layer4_workflow/graph.py::build_orchestration_graph()`:

```
Layer1_Input ──(abort)──→ Abort → END
    │ continue
    ▼
Layer2_NLP → Layer3_Agents → Layer4_Orchestration ──(skip_generation)──┐
                                  │ continue                           │
                                  ▼                                    │
                          Retrieve_Context                             │
                          ╱               ╲                            │
                Generate_ESQL        Generate_XSD   (parallel)         │
                          ╲               ╱                            │
                          Aggregate_Results                            │
                                  ▼                                    │
                              Layer6_QA ←──────────────────────────────┘
                                  │ passed (else → END)
                                  ▼
                              Human_Gate
                                  │ approved (else → END)
                                  ▼
                            Layer7_Package → END
```

| Layer | Package | Role |
|---|---|---|
| 1 · Input | `src/layer1_input/` | Normalize → redact PII → extract intent/entities |
| 2 · NLP | `src/layer2_nlp/` | Domain classification, banking-system detection, complexity, embedding |
| 3 · Agents | `src/layer3_agents/` | Functional planning/reasoning/memory/execution/monitoring/learning |
| 4 · Workflow | `src/layer4_workflow/` | LangGraph state machine, task scheduling, dependency validation, routing, error handling, result aggregation |
| 5 · Generators | `src/layer5_generators/` | Qdrant retrieval + Ollama-driven ESQL/XSD generation |
| 6 · QA | `src/layer6_qa/` | Syntax/security/compliance checks producing a `qa_report` |
| 7 · Approval | `src/layer7_approval/` | Human gate for banking domains (auto-approves by default) |
| 7 · Packaging | `src/layer7_packaging/` | Writes the approved artifacts to a folder and zip |

**Note on terminology:** Layer 3 is called "Agentic Intelligence," but nothing in it calls a model — all six components are deterministic, rule-based functions (no observe/reason/act loop, no tool selection, no dynamic replanning). That's a deliberate design choice, not a gap: for enterprise integration generation, deterministic orchestration up through planning is preferable to uncontrolled autonomous agents. The only LLM calls in the whole pipeline happen in Layer 5's `Generate_ESQL`/`Generate_XSD` nodes.

---

## Layer 1 — Input Processing (`src/layer1_input/`)

| File | Purpose |
|---|---|
| `normalization.py` | Unicode NFKC normalization, whitespace cleanup, 10k-char truncation; defines `InputValidationError` |
| `redaction.py` | Regex-based PII/secret redaction (account numbers, SSN, email, phone, card, passwords, API keys) |
| `intent_extraction.py` | spaCy NER + protocol/format/action keyword detection; `artifacts_required` — see below |
| `processor.py` | `process_raw_input()` — chains normalize → redact → extract, returns `cleaned_input` + `intents_and_entities` |

Public API (`__init__.py`): `InputValidationError`, `process_raw_input`.

**`artifacts_required` (Canonical Integration Spec, Phase 1):** `intents_and_entities["artifacts_required"]` is a multi-label list (subset of `["esql", "xsd"]`), replacing the old single mutually-exclusive `intent` string as the signal Layer 3's planning actually branches on. Transform-language (`transform`/`convert`/`map`/`route`) and schema-language (`schema`/`xsd`/`validate`) are checked **independently**, not as an if/elif priority chain — a requirement mentioning both now correctly requires both artifacts instead of one keyword suppressing the other. No specific signal in either direction defaults to both, rather than guessing one. `intent` is still produced (`_summarize_intent()`) as a derived, human-readable label for logging/`memory_agent.py` continuity, but it's no longer read by `planning_agent.py`.

---

## Layer 2 — NLP Processing (`src/layer2_nlp/`)

| File | Purpose |
|---|---|
| `entity_extraction.py` | Merges Layer 1 entities with integration-specific patterns |
| `domain_classification.py` | Keyword scoring (the prior) plus optional BERT zero-shot (`typeform/distilbert-base-uncased-mnli` via a lazily-imported `transformers.pipeline`). BERT only overrides the keyword result if it clears an absolute `BERT_OVERRIDE_THRESHOLD` (0.75) *and* beats the keyword score — the two scores aren't calibrated to the same scale, so a merely-higher BERT number isn't sufficient on its own. Falls back cleanly to keyword scoring if `transformers`/the model isn't available |
| `banking_system.py` | Keyword detection for Core-WM, Temenos-T24, Finacle, Murex, SWIFT, FIS. Returns `None` when no specific system is named in the text or entities — generic banking vocabulary or domain alone no longer resolves to a guessed `Core-WM` default |
| `complexity.py` | `textstat` metrics + protocol/format/action scoring — measures textual complexity (word/sentence count, Flesch reading ease) blended with requirement-shape signals (protocol/format/action counts), not true integration complexity (endpoint count, mapping rules, conditionals, security/error-handling requirements) |
| `direction.py` | Canonical Integration Spec, Phase 2 — see below |
| `embedding.py` | `sentence-transformers/all-MiniLM-L6-v2`, 384-dim mean-pooled, L2-normalized embeddings |
| `processor.py` | `process_nlp()` — orchestrates the above, returns `domain_metadata` + `embeddings` |

Public API (`__init__.py`): `process_nlp`.

**`source`/`target` attribution (Canonical Integration Spec, Phase 2):** `direction.py::attribute_source_target()` attributes already-detected protocols/formats to source vs target roles using directional phrasing (`"from X channel/queue/..."`, `"into/to Y payload/..."`), re-classifying each captured phrase against the *exact same* `PROTOCOL_KEYWORDS`/`FORMAT_KEYWORDS` dicts Layer 1 uses (so "MQ" means the same thing everywhere). `domain_metadata["direction_attributed"]` is only `True` when **both** sides resolved at least one protocol or format — no directional language in the text means `source`/`target` come back empty rather than a guessed split. `reasoning_agent.py` (Layer 3) and the Layer 5 prompt builders both use this when present and fall back to the pre-Phase-2 flat-list behavior when it isn't; see their sections below.

---

## Layer 3 — Agentic Intelligence (`src/layer3_agents/`)

Six functional (not CrewAI-based, not model-driven) components, composed by `processor.py::process_agents()` in call order **Reasoning → Memory → Planning → Execution → Monitoring → Learning** (Reasoning runs first because Memory records its output):

| Component | File | Produces |
|---|---|---|
| Reasoning | `reasoning_agent.py` | `infer_integration_strategy()` → `protocol_config` (e.g. `MQ_TO_HTTP_CONFIG`) consumed by Layer 5. When Layer 2's `direction_attributed` is `True`, uses direction-aware inference first (distinguishes e.g. `MQ_TO_HTTP_CONFIG` from the reverse `HTTP_TO_MQ_CONFIG`, `SOAP_TO_REST_CONFIG`/`REST_TO_SOAP_CONFIG`, `XML_TO_JSON_TRANSFORM`/`JSON_TO_XML_TRANSFORM`), falling back to the original flat-`protocols`/`formats` heuristic otherwise |
| Memory | `memory_agent.py` | `record_context()` / `reset_memory_store()` — in-process run history, no persistence across restarts, and not currently consumed by anything downstream |
| Planning | `planning_agent.py` | `create_execution_plan()` from `artifacts_required` (not `intent` — see Layer 1) + domain metadata |
| Execution | `execution_agent.py` | `build_execution_tasks()` — maps the plan to prioritized generator tasks consumed by Layer 4's scheduler |
| Monitoring | `monitoring_agent.py` | `collect_monitoring_signals()` — pre-QA error signals |
| Learning | `learning_agent.py` | `derive_learning_signals()` — recommendations, pattern-update hints; `pattern_updates` isn't consumed by anything yet (no feedback loop into retrieval) |

`process_agents()` returns `agent_context` (with `execution_tasks`, `reasoning`, `memory`, `monitoring`, `learning`) and `agent_logs`. Public API (`__init__.py`): `process_agents`.

This is a functional reimplementation, not the CrewAI-agent design used in early
prototyping — `crewai`/`crewai-tools` were dropped from `requirements.txt`
because nothing under `src/` imports them anymore.

---

## Layer 4 — Workflow Orchestration (`src/layer4_workflow/`)

A real, working LangGraph orchestration layer.

| File | Purpose |
|---|---|
| `state.py` | `PipelineState` `TypedDict` — the shared graph state (see below) |
| `state_manager.py` | `build_initial_state(raw_input)` |
| `dependency_manager.py` | `TASK_DEPENDENCIES`, `PARALLEL_GROUPS`; `validate_dependencies()`, `get_ready_tasks()`, `get_parallel_groups()` |
| `task_scheduler.py` | `schedule_workflow(agent_context)` → `workflow_metadata` (task names, dependency validity, parallel groups, task status) |
| `parallel_executor.py` | `identify_parallel_batch()` / `mark_completed()` — batches ready tasks respecting `PARALLEL_GROUPS`. Only tests call it; runtime parallelism comes from the graph's edges |
| `error_handler.py` | `route_after_input`, `route_after_orchestration`, `route_after_qa`, `route_after_approval` (conditional-edge routers), `should_abort_pipeline`, `should_skip_generation`, `handle_node_error` |
| `result_aggregator.py` | `aggregate_results(state)` — merges generated artifacts, attaches `protocol_config` from Layer 3 reasoning, task status |
| `nodes.py` | All LangGraph node functions (`layer1_input_node` … `layer7_package_node`, `abort_node`) — each wraps a layer's processor and handles its errors via `handle_node_error` |
| `graph.py` | `build_orchestration_graph()` assembles the `StateGraph`; `run_pipeline(raw_input, app=None, **state_overrides)` builds/invokes it; overrides seed initial state (e.g. a pre-approved `approval_bundle`) |

Public API (`__init__.py`): `PipelineState`, `build_initial_state`, `build_orchestration_graph`, `run_pipeline`. `main.py` and `portal_app.py` both consume this module.

**Two independent dependency representations exist by design, not accident:** Layer 3's Execution agent decides *which* tasks are scheduled (`execution_tasks`, driven by intent/complexity); Layer 4's `TASK_DEPENDENCIES` independently declares what each task *requires* before it can run. This lets the dependency/scheduling logic be unit-tested without spinning up Layer 3 or the compiled graph — but the two representations can drift if Layer 3 ever introduces a task name Layer 4 doesn't know about (currently kept in sync manually, not enforced).

### `PipelineState` fields (`state.py`)

```
raw_input, cleaned_input, intents_and_entities, domain_metadata, embeddings,
execution_plan, agent_logs (append-merged), agent_context, workflow_metadata,
retrieved_context, errors (append-merged), generated_artifacts (dict-merged),
qa_report, approval_bundle, service_package_path
```

Nodes return partial updates. For `errors` and `agent_logs`, return only the new entries: the reducer appends them. A new state field must also be added to `build_initial_state()`.

### Task dependency graph (`dependency_manager.py`)

```
fetch_context_qdrant       → []
expand_pattern_search      → [fetch_context_qdrant]
generate_esql               → [fetch_context_qdrant]
generate_xsd                 → [fetch_context_qdrant]
generate_protocol_config    → []   # derived from Layer 3 reasoning, not generated artifacts
run_fail_fast_qa            → [generate_protocol_config]

PARALLEL_GROUPS = [["generate_esql", "generate_xsd"]]
```

`generate_protocol_config` depends on nothing because `result_aggregator.py` derives `protocol_config` purely from Layer 3's reasoning output, never from generated ESQL/XSD text. It used to (incorrectly) declare `["generate_esql", "generate_xsd"]` as dependencies — since `dependencies_valid = all(...)` in `task_scheduler.py`, any plan that only scheduled one generator task (e.g. an XSD-only intent) got the *entire* plan marked invalid and routed straight to `skip_generation`, even though nothing it actually needed was missing. Fixed; see `tests/test_layer4_workflow.py::test_schedule_workflow_xsd_only_plan_is_not_blocked`.

---

## Layer 5 — Specialized Generators (`src/layer5_generators/`)

| File | Purpose |
|---|---|
| `vector_db.py` | Qdrant client wiring — `ensure_collection()`, `seed_demo_patterns()`, `search_examples(query_text, kind, limit)` over `esql_pattern` / `schema_pattern` |
| `patterns/real_patterns.json` | 60 curated, sanitized real-world ESQL/XSD patterns (30 each) that `seed_demo_patterns()` loads and upserts — see below |
| `local_llm.py` | `LocalLLMClient` — thin wrapper over Ollama's `POST /api/generate`; `LocalLLMConfig`'s field defaults read directly from `config/settings.py`'s `LOCAL_LLM_*` values, so `.env` controls the default client with no explicit config object required |
| `esql_gen.py` | `build_esql_prompt()` + `generate_esql_artifact()` — prepends an explicit `Source: .../Target: ...` line when `domain_metadata["direction_attributed"]` is `True`, instead of relying on the LLM to infer direction from a flattened dict repr |
| `schema_gen.py` | XSD-equivalent of `esql_gen.py`, same direction line |
| `qa_validators.py` | Backward-compatible shim over `src/layer6_qa/`; unlike the real runner, it raises `ValidationError` and always requires both artifacts |

**Known limitation — prompt trust:** the generation prompt embeds `cleaned_input` as free text alongside derived metadata, with no confidence gating (a low-confidence `domain`/`banking_system` guess is injected as if it were ground truth) and no structural boundary against prompt injection (the requirement text isn't parsed into constrained fields before reaching the LLM). "Return only ESQL code" is advisory, not enforced — Layer 6 is the only real backstop.

### Pattern library (`patterns/real_patterns.json`)

`seed_demo_patterns()` loads `patterns/real_patterns.json` (60 docs: 30 `esql_pattern`, 30 `schema_pattern`, spanning 22 distinct source apps) and upserts those into Qdrant — it no longer seeds from hardcoded toy documents. The file is generated offline by [`scripts/extract_patterns.py`](scripts/extract_patterns.py), which:

1. Walks a real ACE/IIB project tree (passed via `--source`, never hardcoded — the script has no dependency on any specific external path once it's been run once) and extracts complete `CREATE ... MODULE ... END MODULE;` blocks from `.esql` files and small standalone `.xsd` files (large shared type libraries meant only as `xsd:include` targets are excluded via a line-count cap).
2. Sanitizes every candidate with the exact same `REDACTION_RULES` as [redaction.py](src/layer1_input/redaction.py), strips XML comments from XSD (editor tools like XMLSpy embed real usernames in these — e.g. `<!-- edited with XMLSpy ... by <user> -->` — so they're stripped structurally rather than pattern-matched), and flags (rather than silently keeps) any literal that looks like a hardcoded credential.
3. Deduplicates near-identical boilerplate (e.g. repeated `BuildFault`/error-handling modules across apps) and curates a balanced set — ESQL and XSD are budgeted independently, since in a typical ACE project XSD concentrates in one or two shared schema-library folders while ESQL spans every app folder; a single per-app cap would starve whichever kind is more centralized.
4. Writes the result to `patterns/real_patterns.json`. The runtime pipeline has no dependency on the original source project after this file exists.

**The file is gitignored and must stay out of the repo:** it contains code from a real organization, and the GitHub repo is public. In a fresh clone, `test_pattern_library.py` and `seed_demo_patterns()` (called by both entry points) fail until it is generated or copied in.

[`tests/test_pattern_library.py`](tests/test_pattern_library.py) enforces the file's structure and re-checks it for residual PII on every test run, independent of the extraction script. Re-run against a different/updated source project with:
```powershell
python scripts/extract_patterns.py --source "path\to\an\ACE\project" --max-total 60
```

**Known limitation:** retrieval quality/relevance hasn't been evaluated (no precision@k, recall, or nDCG against known-good matches) — 60 real patterns is a large improvement over 4 toy documents, but "RAG helps generation here" is still an architectural assumption, not a measured result.

---

## Layer 6 — QA (`src/layer6_qa/`)

`process_qa()` → `runner.py` validates only the artifacts that were both required and scheduled (`artifacts.py::validation_targets`), so an XSD-only run isn't failed for missing ESQL. Every check runs, and the first failure sets `stage`/`error` in the returned `qa_report`:
1. `validate_esql_syntax` — requires `CREATE COMPUTE MODULE` and `Main`
2. `validate_schema` — requires `<xsd:schema` and `xmlns:xsd`
3. `validate_security` — rejects anything matching Layer 1's `REDACTION_RULES` in the input or generated artifacts, so editing those rules changes redaction, QA, and pattern extraction together
4. `validate_compliance` — requires a `banking_system`, but only for the `banking_wealth_management` and `payment_processing` domains

A requirement with banking vocabulary that names no known system therefore fails QA. The portal's own example requirement does ("customer", "account", no system); `main.py`'s sample passes because "ISO 20022" resolves to SWIFT.

Failures go to `state["errors"]` and the graph ends. There is no regenerate/repair loop. Routing after QA looks only at `qa_report["passed"]`, so an earlier non-fatal error (e.g. Qdrant retrieval failing) can sit in `errors` while the run still gets packaged.

**Known limitation:** checks 1–2 are string-presence tests, not real ESQL/XML-Schema parsing, and nothing verifies that the output maps the fields the requirement asked for. Check 3 is a fixed regex list, not general security scanning.

---

## Layer 7 — Approval and Packaging

- **Approval** (`src/layer7_approval/`): `process_approval()` sets `approval_bundle["approval_status"]` to `approved`, `pending`, or `rejected`. Only the two banking domains need a reviewer, and `AUTO_APPROVE_LOCAL` (default `true`) approves those too. Set it to `false` to see the `pending` path, where the graph ends unpackaged and `portal_app.py` offers a reviewer form that calls `assemble_service_package()` directly.
- **Packaging** (`src/layer7_packaging/`): `assemble_service_package()` writes `esql/`, `schemas/`, `config/protocol_config.yaml`, `docs/`, and `manifest.json` under `PACKAGE_OUTPUT_DIR/ace-<timestamp>-<hash>/`, plus a sibling zip. It does not produce a message flow, BAR file, or Helm chart.
- `BANKING_DOMAINS` is defined separately in `layer6_qa/compliance.py` and `layer7_approval/compliance.py`; change both together.

---

## Configuration (`config/settings.py`)

Reads from `.env` via `python-dotenv` (copy `.env.example` → `.env`):

```
QDRANT_URL              default http://localhost:6333
QDRANT_COLLECTION       default ace_patterns
LOCAL_LLM_BASE_URL      default http://localhost:11434
LOCAL_LLM_MODEL         default llama3
LOCAL_LLM_TIMEOUT       default 120
LOCAL_LLM_TEMPERATURE   default 0.1
AUTO_APPROVE_LOCAL      default true
PACKAGE_OUTPUT_DIR      default output/packages   (gitignored)
```

`.env.example` mirrors these and is exempted from the `.env.*` rule in `.gitignore`; keep real values in `.env` only. `LocalLLMConfig` (Layer 5) reads these same values as its dataclass field defaults.

---

## Entry Points

- **`main.py`** — CLI. Seeds Qdrant (`ensure_collection()` / `seed_demo_patterns()`) on every run, then runs the graph and prints the results. Re-exports `build_orchestration_graph` and `run_pipeline`.
- **`portal_app.py`** — Streamlit UI on the same functions, with service health checks, the reviewer approval form, and package download.

---

## Tests (`tests/`)

| File | Covers |
|---|---|
| `test_layer1_input.py` | Normalization, redaction, intent extraction, `artifacts_required` multi-label derivation |
| `test_layer2_nlp.py` | Domain classification, banking system detection (incl. the `None`-when-unknown case), complexity, embedding, source/target direction attribution (forward, reverse, and no-signal cases) |
| `test_layer3_agents.py` | `process_agents()`, individual agent functions, `artifacts_required`-driven planning (incl. the transform+schema regression test), direction-aware `protocol_config` inference (incl. reverse-direction and no-direction-fallback cases) |
| `test_layer4_workflow.py` | Dependency validation (incl. the XSD-only-plan regression test), parallel batching, routing, result aggregation, `build_initial_state` |
| `test_esql_gen.py` | Prompt construction for ESQL generation |
| `test_fail_fast_validators.py` | Layer 6 validators through the `qa_validators.py` shim |
| `test_layer6_qa.py` | QA runner skipping artifacts that weren't required |
| `test_layer7_packaging.py` | Approved state producing a package zip |
| `test_pattern_library.py` | Structure and PII-safety of `patterns/real_patterns.json` |

None of the tests exercise the compiled LangGraph app end to end, or hit real Qdrant/Ollama.

---

## Local Stack

| Service | Purpose | Default |
|---|---|---|
| Python venv | runtime | `.venv/` |
| Qdrant (Docker) | vector retrieval | `http://localhost:6333` |
| Ollama | local LLM codegen | `http://localhost:11434` |

```powershell
# Qdrant
docker run -d --name qdrant -p 6333:6333 -p 6334:6334 -v D:\docker-data\qdrant:/qdrant/storage qdrant/qdrant

# Ollama
ollama run llama3
```

### Setup

```powershell
cd D:\Vivek\IBM-ACE
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
copy .env.example .env
```

---

## Architecture Decisions

### Why LangGraph over CrewAI for orchestration?
Layer 4 needs fine-grained state-machine control — conditional routing after
input validation and after dependency scheduling, plus parallel branches for
ESQL/XSD generation. LangGraph's `StateGraph` + conditional edges map directly
onto that; the earlier CrewAI-based Layer 3 design was replaced with plain
functional agent modules for the same reason (see Layer 3 note above).

### Why does PII redaction happen in Layer 1, not Layer 2?
Layer 2 computes and stores embeddings. If PII were present in the embedded
text, it would end up in the Qdrant vector index — a compliance violation.
Redaction must precede any component that persists or transmits text. (This
protects against *syntactic* PII patterns; semantically sensitive content that
doesn't match a regex — e.g. a named individual's situation described in
prose — can still reach the embedding. Not currently addressed.)

### Why is Layer 4 both a scheduler and a graph, rather than just a graph?
`task_scheduler.py` / `dependency_manager.py` decide *which* generator tasks
run and whether they can run in parallel (`generate_esql` / `generate_xsd`),
independent of the LangGraph wiring in `graph.py`/`nodes.py`. This lets the
dependency logic be unit-tested (`test_layer4_workflow.py`) without spinning
up the compiled graph.

### Why does Layer 6 QA run inside the graph rather than as a separate step?
`Layer6_QA` is just another graph node (`layer6_qa_node`) so validation
failures flow through the same `errors`/`agent_logs` state channels as every
other layer, and the graph still terminates cleanly at `END` on failure
instead of raising out of the pipeline.

---

## Pending Work

Roughly ordered by leverage, based on an external architecture review (2026-08-25).

| Layer | Component | Notes |
|-------|-----------|-------|
| 1–3 | Canonical Integration Spec, Phase 3 — `validation`/`security`/`error_handling` structured extraction | Explicitly deferred when Phase 2 was scoped: protocol/format names come from a small closed vocabulary a regex can classify reliably; security requirements ("OAuth", "retry 3 times", "mask card numbers") are open-ended prose that a deterministic keyword approach would handle far less reliably. Would need its own design pass, not a simple extension of `direction.py` |
| 5 | Add a regenerate/repair loop on Layer 6 QA failure | Currently a QA failure is a dead end (`errors` populated, graph reaches `END`); no bounded retry with a corrected prompt, no human-review escalation on repeated failure or low classification confidence |
| 5 | Evaluate retrieval quality | No precision/recall/nDCG measurement that the 60-pattern Qdrant corpus actually improves generation vs. no retrieval |
| 6 | Broaden fail-fast validators | Currently string-presence checks; no real ESQL/XML-Schema parsing, no ACE compilation, no semantic verification against the requirement, no general security scanning beyond a fixed regex list |
| — | Requirement-to-artifact traceability | No mechanism links a specific requirement statement to the generated code that implements it |
| — | Prompt injection hardening | The requirement text reaches the LLM prompt as free-form natural language; no structural boundary preventing embedded instructions from influencing generation |
| — | Model/version provenance on generated artifacts | No record of which model, prompt version, or pattern-corpus version produced a given output |
| 7 | IBM Integration Toolkit / BAR / Helm packaging | Only a plain folder + zip is produced today |
| 8 | Production telemetry → Learning Agent feedback loop | `learning_agent.py` already produces `pattern_updates`; nothing consumes them yet |
| — | End-to-end integration tests | None currently exercise the compiled LangGraph app or real Qdrant/Ollama |
