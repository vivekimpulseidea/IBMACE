# From Prose to Protocol

**Part 1 of 2 — Layers 1–3 of the IBM ACE agentic code generator**
*How the first three layers of a local, LangGraph-driven pipeline turn a plain-English integration requirement into a structured, machine-actionable plan — before a single line of ESQL gets generated.*

No LLM calls happen in this half of the pipeline.

```
[Layer 1: Input] → [Layer 2: NLP] → [Layer 3: Agents] → [Layer 4: Workflow] → [Layer 5: Generators] → [Layer 6: QA]
└──────────────── covered in this article ────────────────┘   └──────── covered in Part 2 ────────┘

raw requirement text ─────────────────────────────────────────────────────→ ESQL + XSD, validated
```

Layers 1–3 understand the request. Layers 4–6 (a LangGraph state machine covered in Part 2) retrieve reference patterns, generate artifacts via a local LLM, and run fail-fast QA.

---

The goal of this project is unglamorous on purpose: take a paragraph of plain-English integration requirements — the kind an analyst pastes into a ticket — and turn it into IBM App Connect Enterprise artifacts: an ESQL compute module and an XSD schema. Everything runs locally. No cloud LLM, no hosted vector store: **LangGraph** for orchestration, **Qdrant** for pattern retrieval, **Ollama** for generation, **sentence-transformers** for embeddings.

Before any of that generation happens, though, the raw text has to become something a machine can act on: cleaned of anything sensitive, tagged with what protocols and formats are in play, scored for complexity, and turned into an execution plan. That's the job of Layers 1 through 3, and it's entirely rule-based — not one LLM call happens until Layer 5. This piece walks through how, with a real requirement traced through all three layers end to end.

## Layer 1 — Input Processing
### `src/layer1_input/`
**Making the text safe before anything else touches it**

Layer 1 has one job: turn arbitrary pasted text into `cleaned_input` plus a small bundle of `intents_and_entities`, safely. It's a strict three-stage chain — `normalize_input` → `redact_pii` → `extract_intents_and_entities` — and the order matters: nothing downstream ever sees text that hasn't already been redacted.

### Normalization — `normalization.py`

Unicode gets flattened with NFKC, line endings are unified to `\n`, stray control characters are stripped, runs of spaces/tabs collapse to one, and three-or-more blank lines collapse to two. Empty input raises `InputValidationError` — checked twice, once before normalization and once after, since a whitespace-only string can pass the first check and fail the second. Anything past 10,000 characters gets truncated with a warning rather than rejected outright.

### Redaction — `redaction.py`

Seven ordered regex rules run over the normalized text, each independently, case-insensitively:

```
ACC-\d+                                          → [REDACTED_ACCOUNT]
\d{3}-\d{2}-\d{4}                                 → [REDACTED_SSN]
[\w.+-]+@[\w.-]+\.\w{2,}                          → [REDACTED_EMAIL]
(password|passwd|pwd)\s*[:=]\s*\S+                → [REDACTED_PASSWORD]
(secret|api[_-]?key|token)\s*[:=]\s*\S+           → [REDACTED_SECRET]
\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}            → [REDACTED_CARD]
(\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4} → [REDACTED_PHONE]
```

Each rule that fires logs an audit record — `{"type": "REDACTED_ACCOUNT", "count": 1}` — *before* substitution, so the pipeline can report what kind of data it scrubbed without ever holding onto the original value past that one function call.

### Intent & entity extraction — `intent_extraction.py`

This runs on the already-redacted text. A cached spaCy pipeline (`en_core_web_sm`, falling back to a blank tokenizer-only model if it isn't installed — degrade, don't crash) supplies named entities. Three keyword dictionaries — protocols, formats, actions — are matched as lowercase substrings against the whole text, and a small regex catches phrases like "MQ channel" as a distinct `CHANNEL` entity.

Intent detection is a three-tier priority check, and it's worth knowing the order because it has sharp edges: mentions of `schema`/`xsd` win outright and set the intent to `generate_schema`; failing that, `transform`/`convert`/`map`/`route` sets `generate_esql_mapping`; otherwise it falls back to the generic `generate_integration_artifacts`. A requirement that's mostly about transformation but happens to mention validating against "the customer schema" in passing will be classified as a schema-generation request — you'll see this happen in the trace below.

