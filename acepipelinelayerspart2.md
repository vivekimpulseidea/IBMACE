# From Protocol to Proof

**Part 2 of 2 — Layers 4–6 of the IBM ACE agentic code generator**
*How Layers 4–6 turn a scheduled plan into generated ESQL and XSD — orchestrated by a real LangGraph state machine, grounded in retrieved patterns, and rejected outright if it fails a fail-fast QA gate.*

The pipeline's only two LLM calls happen in this half.

```
[Layer 1: Input] [Layer 2: NLP] [Layer 3: Agents]   [Layer 4: Workflow] → [Layer 5: Generators] → [Layer 6: QA]
└──────── covered in Part 1 ────────┘                └──────────────── covered in this article ────────────────┘

scheduled task list ───────────────────────────────────────────────────────→ ESQL + XSD, validated
```

Layers 1–3 (covered in Part 1) understood the request. Layers 4–6 schedule it, generate against it, and gate the result.

---

Part 1 left off with a task list: a set of scheduled steps like `fetch_context_qdrant`, `generate_esql`, `generate_xsd`, each carrying a priority, plus a `protocol_config` string inferred by the Reasoning agent. None of it had actually run yet.

Layers 4 through 6 are where that plan becomes real work: a compiled [LangGraph](https://langchain-ai.github.io/langgraph/) state machine walks the task list, retrieves reference patterns from Qdrant, calls a local Ollama model to generate ESQL and XSD, and runs the result through four fail-fast checks before anything reaches the caller. This is also where the pipeline's *only* two LLM calls live — everything before this point, as Part 1 covered, was deterministic rule-matching.

## Layer 4 — Workflow Orchestration
### `src/layer4_workflow/`
**A dependency graph, a state machine, and two conditional gates**

Layer 4 is two things wearing one name: a small dependency-scheduling library that's pure Python and fully unit-testable on its own, and the LangGraph wiring that turns the whole six-layer pipeline into one compiled, invokable graph.

### The state contract — `state.py`

Every node reads and writes a single `PipelineState` `TypedDict`. Two fields use custom merge behavior so that parallel branches can't silently overwrite each other: `agent_logs` and `errors` use LangGraph's `operator.add` (each node's list gets appended, not replaced), and `generated_artifacts` uses a small custom `merge_dicts` reducer — so the ESQL branch writing `{"esql": ...}` and the XSD branch writing `{"xsd": ...}` at the same time both survive into the merged state.

### The compiled graph — `graph.py`

`build_orchestration_graph()` wires ten nodes with two conditional routers. It's the actual shape of the pipeline, not a simplification of it:

```
                         ┌───────────────┐
                         │ Layer1_Input  │
                         └───────┬───────┘
                                 ▼
                        ⬦ route_after_input ⬦
                         /                 \
                    abort                   continue
                     ▼                         ▼
                 ┌───────┐               ┌───────────────┐
                 │ Abort │               │  Layer2_NLP   │
                 └───┬───┘               └───────┬───────┘
                     ▼                            ▼
                   END                    ┌───────────────┐
                                           │ Layer3_Agents │
                                           └───────┬───────┘
                                                    ▼
                                          ┌──────────────────────┐
                                          │ Layer4_Orchestration │
                                          └──────────┬───────────┘
                                                      ▼
                                        ⬦ route_after_orchestration ⬦
                                          /                       \
                                skip_generation                 continue
                                    │                                ▼
                                    │                       ┌──────────────────┐
                                    │                       │ Retrieve_Context  │
                                    │                       └─────────┬─────────┘
                                    │                          (parallel split)
                                    │                        ▼                 ▼
                                    │              ┌──────────────────┐ ┌──────────────────┐
                                    │              │  Generate_ESQL   │ │  Generate_XSD    │
                                    │              └────────┬─────────┘ └────────┬─────────┘
                                    │                        \                  /
                                    │                         ▼                ▼
                                    │                    ┌──────────────────────┐
                                    │                    │  Aggregate_Results   │
                                    │                    └──────────┬───────────┘
                                    └────────────────────────────────▼
                                                              ┌──────────────┐
                                                              │  Layer6_QA   │
                                                              └──────┬───────┘
                                                                     ▼
                                                                    END
```

The full compiled graph from `build_orchestration_graph()`. The `skip_generation` path is real: a plan with unmet dependencies routes straight to QA, bypassing generation entirely — see below.

### Dependencies and parallel groups — `dependency_manager.py`

A second, independent dependency graph — separate from anything Layer 3's Execution agent computed — declares what each task needs before it can run:

```python
TASK_DEPENDENCIES = {
    "fetch_context_qdrant":     [],
    "expand_pattern_search":    ["fetch_context_qdrant"],
    "generate_esql":            ["fetch_context_qdrant"],
    "generate_xsd":             ["fetch_context_qdrant"],
    "generate_protocol_config": ["generate_esql", "generate_xsd"],
    "run_fail_fast_qa":         ["generate_protocol_config"],
}

PARALLEL_GROUPS = [["generate_esql", "generate_xsd"]]
```

`task_scheduler.schedule_workflow(agent_context)` takes Layer 3's `execution_tasks`, checks every task's dependencies against the *other tasks that were actually scheduled*, and produces `workflow_metadata` — the thing every downstream node consults before doing any work.

> **Worked example — the schema-only plan from Part 1, continued**
>
> Part 1's traced input got classified as `generate_schema` intent, so the Planning agent's execution plan only ever scheduled `generate_xsd` — never `generate_esql`. Watch what that does one layer down:

**`schedule_workflow(agent_context)` — real output — BLOCKED:**

```json
{
  "task_names": ["fetch_context_qdrant", "expand_pattern_search", "generate_xsd",
                 "generate_protocol_config", "run_fail_fast_qa"],
  "parallel_groups": [],
  "dependency_checks": {
    "fetch_context_qdrant": true,
    "expand_pattern_search": true,
    "generate_xsd": true,
    "generate_protocol_config": false,
    "run_fail_fast_qa": true
  },
  "dependencies_valid": false,
  "task_status": { "...": "pending", "generate_protocol_config": "blocked" }
}
```
`generate_protocol_config` needs `"generate_esql"`, which was never scheduled.

```
should_skip_generation(state)      → True
route_after_orchestration(state)   → "skip_generation"
```

Because `generate_protocol_config` declares a hard dependency on *both* generator tasks, and only one was ever scheduled, `dependencies_valid` comes back `False` for the whole plan. `should_skip_generation` catches that and the graph never visits `Retrieve_Context`, `Generate_ESQL`, `Generate_XSD`, or `Aggregate_Results` at all — it jumps straight to `Layer6_QA`, which will fail immediately on an empty artifact (more on that below). One upstream classification choice in Layer 1 cascades all the way through Layer 3's planning and Layer 4's dependency graph before anything gets a chance to generate.

Now the same mechanism on an input that classifies cleanly as `generate_esql_mapping` — both generator tasks get scheduled, the dependency graph is satisfied, and the parallel group actually forms:

**`schedule_workflow(agent_context)` — real output — CLEAN:**

```json
{
  "task_names": ["fetch_context_qdrant", "generate_esql", "generate_xsd",
                 "generate_protocol_config", "run_fail_fast_qa"],
  "parallel_groups": [["generate_esql", "generate_xsd"]],
  "dependencies_valid": true
}
```

```python
identify_parallel_batch(task_names, completed={"fetch_context_qdrant"}, ...)
  → ["generate_esql", "generate_xsd"]

route_after_orchestration(state)  → "continue"
```

### Routing and error handling — `error_handler.py`

Every node's failure funnels through one function, `handle_node_error(state, node, error)`, which produces the same shape regardless of which layer failed: an entry in `errors` and a matching line in `agent_logs`. Two router functions read that shared state to decide the graph's next edge — `route_after_input` (abort on an empty/invalid input) and `route_after_orchestration` (skip generation on an invalid or empty plan) — both shown as the two decision diamonds in the diagram above.

### Aggregation — `result_aggregator.py`

`aggregate_results()` is where the two parallel branches' writes get reconciled into one summary: it pulls `protocol_config` out of Layer 3's reasoning output (defaulting to `GENERIC_INTEGRATION_CONFIG` if generation was skipped entirely), marks the generator tasks `completed` in `task_status`, and computes a small `aggregation_summary` (`esql_generated`, `xsd_generated`, pattern counts retrieved) that's cheap to inspect without re-reading the full artifact strings.

## Layer 5 — Specialized Generators
### `src/layer5_generators/`
**Where the pipeline finally calls a model**

Everything up to this point has been free and instant. Layer 5 is where that changes: `Retrieve_Context` queries Qdrant, and `Generate_ESQL`/`Generate_XSD` each call a local Ollama model — the only two LLM calls anywhere in the pipeline.

### Retrieval — `vector_db.py`

`search_examples(query_text, kind, limit)` embeds the query with the same MiniLM model from Layer 2, then does a filtered similarity search against a Qdrant collection scoped to `kind="esql_pattern"` or `kind="schema_pattern"`. Today that collection is seeded by `seed_demo_patterns()` with four hardcoded documents — genuinely tiny, and called out explicitly as a gap in the project's pending work rather than something dressed up as production-ready:

```
# esql_pattern
"CREATE COMPUTE MODULE XmlToJsonTransform CREATE FUNCTION Main() RETURNS BOOLEAN BEGIN RETURN TRUE; END; END MODULE;"
"DECLARE inRef REFERENCE TO InputRoot.XMLNSC; CREATE LASTCHILD OF OutputRoot DOMAIN('JSON') NAME 'JSON';"
"SET OutputRoot.JSON.Data.accountId = InputRoot.XMLNSC.Account.Id;"

# schema_pattern
"<xsd:schema xmlns:xsd='http://www.w3.org/2001/XMLSchema'><xsd:element name='Customer'/></xsd:schema>"
```

### The prompt — `esql_gen.py`, `schema_gen.py`

Both generators follow the same shape: a system prompt setting the model's role and hard constraints, plus a user prompt assembling the cleaned input, the full `domain_metadata` dict from Layer 2, and whatever examples retrieval found. This is the literal, unmodified prompt `generate_esql_artifact()` builds for the clean, parallel-branch example above:

```
Generate IBM App Connect Enterprise / IBM Integration Bus ESQL for the request below.

Request:
Transform inbound XML customer message from MQ channel into a JSON REST payload for the settlement API.

Domain metadata:
{'banking_system': 'Core-WM', 'domain': 'banking_wealth_management', 'domain_confidence': 0.65,
 'domain_method': 'keywords', 'complexity_assessment': 'MEDIUM', 'complexity_score': 2, ...
 'entities': [{'text': 'MQ', 'label': 'SOURCE_ENDPOINT'}, {'text': 'JSON REST', 'label': 'TARGET_FORMAT'},
              {'text': 'customer', 'label': 'BUSINESS_OBJECT'}, ...]}

Reference examples:
Example 1:
CREATE COMPUTE MODULE XmlToJsonTransform CREATE FUNCTION Main() RETURNS BOOLEAN BEGIN RETURN TRUE; END; END MODULE;

Example 2:
DECLARE inRef REFERENCE TO InputRoot.XMLNSC; CREATE LASTCHILD OF OutputRoot DOMAIN('JSON') NAME 'JSON';

Return only ESQL code.
Constraints:
- Include CREATE COMPUTE MODULE
- Include Main() function
- Use clear mapping statements
- No markdown
- No explanation
```

Those constraints in the prompt are *advisory* — nothing stops a model from ignoring them. That's the entire reason Layer 6 exists as a separate, non-negotiable step rather than trusting the prompt.

### The client — `local_llm.py`

`LocalLLMClient` is a thin, dependency-free wrapper: one `requests.post` to Ollama's `/api/generate` with `stream: false`, returning the trimmed `response` field. `LocalLLMConfig` defaults to `llama3.2:3b` at a low 0.1 temperature — worth flagging honestly: the config isn't wired to the project's `LOCAL_LLM_*` environment variables unless a caller constructs and passes a `LocalLLMConfig` explicitly, so changing the model or endpoint via `.env` currently has no effect on the default client.

> **Why no live generation trace here**
>
> This walkthrough was written without a running Qdrant or Ollama instance, so unlike Part 1 and the rest of this piece, there's no real model output to show for this step — only the real prompt it would receive. Fabricating a plausible-looking ESQL response would misrepresent what actually happened, so it's left out on principle. Everything else in this article, including the QA results below, is genuine output from running the code.

## Layer 6 — Fail-fast QA
### `src/layer5_generators/qa_validators.py`
**The gate that doesn't trust the model**

Layer 6 is a single function, `run_fail_fast_validation()`, running four checks in a fixed order and raising `ValidationError` on the first one that fails:

| Check | Requires |
|---|---|
| `validate_esql_syntax` | `CREATE COMPUTE MODULE` and `Main` present in the ESQL |
| `validate_schema` | `<xsd:schema` and an `xmlns:xsd` namespace present in the XSD |
| `validate_security` | no account numbers, passwords, secrets, or API keys anywhere in the input or the generated code |
| `validate_compliance` | `banking_system` present in `domain_metadata` |

It runs inside `layer6_qa_node` as an ordinary graph node — not a try/except boundary around the whole pipeline — so a failure here lands in `state["errors"]` through the same `handle_node_error` path as every other layer, and the graph still reaches `END` cleanly either way.

Two real runs against the same well-formed ESQL, changed by exactly one line:

**`run_fail_fast_validation(...)` — well-formed artifact — PASS:**

```sql
CREATE COMPUTE MODULE XmlToJsonTransform
    CREATE FUNCTION Main() RETURNS BOOLEAN
    BEGIN
        SET OutputRoot.JSON.Data.accountId = InputRoot.XMLNSC.Account.Id;
        RETURN TRUE;
    END;
END MODULE;
```
```
→ validators pass; no ValidationError raised
```

**`run_fail_fast_validation(...)` — leaked account number — FAIL:**

```python
# one field literal-mapped instead of referencing the input tree:
esql = esql.replace(
    "InputRoot.XMLNSC.Account.Id",
    "'ACC-98231'"
)
```
```
→ ValidationError: "Security validation failed for pattern: ACC-\d+"
```

That second case is a direct callback to Part 1's redaction section — and it's the point. Layer 1 strips PII out of the *input* before anything downstream can see it; Layer 6 independently re-checks that no PII leaked into the *output*, using the same account-number pattern. Neither layer trusts the other to have caught it. If a model hallucinates a literal account number into generated ESQL instead of a proper field reference — a real failure mode for small local models under constrained prompts — this is what actually stops it from reaching a caller.

## Two inputs, two outcomes

| Stage | Schema-only input *(Part 1's example)* | Transform-first input *(this article)* |
|---|---|---|
| Layer 1 intent | **generate_schema** — "schema" keyword wins | **generate_esql_mapping** |
| Layer 3 plan | `generate_xsd` only | `generate_esql` + `generate_xsd` |
| Layer 4 dependency check | `generate_protocol_config` **blocked** | all satisfied, parallel group formed |
| Route | **skip_generation** → straight to QA | **continue** → retrieval + generation |
| Layer 6 result | fails on an empty ESQL artifact | would proceed to real validation |

## Why it's built this way

- **Dependency validation as a pre-flight check, not a runtime crash.** A plan that's internally inconsistent — asking for a protocol config that needs an artifact never scheduled — gets caught by Layer 4 before a single LLM call is spent on it, not discovered by a downstream `KeyError`.
- **Merge semantics that make parallelism safe.** `operator.add` on `agent_logs`/`errors` and a custom dict-merge on `generated_artifacts` mean `Generate_ESQL` and `Generate_XSD` can run as true parallel branches without a race condition on shared state.
- **QA that doesn't trust the prompt.** The generation prompts ask nicely for `CREATE COMPUTE MODULE`, no leaked data, valid XSD — and Layer 6 checks all of it again afterward, structurally, because a system prompt is a request, not a guarantee.

---

*Layers 1–3 (input processing, NLP, and the agent layer) are covered in Part 1.*
*`src/layer4_workflow` · `src/layer5_generators`*