> **Worked example — input**
>
> The following requirement (with a fabricated account number, email, and password) is what gets traced through all three layers in this article:
>
> *"Transform customer inbound XML message from MQ channel for account ACC-98231 into a JSON REST payload. Contact john.doe@bank.com with questions. The downstream service validates against the customer schema before routing to the settlement REST API. Password: hunter2000 should never appear in logs."*

**`process_raw_input(raw)` — real output:**

```json
{
  "cleaned_input": "Transform customer inbound XML message from MQ channel for account [REDACTED_ACCOUNT]\ninto a JSON REST payload. Contact [REDACTED_EMAIL] with questions.\nThe downstream service validates against the customer schema before routing\nto the settlement REST API. [REDACTED_PASSWORD] should never appear in logs.",
  "intents_and_entities": {
    "intent": "generate_schema",
    "entities": [
      { "text": "XML", "label": "ORG" },
      { "text": "MQ", "label": "ORG" },
      { "text": "MQ channel", "label": "CHANNEL" }
    ],
    "protocols": ["MQ", "REST"],
    "formats": ["JSON", "XML"],
    "actions": ["transform", "validate"],
    "redactions": [
      { "type": "REDACTED_ACCOUNT", "count": 1 },
      { "type": "REDACTED_EMAIL", "count": 1 },
      { "type": "REDACTED_PASSWORD", "count": 1 }
    ]
  }
}
```

> "schema" beat "transform" in the priority check — hence `generate_schema`.

Notice the account number, email, and password are gone from `cleaned_input` before it's returned — and everything downstream, including the text that eventually gets embedded and indexed, only ever sees this redacted version.

## Layer 2 — NLP Processing
### `src/layer2_nlp/`
**Classifying what the requirement actually needs**

`process_nlp()` takes Layer 1's `cleaned_input` and runs five independent analyses, folding domain into the shared context as it goes so later steps can use it:

```python
domain_info = classify_domain(cleaned_input)
intents_with_domain = {**intents_and_entities, "domain": domain_info["domain"]}

complexity     = assess_complexity(cleaned_input, intents_with_domain)
entities       = extract_entities(cleaned_input, intents_with_domain)
banking_system = detect_banking_system(cleaned_input, intents_with_domain)
embeddings     = embed_text(cleaned_input)
```

### Domain classification — `domain_classification.py`

This is a small two-horse race. A keyword scorer always runs, counting hits against per-domain keyword lists (`banking_wealth_management`, `payment_processing`, `insurance`, falling back to `general_integration`) and converting the count to a confidence between 0.5 and 0.95. Separately, a lazily-imported, cached HuggingFace zero-shot pipeline (`typeform/distilbert-base-uncased-mnli`) is attempted — wrapped in a bare `try/except` so a missing package or no internet connection just returns `None` rather than failing the request. Whichever method reports higher confidence wins; the loser is kept alongside as a `_bert_candidate` field for visibility.

### Banking-system detection — `banking_system.py`

Keyword matching against six known platforms — Core-WM, Temenos T24, Finacle, Murex, SWIFT, FIS — checked first against the raw text, then against extracted entities, then against domain. Worth knowing: every fallback path in this function, including the very last line, resolves to the same default (`Core-WM`), so this field is never actually absent. That matters later — Layer 6's compliance check requires a `banking_system` value, and this function guarantees it always has one.

### Complexity scoring — `complexity.py`

A six-point rule score built from `textstat` metrics and Layer 1's tags: +1 each for word count ≥25, sentence count ≥3, more than one protocol, more than one format, more than one action, and a Flesch reading-ease score under 45 (harder to read). Four or more points is `HIGH`, two or three is `MEDIUM`, otherwise `LOW`. This one score decides, in Layer 3, whether the plan gets an extra pattern-search step.

### Entity extraction & embeddings — `entity_extraction.py`, `embedding.py`

A second, independent spaCy pass adds five integration-specific regex patterns (message flow, source endpoint, target format, business object, platform), then merges the result with Layer 1's entities, the fresh NER pass, and protocol/format tags — deduplicated by `(text, label)`. Separately, `sentence-transformers/all-MiniLM-L6-v2` encodes the cleaned text into a 384-dimension, L2-normalized vector, cached as a singleton model instance. That vector doesn't do anything yet in Layers 1–3 — it's what Layer 5 uses to query Qdrant for similar ESQL/XSD patterns.

**`process_nlp(...)` — real output, `domain_metadata`:**

```json
{
  "banking_system": "Core-WM",
  "domain": "banking_wealth_management",
  "domain_confidence": 0.75,
  "domain_method": "keywords",
  "domain_bert_candidate": "payment_processing",
  "domain_bert_confidence": 0.349,
  "complexity_assessment": "HIGH",
  "complexity_score": 5,
  "text_metrics": {
    "word_count": 41,
    "sentence_count": 4,
    "flesch_reading_ease": 47.87
  },
  "entities": [ /* merged ORG / CHANNEL / PROTOCOL / FORMAT entities */ ]
}
```
```
embeddings: a 384-dim float vector, L2-normalized
```

The keyword scorer beat the BERT model on this one, 0.75 to 0.349 — the text is dense with `account`, `customer`, and `portfolio`-adjacent vocabulary that the keyword list is tuned for, while the zero-shot model hedged toward `payment_processing` without much conviction. That's the hybrid working as designed: the cheap heuristic is the default, the model only overrides it when it's genuinely more confident.

## Layer 3 — Agentic Intelligence
### `src/layer3_agents/`
**Six functional agents, zero LLM calls**

Despite the name, nothing in Layer 3 calls a model. It's six small, pure functions — a deliberate departure from an earlier CrewAI-based prototype — composed by `process_agents()` in a fixed order: **Reasoning → Memory → Planning → Execution → Monitoring → Learning**. Reasoning runs first because Memory records its output.

| Agent | Function | Produces |
|---|---|---|
| Reasoning | `infer_integration_strategy()` | `protocol_config`, `transformation_type`, confidence |
| Memory | `record_context()` | in-process run history, similar-run count |
| Planning | `create_execution_plan()` | ordered list of plan steps |
| Execution | `build_execution_tasks()` | scheduled generator tasks with priority |
| Monitoring | `collect_monitoring_signals()` | pre-QA error/info signals |
| Learning | `derive_learning_signals()` | recommendations, pattern-update hints |

### Reasoning — `reasoning_agent.py`

A priority chain over the protocols and formats Layer 1 found: `MQ` + `REST`/`HTTP` infers `MQ_TO_HTTP_CONFIG`; `SOAP` + `REST`/`HTTP` infers `SOAP_TO_REST_CONFIG`; `XML` + `JSON` formats infer `XML_TO_JSON_TRANSFORM`; `Kafka` infers `KAFKA_EVENT_CONFIG`; otherwise a generic fallback. This `protocol_config` string travels all the way to the generated artifacts — it's what Layer 4's result aggregator stamps onto the final output.

### Memory — `memory_agent.py`

A module-level list, genuinely stateful within one running process but reset on restart. Each run is fingerprinted (first 12 hex chars of a SHA-256 of the cleaned input) and compared against prior entries that share a domain or intent, giving a rough "have we seen something like this before" signal.

### Planning — `planning_agent.py`

Builds an ordered list of step names. It always starts with three fixed steps, conditionally adds `expand_pattern_search` when complexity is `HIGH`, adds `generate_esql` and/or `generate_xsd` depending on intent, and always closes with three fixed steps. Two of those fixed steps — `load_memory_context` and `reason_over_patterns` — are descriptive only; they don't correspond to anything the Execution agent recognizes, and get silently dropped in the next stage.

### Execution — `execution_agent.py`

Filters the plan through a static task map — only six step names are recognized — attaching an artifact name and priority to each. This filtered, ordered list is what Layer 4's scheduler actually consumes to decide what runs, and what can run in parallel.

### Monitoring & Learning — `monitoring_agent.py`, `learning_agent.py`

Monitoring is independent of the other five — it only looks at whatever errors have already accumulated in pipeline state. Learning reads Monitoring's output and turns error signals into a recommendation (`review_security_and_syntax_patterns`) plus a flagged pattern for review; with no errors, it defaults to `continue_baseline_generation`. Nothing consumes `pattern_updates` yet — it's a hook for a production-telemetry feedback loop that's still on the roadmap.

**`process_agents(...)` — real output:**

```json
{
  "execution_plan": [
    "load_memory_context", "fetch_context_qdrant", "reason_over_patterns",
    "expand_pattern_search",
    "generate_xsd",
    "generate_protocol_config", "run_fail_fast_qa", "emit_monitoring_signals"
  ],
  "agent_logs": [
    "Planning Agent: Created 8-step route.",
    "Reasoning Agent: Infer format_transformation using MQ_TO_HTTP_CONFIG for banking_wealth_management.",
    "Memory Agent: Tracked 1 run(s); 0 prior run(s) share domain or intent.",
    "Execution Agent: Scheduled 5 generator task(s).",
    "Monitoring Agent: Pre-QA signals collected.",
    "Learning Agent: 1 recommendation(s) prepared."
  ],
  "agent_context": {
    "reasoning": {
      "protocol_config": "MQ_TO_HTTP_CONFIG",
      "transformation_type": "format_transformation",
      "pattern_focus": ["xml_mapping", "json_output", "mq_listener"],
      "confidence": 0.85
    },
    "execution_tasks": [
      { "task": "fetch_context_qdrant",   "priority": 1 },
      { "task": "expand_pattern_search", "priority": 1 },
      { "task": "generate_xsd",          "priority": 2 },
      { "task": "generate_protocol_config", "priority": 3, "config": "MQ_TO_HTTP_CONFIG" },
      { "task": "run_fail_fast_qa",      "priority": 4 }
    ]
  }
}
```

*(`expand_pattern_search` was included because complexity was `HIGH`; `generate_esql` was never scheduled because the intent was `generate_schema`.)*

This is the honest, slightly awkward part worth calling out: because Layer 1 classified the intent as `generate_schema` (the text mentions "the customer schema" in passing), the plan never schedules `generate_esql` at all — even though the requirement is unmistakably about transforming a message. A keyword-priority heuristic is fast and dependency-free, but it has exactly this kind of sharp edge. It's a useful reminder that Layers 1–3 are a fast, cheap first pass — not a substitute for the LLM-backed generation and QA steps that follow in Layers 5 and 6.

## Putting it together

| | |
|---|---|
| **Input** | 52 words describing an MQ→JSON transform, with an account number, email, and password embedded in it. |
| **Layer 1** | 3 PII types redacted; intent resolved to **generate_schema**; protocols **MQ, REST**; formats **JSON, XML**. |
| **Layer 2** | Domain **banking_wealth_management** (0.75 confidence, keyword method); complexity **HIGH** (5/6); banking system **Core-WM**. |
| **Layer 3** | Strategy **MQ_TO_HTTP_CONFIG** / format_transformation (0.85 confidence); 5 tasks scheduled, XSD generation only. |
| **Next** | Layer 4 schedules and routes these tasks through LangGraph; Layer 5 retrieves Qdrant patterns and calls a local Ollama model; Layer 6 runs fail-fast QA before the result reaches the caller. |

## Why it's built this way

- **Redact before anything persists or embeds.** Embeddings get written into Qdrant; if PII were still present when Layer 2 embeds the text, it would end up sitting in a vector index. Redaction has to happen first, structurally, not as an afterthought.
- **Keyword scoring as the floor, a model as the ceiling.** The zero-shot classifier only overrides the keyword result when it's more confident, and the whole thing degrades to keyword-only if `transformers` isn't installed. Nothing in Layers 1–3 has a hard dependency on a model being available.
- **Deterministic agents before generative ones.** Layer 3's rule-based reasoning is fast, free, and fully unit-testable — and it's exactly what makes it possible to test Layer 4's scheduling and routing logic without ever spinning up an LLM.

---

*Part 2 covers Layers 4–6: LangGraph orchestration, Qdrant + Ollama generation, and fail-fast QA.*
*`src/layer1_input` · `src/layer2_nlp` · `src/layer3_agents`*
