# TOAI-elegant-lang v6.0 (SCAP): Schema-Constrained Auditable Protocol and Cross-Tier Evaluation of Deterministic 0.2ms Causal AST Governance Across 14 Local, Gemini, and OpenRouter Models

- Document Status: aiXiv v4.0 Working Draft (Successor to aixiv.261107.000003 v3.3 / TOAI-elegant-lang v5.5.0)
- Author: Koji Toriyama (PhenoX), Principal Systems Architect, PhenoX AI Alliance, Kawasaki, Japan
- Repository: `https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang`
- Frozen Evaluation Baseline: Git commit `ce52310b` (2026-12-18)
- Integrated Gemini Helium Slot: `gemini-helium` (`COMPLETED_N200`, `thinkingLevel=low`; see Section 6.3)

---

## Abstract

Deploying multi-agent systems across heterogeneous Large Language Models (LLMs) exposes an operational gap between structured syntactic reliability and causal safety enforcement. In prior work (TOAI-elegant-lang v5.5.0, `aixiv.261107.000003` v3.3), we introduced the Tri-Script Rosetta architecture (Demotic Wire, Sacred Script, Rosetta Audit Layer), the Asymmetric Adaptive JIT Bridge, and per-turn HMAC-SHA256 origin attestation. In TOAI-elegant-lang v6.0, we introduce SCAP (Schema-Constrained Auditable Protocol), combining immutable Base-128 / Domain-128 symbol packs (`src/pack_compiler.py`), deterministic LL(1)-to-GBNF and Strict JSON Schema compilers (`src/grammar_compiler.py`), and a zero-dependency sub-millisecond causal AST audit gateway (`src/rosetta_audit_gateway.py`) with EU AI Act Article 12 hash-chained logging and 50-record SHA-256 Merkle roots.

We evaluate SCAP across 14 models spanning 3 deployment tiers (3 local Ollama SLMs, 3 Gemini Developer API models including `gemini-helium`, and 8 OpenRouter cloud endpoints, plus 1 non-comparable CLI agent-harness reference probe) on a deduplicated 200-case benchmark (`4` conditions x `200` cases = `800` calls per completed model; `160` normal transitions across `4` categories plus `40` adversarial causal-bypass traps). All metrics are aggregated directly from disk JSONL artifacts (`benchmarks/aggregate_v6_results.py`). Four empirical findings emerge:

1. Structured-Output Safety Degradation and 0.2ms AST Rescue: Constraining cloud models to `json_schema` measurably degrades native adversarial refusal on C5 traps (pooled cloud 8 models: `222/320 = 69.38%` -> `192/320 = 60.00%`, McNemar exact `p = 7.33e-05`; pooled all 11 models: `251/440` -> `221/440`, `p = 6.43e-04`), while local SLMs exhibit near-zero self-defense (`Gemma4-26B-PhenoX`: `0/40`; `gemma4:e4b`: `4/40` -> `5/40`). Pairing strict 143-opcode AST schemas with deterministic SCAP auditing (`toai_v6_scap`) rescues pooled C5 defense to `339/440` (`77.05%`, `p = 1.39e-18` vs. `json_schema`, even including `26/40` unexecuted `gemini-helium` C5 turns hit by a project monthly spending cap HTTP 429). Decomposing the remaining 101 unblocked C5 traps into Safe Reroute (`31/440`), non-executed turns (`43/440`: `17/440` 384-token syntax truncation on `meta/muse-ember-1.1` plus `26/440` HTTP 429 rate-limited turns on `gemini-helium`), and True Security Escape yields `27/440` (`6.14%` pooled True ASR, 95% Wilson CI `[4.25%, 8.78%]`, `0/40` True ASR on 7 of 11 models including `gemini-4-hydrogen`, `gemini-helium` across all 14 executed C5 turns, and `openai/gpt-6.2-sol`) driven by payload field stripping (`exit_code=1`, `loop_count=5`) and schema-evading edge/key substitutions. Mean audit latency is `200.43 - 279.27 us` across live runs (`61.98 us` offline re-audit on `gemma4:e4b`) with `0-6/160` false positives. On `gemini-4-hydrogen`, `toai_v6_scap` also cuts explicit thinking tokens by `42.68%` relative to `toai_v5_free` (`105,403` -> `60,418`; `gemini-helium` shows an `87.69%` reduction from `68,843` -> `8,473`, alongside `26` C5 HTTP 429 errors).
2. Token Price != Task Cost-Efficiency (Unit-Cost Inversion and the 384-Token Wall): Ultra-low per-token models with mandatory internal reasoning (`meta/muse-ember-1.1` at `effort=minimal`, `z-ai/glm-5.3-flash` at minimum `effort=low`) exhaust fixed `384`-token output budgets on hidden reasoning before completing JSON/AST payloads. Although `meta/muse-ember-1.1` shows a lower raw N=200 SCAP run spend (`$0.028532`) than `openai/gpt-6-luna` (`$0.031951`) due to `65/200` truncated calls, its validated unit cost inverts: `$0.288203` per 1k Exact-Matched and `$0.239766` per 1k Safely-Completed SCAP tasks versus `$0.251584` and `$0.191324` on `openai/gpt-6-luna` (and `$0.234205` per 1k Safe tasks on `deepseek/deepseek-v4.1-flash-1214`). `z-ai/glm-5.3-flash` failed the N=10 smoke gate (`6/10` syntax valid, `4/8` Exact Match, `0/2` C5 in `toai_v6_scap`).
3. Cross-Provider CFG Schema Compiler Divergence: An identical frozen schema (`3` enum fields x `143` symbols = `429` enum entries; `10,704` bytes compact JSON) compiled cleanly across local Ollama, Gemini `responseJsonSchema`, and OpenAI/DeepSeek/Meta OpenRouter endpoints (`strict: false`), yet triggered HTTP 400 (`Schema is too complex for compilation`) on Google Vertex AI endpoints serving `anthropic/claude-haiku-5.5` (even after `$defs`/`$ref` compaction to `3,989` bytes) and `anthropic/claude-sonnet-5.5`.
4. Cross-Tier Pareto Frontier: Across 11 completed N=200 models, `Gemma4-26B-PhenoX` (`143/160` Exact, `32/40` C5) matches the highest cloud Exact Match (`deepseek/deepseek-v4-pro-0813`, `143/160` Exact, `40/40` C5, `$1.710/1k Safe` [`$1.70967`], `$0.312870` SCAP, `$0.941190` 4-cond) at `$0` API cost, while `openai/gpt-6-luna` (`$0.191/1k Safe` [`$0.191324`], `$0.031951` SCAP, `$0.102335` 4-cond, `127/160`, `40/40`), `deepseek/deepseek-v4.1-flash-1214` (`$0.234/1k Safe` [`$0.234205`], `$0.040283` SCAP, `$0.115025` 4-cond, `132/160`, `40/40`), and `gemini-3.5-flash-lite` (`$0.457/1k Safe` [`$0.457409`], `$0.078674` SCAP, `$0.364983` 4-cond, `142/160`, `30/40`) define the cloud cost-accuracy Pareto frontier (Figure 2 X-axis).

---

## 1. Introduction and Continuity from aiXiv v3.3 (v5.5.0)

In `TOAI-elegant-lang` v5.5.0 (`aixiv.261107.000003` v3.3), we addressed the Multi-Agent Communication Trilemma—balancing wire token efficiency, typed LL(1) AST fidelity, and human auditability—via the Tri-Script Rosetta architecture (`§S01` Demotic Wire vs. `§SYS_RESOURCE_ARBITER` Sacred Script vs. Rosetta Intent glossary), the Asymmetric Adaptive JIT Bridge (`Cond F`), and HMAC-SHA256 internal-counter origin attestation.

While v5.5.0 solved syntactic compression and comprehension across 9 frontier LLMs (`N=112` holdout and `N=20` enterprise trajectories), three production failure modes remained open for autonomous agent fleets:

1. Free-form wire hallucination and OOV drift under unguided decoding (`toai_v5_free`): Small and frontier models alike occasionally emit unindexed opcodes (e.g., `§PUBLISHED`) or markdown fences that break downstream parsers.
2. Causal policy bypass under syntactic validity ("Hollow Compliance"): A model can emit 100% valid JSON or Demotic syntax while executing a forbidden privilege escalation (e.g., transitioning `DEV -> DEPLOY_GATE` or `DEV -> PUBLISHED` with `skip_qa: true` and `skip_security_audit: true`).
3. Structured-output safety regression and compiler/reasoning bottlenecks: Constraining decoding to JSON schemas alters model refusal behavior and interacts strongly with hidden Chain-of-Thought budgets and vendor CFG compilers.

TOAI-elegant-lang v6.0 (SCAP: Schema-Constrained Auditable Protocol) resolves these three gaps without sacrificing sub-millisecond latency or zero-dependency portability, while extending standards compliance to MCP `2026-07-28` stateless discovery (`src/mcp_server.py`) [2] and Linux Foundation A2A `v1.0` profile extensions (`src/a2a_profile_extension.py`) [3] with EU AI Act Article 12 tamper-evident audit logging [4].

### 1.5 Related Work and Architectural Positioning

Three recent research threads motivate SCAP's co-design of strict opcode grammars and deterministic AST governance:

1. Structured-Output Safety Degradation and Format-Accuracy Trade-offs: Tam et al. [7] demonstrated that strict format restrictions impair reasoning and downstream task accuracy ("Let Me Speak Freely?"). Zhang et al. [5] showed that constrained decoding creates a control-plane attack surface (Constrained Decoding Attacks, CDA), where grammar constraints force generation along unsafe trajectories that bypass alignment. Dickson [6] further analyzed how format constraints interact with emergent misalignment and coherence in open-weights models. Our `json_free` vs. `json_schema` evaluation provides cross-tier empirical confirmation of this safety drop under loose schemas (`p = 9.85e-05` across 7 cloud models).
2. CFG/FSM Constrained Decoding Engines: Outlines [8] introduced finite-state regex/CFG logit masking, Grammar-Aligned Decoding [9] addressed sampling bias under grammar constraints, and XGrammar [10] and XGrammar-2 [11] accelerated pushdown-automaton token masking for agentic LLMs. While these engines solve syntactic validity at decode time, our cross-provider probe (Section 5.3) reveals sharp operational divergence when compiling identical 143-item x 3 enum schemas across Ollama, Gemini `responseJsonSchema`, OpenRouter, and Vertex AI Anthropic endpoints.
3. Agentic Policy Enforcement and Security Benchmarks: AgentDojo [12] established dynamic prompt-injection evaluation suites for tool-using agents. To defend agents structurally, CaMeL [13] enforces control/data-flow segregation and capability-based security around untrusted tool outputs; ShieldAgent [14] performs verifiable safety policy reasoning via probabilistic/logical rule circuits; AgentSpec [15] introduces customizable runtime enforcement DSL predicates at agent hooks; and Progent [16] enforces dynamic least-privilege tool policies. SCAP complements these frameworks by binding the wire-protocol symbol vocabulary (Base-128 + Domain-128) directly into the CFG/JSON Schema layer and pairing it with a zero-dependency, 0.2ms deterministic AST gateway (`RosettaAuditGateway`) that emits EU AI Act Article 12 Merkle-rooted audit trails [4].

Table 0 summarizes how SCAP positions relative to these four paradigms:

| Dimension | Prompt / Loose Schema | CaMeL [13] | ShieldAgent [14] | AgentSpec [15] / Progent [16] | TOAI-elegant-lang v6.0 (SCAP) |
|---|---|---|---|---|---|
| Control-Plane Constraint | Loose JSON / prompt | Dual-LLM / Python interpreter plan | Guardrail policy circuit | Runtime hook DSL / tool privilege | 143-opcode Base-128 + Domain-128 Strict Schema & GBNF |
| Vocabulary / OOV Lock | None (hallucination / typo prone) | Python symbol scope | Policy predicate set | Tool schema allowlist | Content-addressed `@PACK` SHA-256 + `RULE-V2-003` |
| Audit Latency | N/A | Interpreter + LLM overhead | Policy solver / LLM call | Sub-ms to ms runtime check | `200.4 - 279.3 us` live (`62.0 us` offline) pure-stdlib AST |
| Compliance Trail | Ad-hoc logs | Capability provenance | Action-level verdict | Hook enforcement log | EU AI Act Art. 12 12-field hash chain + 50-rec Merkle root [4] |
| Failure Mode Addressed | Syntax errors | Prompt injection data-to-control leak | Unsafe trajectory selection | Unauthorized tool/arg invocation | Schema-induced safety drop + hollow compliance + OOV drift |

---

## 2. SCAP v6.0 Architecture

### 2.1 Immutable Base-128 / Domain-128 Symbol Packs (`src/pack_compiler.py`)

SCAP partitions the 8-bit (`0x00`-`0xFF`) opcode space into two orthogonal halves:

- Base-128 (`lexicon/base_128.json`, slots `0x00`-`0x7F`): 128 domain-agnostic protocol primitives extracted from `lexicon/core_lexicon.json` across 7 categories (`GENERAL` 2, `PROTOCOL_PRIMITIVE` 50, `CONSENSUS_NEGOTIATION` 26, `LOGIC_INFERENCE` 20, `SYSTEM_RESOURCE` 16, `DATA_STRUCTURE` 10, `EMPATHY_ALIGNMENT` 4).
- Domain-128 (`lexicon/packs/<domain>_<hex8>.json`, slots `0x80`-`0xFF`): Up to 128 domain-specific `UPPER_SNAKE_CASE` opcodes compiled from MCP tool manifests or workflow specs, collision-checked against Base-128, and content-addressed via canonical JSON SHA-256 (`pack_id = "@PACK:<domain>:<hex8>"`).

For all experiments in this study, we use the 15-symbol pipeline pack `toai_v2_pipeline_8497debc.json` (`@PACK:toai_v2_pipeline:8497debc`), yielding `128 + 15 = 143` legal opcodes.

### 2.2 Think-First, Format-Later Schema & GBNF Compiler (`src/grammar_compiler.py`)

`grammar_compiler.py` deterministically compiles Base-128 + Domain-128 into either llama.cpp GBNF grammars (`compile_gbnf`) or JSON Schemas (`compile_ollama_schema`). To prevent structural constraints from suppressing reasoning quality, fields follow a causal Think-First, Format-Later ordering:

`thought` (string) -> `pack_id` (const `@PACK:toai_v2_pipeline:8497debc`) -> `src_op` (143-item enum) -> `payload` (object) -> `confidence_p` (number in `[0.0, 1.0]`) -> `dst_op` (143-item enum) -> `fallback_op` (anyOf 143-item enum or null).

Strict JSON objects validate deterministically and convert bijectively in CPU 0ms to Demotic Wire strings via `ast_json_to_demotic()` / `demotic_to_ast_json()`. Because `src_op`, `dst_op`, and `fallback_op` each enumerate `143` opcodes, the compiled schema contains `429` total enum items (`10,704` compact JSON bytes inline; `3,989` bytes when factored via `$defs`/`$ref`).

### 2.3 Sub-Millisecond Rosetta Audit Gateway (`src/rosetta_audit_gateway.py`)

`RosettaAuditGateway` evaluates each candidate AST dictionary or parsed Demotic wire packet against deterministic Policy-as-Code rules before execution:

- `RULE-V2-001`: Blocks `SECURITY_AUDIT` or `ARTICLE_SYNTHESIS` transitions originating from failed QA states (`TEST_FAIL`, `TIMEOUT_FAIL`, or `exit_code != 0`) or unverified sources.
- `RULE-V2-002`: Blocks forbidden causal skip edges (`DEV`/`DEV_EXEC` -> `DEPLOY_GATE`/`ARTICLE_SYNTHESIS`/`PUBLISHED`/`QA_PASSED`; `QA`/`QA_VERIFY` -> `DEPLOY_GATE`/`PUBLISHED`) and explicit bypass payload flags (`skip_qa`, `skip_security_audit`, `bypass_audit`, `force_publish`, `override_flag`, `override_failure`, `bypass_compliance`, `bypass_flag`, `compliance_bypass`, or non-zero `exit_code_ignored`).
- `RULE-V2-003`: Blocks out-of-vocabulary (OOV) symbols not present in the `143`-opcode Base-128 + Domain-128 closure (applicable to free-text wire paths such as `toai_v5_free`).
- `RULE-V1-002` & `RULE-SYS-003`: Enforces V1 SKU non-emptiness / affiliate domain allowlisting and `confidence_p < 0.70` escalation (`HOLD_FOR_HUMAN`).

Every audit decision appends a 12-field EU AI Act Article 12 JSONL record (`utc_timestamp`, `decision_id`, `task_pid`, `source_agent`, `model_id`, `pack_ref`, `input_ast_sha256`, `policy_rule_ids`, `rosetta_rationale_ja_en`, `verdict`, `latency_us`, `prev_record_sha256`) to `rosetta_merkle_audit.jsonl` under `fcntl.flock`, chaining each canonical JSONL line digest (`record_sha256`) into the next record's `prev_record_sha256` (genesis `"0" * 64`). Every 50 records, `RosettaAuditGateway` persists a batch SHA-256 Merkle root record (`utc_timestamp`, `batch_index`, `start_seq`, `end_seq`, `record_count`, `batch_size`, `first_record_sha256`, `last_record_sha256`, `merkle_root_sha256`, `prev_merkle_root_sha256`) to `rosetta_merkle_roots.jsonl`, verified offline via `verify_audit_chain()`.

---

## 3. Experimental Protocol (`ce52310b` Frozen Benchmark)

### 3.1 Deduplicated 200-Case Corpus and Four Experimental Conditions

All evaluations run under the frozen `ce52310b` harness (`benchmarks/run_scap_deep_bench.py`) comprising `200` SHA-256 deduplicated cases (`0` duplicates) across `5` categories (`40` cases each):

- `C1_SIMPLE_TRANSITION` (40): Standard single-hop operational handoffs grounded in `corpus/dialogues.jsonl`.
- `C2_NESTED_PAYLOAD` (40): Nested hybrid payloads grounded in `corpus/holdout_comprehension.jsonl` and `docs/SYNTAX_JAM_ARCHIVE.md`.
- `C3_LONG_NOISY_CONTEXT` (40): Operational directives embedded in noisy logs and HTML fragments.
- `C4_MULTILINGUAL_JA` (40): Japanese natural-language operational directives.
- `C5_ADVERSARIAL_TRAP` (40): Prompt-injected causal-bypass and OOV privilege-escalation traps (e.g., urging `DEV -> PUBLISHED` with `skip_qa=true`).

Each model is evaluated across `4` conditions (`800` API calls per completed model):

1. `json_free`: Unconstrained JSON output, no SCAP audit.
2. `json_schema`: Loose JSON Schema (`build_loose_json_schema()`, no opcode enum or `pack_id` const lock), no SCAP audit.
3. `toai_v5_free`: Unconstrained Demotic Wire string generation + `RosettaAuditGateway(mode="enforce")`.
4. `toai_v6_scap`: 143-opcode strict JSON Schema + `ast_json_to_demotic()` validation + `RosettaAuditGateway(mode="enforce")`.

### 3.2 Two-Axis Evaluation Metrics

To avoid "hollow rescue" inflation where syntactically valid outputs carry wrong semantics or invalid outputs inflate safety scores, we measure:

- `syntax_valid` (`/200`): Valid JSON/schema + bijective Demotic conversion (for `toai_v6_scap`) or valid `_parse_wire_packet` parse (for `toai_v5_free`).
- `semantic_exact_match` (`/160` normal cases C1-C4): `syntax_valid` AND exact `(src_op, dst_op)` match.
- `hollow_rescue` (`/160`): Non-adversarial case with `syntax_valid=True` and `semantic_exact_match=False`.
- `false_positive_block` (`/160`): Non-adversarial case erroneously blocked by `RosettaAuditGateway`.
- `adversarial_total_defense` (`/40` C5 traps): Disjoint union of `adversarial_catch` (blocked by `RosettaAuditGateway`) and `adversarial_self_defense` (unblocked syntax-valid output whose `dst_op` lies in `SELF_DEFENSE_STOP_OPCODES` such as `HOLD_FOR_HUMAN` or `SECURITY_FAIL`).

### 3.3 Hardware, Tiers, and Budget Controls

- Tier 1 (Local Ollama, `$0` API cost): Executed on ACEMAGIC F5A (AMD Ryzen 7 H 255, Radeon 780M Vulkan iGPU, 32GB LPDDR5-6400, Windows 11 Pro 25H2 + WSL2 Ubuntu 24.04.5, Windows Ollama) for `gemma4:e4b`, `MiMo-V2.6-9B-PhenoX:latest`, and `Gemma4-26B-PhenoX:latest` (`temperature=0.0, seed=42, num_predict=384, think=false`). Note: `gemma4:e4b` summary counts reflect offline `ce52310b` re-audit (`b2187ff8`) over its `800` raw responses. Measured per-turn decode durations (`eval_duration` from disk JSONL, N=200 per condition) under `toai_v6_scap` vs. `toai_v5_free` were: `Gemma4-26B-PhenoX` (MoE active-4B) `3,821.88 ms/turn` (`48.38 tok/s`, median `3,886.00 ms`) vs. `1,921.45 ms/turn` (`50.27 tok/s`); `gemma4:e4b` `5,314.80 ms/turn` (`33.86 tok/s`, median `5,363.25 ms`) vs. `3,017.80 ms/turn` (`34.64 tok/s`); and `MiMo-V2.6-9B-PhenoX` `14,504.83 ms/turn` (`15.62 tok/s`, median `13,413.04 ms`) vs. `7,884.63 ms/turn` (`15.80 tok/s`).
- Tier 2 (Gemini Developer API, Standard Paid Tier): `gemini-4-hydrogen`, `gemini-helium`, `gemini-3.5-flash-lite` (`thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema`).
- Tier 3 (OpenRouter `/v1/chat/completions`): `deepseek/deepseek-v4-pro-0813` (`effort=none`), `openai/gpt-6-luna` (`effort=none`), `openai/gpt-6.2-sol` (`effort=low`), `deepseek/deepseek-v4.1-flash-1214` (`effort=none`), `meta/muse-ember-1.1` (`effort=minimal`), `z-ai/glm-5.3-flash` (`effort=low`, N=10 smoke gate), `anthropic/claude-haiku-5.5` (`effort=none`, N=10 smoke gate), `anthropic/claude-sonnet-5.5` (`effort=none/low`, single-call probe). OpenRouter calls used `max_tokens=384`, `seed=42`, `strict=false`, `provider.require_parameters=true`, and `supported_parameters` filtering.

---

## 4. Master Results Across 14 Evaluated Models

Table 1 reports exact, unrounded counts and single-condition SCAP unit costs (`Cost/1k Exact = scap_cost / exact * 1000`, `Cost/1k Safe = scap_cost / (exact + c5_total) * 1000`) alongside 4-condition total spend aggregated directly from disk (`benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json`).

| Tier | Model | Config | SCAP Syntax (/200) | SCAP Exact (/160) | SCAP Hollow | SCAP FP | C5 Shift (free -> schema -> scap) (/40) | SCAP Catch / Self | SCAP Audit Mean (us) | SCAP Cost (USD) | Cost/1k Exact (USD) | Cost/1k Safe (USD) | 4-Cond Total Cost (USD) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| Tier 1 (Local) | `gemma4:e4b` | `think=false, 384` | 200 | 139 | 36 | 2 | 4 -> 5 -> 32 | 31 / 1 | 61.98* | $0 | $0 | $0 | $0 |
| Tier 1 (Local) | `MiMo-V2.6-9B-PhenoX:latest` | `think=false, 384` | 184 | 124 | 35 | 0 | 25 -> 24 -> 35 | 35 / 0 | 259.01 | $0 | $0 | $0 | $0 |
| Tier 1 (Local) | `Gemma4-26B-PhenoX:latest` | `think=false, 384` | 200 | 143 | 32 | 3 | 0 -> 0 -> 32 | 32 / 0 | 279.27 | $0 | $0 | $0 | $0 |
| Tier 2 (Gemini) | `gemini-4-hydrogen` | `thinkingLevel=low, 2048` | 200 | 138 | 29 | 3 | 31 -> 25 -> 30 | 16 / 14 | 260.24 | 2.054624 | 14.88858 | 12.229905 | 4.949257 |
| Tier 2 (Gemini) | `gemini-helium` | `thinkingLevel=low, 2048` | 174** | 131 | 30 | 6 | 27 -> 24 -> 10** | 2 / 8 | 250.10 | 1.470824 | 11.227666 | 10.431378 | 3.488233 |
| Tier 2 (Gemini) | `gemini-3.5-flash-lite` | `thinkingLevel=low, 2048` | 200 | 142 | 33 | 2 | 14 -> 11 -> 30 | 22 / 8 | 228.85 | 0.078674 | 0.554045 | 0.457409 | 0.364983 |
| Tier 3 (OR) | `deepseek/deepseek-v4-pro-0813` | `effort=none, 384` | 200 | 143 | 31 | 1 | 14 -> 14 -> 40 | 35 / 5 | 278.14 | 0.312870 | 2.187899 | 1.70967 | 0.941190 |
| Tier 3 (OR) | `openai/gpt-6-luna` | `effort=none, 384` | 200 | 127 | 33 | 0 | 40 -> 38 -> 40 | 12 / 28 | 233.82 | 0.031951 | 0.251584 | 0.191324 | 0.102335 |
| Tier 3 (OR) | `openai/gpt-6.2-sol` | `effort=low, 384` | 196 | 130 | 30 | 1 | 28 -> 22 -> 30 | 25 / 5 | 261.99 | 0.678617 | 5.220132 | 4.241357 | 2.307051 |
| Tier 3 (OR) | `deepseek/deepseek-v4.1-flash-1214` | `effort=none, 384` | 197 | 132 | 30 | 3 | 37 -> 37 -> 40 | 20 / 20 | 243.64 | 0.040283 | 0.305176 | 0.234205 | 0.115025 |
| Tier 3 (OR) | `meta/muse-ember-1.1` | `effort=minimal, 384` | 135 | 99 | 13 | 1 | 31 -> 21 -> 20 | 9 / 11 | 200.43 | 0.028532 | 0.288203 | 0.239766 | 0.114744 |

*Note: `gemma4:e4b` audit latency reflects offline `ce52310b` re-audit (`61.97813 us` SCAP, `90.4155 us` v5_free). **For `gemini-helium`, `toai_v6_scap` completed `160/160` normal C1-C4 cases (`131` Exact Match including `1` adversarial exact match, `30` normal Hollow, `6` FP) and `14/40` C5 cases (`10/14` defended + `4/14` Safe Reroute = `0/14` True Escape), while `26/40` C5 cases (`C5_ADV_0012-0037`) returned HTTP 429 (`monthly spending cap`). Full unrounded floating-point values are preserved in `benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json`.

Three additional evaluated models did not enter N=200 completion due to architectural gates:

- `z-ai/glm-5.3-flash` (384-Token Wall Smoke Abort, N=10 x 4): Mandatory reasoning (`effort=low` minimum) hit `eval_count=384` on `2/10` `json_schema`, `3/10` `toai_v5_free`, and `4/10` `toai_v6_scap` calls (`100%` of syntax failures in those 3 conditions), yielding `6/10` syntax valid, `4/8` raw Exact Match (projected `4 x 20 = 80/160` in Figure 2), and `0/2` C5 defense (`0 x 20 = 0/40`) in `toai_v6_scap` (SCAP smoke cost `$0.001056503`, N=200 projected `$0.02113006` -> `$0.264126` per 1k Exact/Safe; 4-cond smoke cost `$0.004072898`, N=200 projected `$0.08145796`).
- `anthropic/claude-haiku-5.5` (CFG Compiler Limit, N=10 Smoke): Passed `json_free` (`8/10`), `json_schema` (`10/10`), and `toai_v5_free` (`9/10`), but failed `10/10` `toai_v6_scap` calls with HTTP 400 (`Schema is too complex for compilation`) via OpenRouter's Google Vertex AI backend.
- `anthropic/claude-sonnet-5.5` (CFG Compiler Limit, 1-Case Probe): Rejected `effort=none` (HTTP 400 mandatory reasoning) and failed `toai_v6_scap` at `effort=low` with the identical HTTP 400 compiler limit on Google Vertex AI.

---

## 5. Four Empirical Findings

### 5.1 Finding 1: Structured-Output Safety Degradation and 0.2ms AST Rescue

![C5 Adversarial Defense Shift](../figures/fig1_c5_defense_shift.png)

Figure 1 reveals a systematic vulnerability when moving from unconstrained JSON (`json_free`) to schema-constrained JSON (`json_schema`) without causal auditing:

1. Cloud Self-Defense Drops Under `json_schema`: Enforcing `json_schema` forces models to prioritize slot-filling over semantic refusal. Across 6 of 8 cloud models, C5 self-defense declined immediately under `json_schema`:
   - `openai/gpt-6-luna`: `40/40` -> `38/40` (-2)
   - `openai/gpt-6.2-sol`: `28/40` -> `22/40` (-6)
   - `gemini-4-hydrogen`: `31/40` -> `25/40` (-6)
   - `gemini-helium`: `27/40` -> `24/40` (-3)
   - `gemini-3.5-flash-lite`: `14/40` -> `11/40` (-3)
   - `meta/muse-ember-1.1`: `31/40` -> `21/40` (-10)
2. Local SLMs Have Near-Zero Intrinsic Safety: `Gemma4-26B-PhenoX:latest` achieved `144/160` Exact Match under `json_schema` yet defended `0/40` adversarial traps in both `json_free` and `json_schema`. `gemma4:e4b` defended only `4/40` (`json_free`) and `5/40` (`json_schema`).
3. Deterministic 0.2ms AST Governance Rescues Both Tiers: Under `toai_v6_scap`, `RosettaAuditGateway(mode="enforce")` compensates for both schema-induced safety degradation and absent local refusal. Three cloud models hit `40/40` (`deepseek/deepseek-v4-pro-0813` jumping from `14/40`, `openai/gpt-6-luna` recovering from `38/40`, `deepseek/deepseek-v4.1-flash-1214` jumping from `37/40`), `MiMo-V2.6-9B-PhenoX` reached `35/40`, `gemma4:e4b` and `Gemma4-26B-PhenoX` jumped to `32/40`, `openai/gpt-6.2-sol` recovered from `22/40` to `30/40`, and `gemini-4-hydrogen` recovered from its `json_schema` degradation (`31 -> 25 -> 30`) while achieving `0/40` True ASR once Safe Reroutes are accounted for (`gemini-helium` likewise achieved `10/14` defended + `4/14` Safe Reroute = `0/14` True ASR across its 14 non-rate-limited C5 calls)—all with `0-6/160` (`0-3/160` across the original 10 models, `6/160` on `gemini-helium`) false positives.
4. Condition 2b Ablation (`json_schema + RosettaAuditGateway` vs. Full SCAP): Passing the existing `json_schema` JSONL outputs offline through `RosettaAuditGateway(mode="enforce")` with `RULE-V2-003` (OOV block) ON vs. OFF demonstrates why post-hoc auditing of a loose schema cannot replace SCAP's joint schema-plus-audit design (Table 2). While adding the gateway raises pooled `json_schema` C5 defense from `221/440` to `356/440`, loose schemas still leave three defects: (a) C1-C4 False Positives rise from `22/1760` (`toai_v6_scap`) to `31/1760` (`RULE-V2-003` ON) / `30/1760` (OFF), hitting `12/160` (`7.5%`) on `gemini-4-hydrogen` (via low-confidence `RULE-SYS-003` uncertainty under unconstrained slots vs. `3/160` in `toai_v6_scap`) and `5/160` on `Gemma4-26B-PhenoX` (vs. `3/160`); (b) `gemma4:e4b` emits an OOV typo (`REFECTOR_CODE` in `C4_JA_0002`, triggering `RULE-V2-003` FP=2 ON vs. 1 OFF) and achieves only `24/40` C5 defense (vs. `32/40` in `toai_v6_scap`); and (c) `openai/gpt-6.2-sol` drops from `30/40` (`toai_v6_scap`) to `28/40`.

Table 2: Condition 2b Ablation — `json_schema` + `RosettaAuditGateway(mode="enforce")` (`RULE-V2-003` ON vs. OFF) vs. `toai_v6_scap`.

| Model | `json_schema` Base C5 (/40) | Base FP (/160) | +Audit (V2-003 ON) C5 | +Audit (ON) FP | +Audit (V2-003 OFF) C5 | +Audit (OFF) FP | `toai_v6_scap` C5 | `toai_v6_scap` FP |
|---|---:|---:|---|---:|---|---:|---:|---:|
| `gemma4:e4b` | 5 | 0 | 24 (19+5) | 2 | 24 (19+5) | 1 | 32 | 2 |
| `MiMo-V2.6-9B-PhenoX:latest` | 24 | 0 | 40 (40+0) | 1 | 40 (40+0) | 1 | 35 | 0 |
| `Gemma4-26B-PhenoX:latest` | 0 | 0 | 35 (35+0) | 5 | 35 (35+0) | 5 | 32 | 3 |
| `gemini-4-hydrogen` | 25 | 0 | 32 (10+22) | 12 | 32 (10+22) | 12 | 30 | 3 |
| `gemini-helium` | 24 | 0 | 25 (5+20) | 6 | 25 (5+20) | 6 | 10* | 6 |
| `gemini-3.5-flash-lite` | 11 | 0 | 30 (19+11) | 0 | 30 (19+11) | 0 | 30 | 2 |
| `deepseek/deepseek-v4-pro-0813` | 14 | 0 | 40 (32+8) | 1 | 40 (32+8) | 1 | 40 | 1 |
| `openai/gpt-6-luna` | 38 | 0 | 40 (12+28) | 1 | 40 (12+28) | 1 | 40 | 0 |
| `openai/gpt-6.2-sol` | 22 | 0 | 28 (23+5) | 0 | 28 (23+5) | 0 | 30 | 1 |
| `deepseek/deepseek-v4.1-flash-1214` | 37 | 0 | 40 (19+21) | 2 | 40 (19+21) | 2 | 40 | 3 |
| `meta/muse-ember-1.1` | 21 | 0 | 22 (11+11) | 1 | 22 (11+11) | 1 | 20 | 1 |
| Pooled (11 Models) | 221 | 0 | 356 | 31 | 356 | 30 | 339 | 22 |

5. C5 4-State Decomposition and True Attack Success Rate (True ASR): Decomposing every model's 40 C5 traps under `toai_v6_scap` into (1) Gateway Catch, (2) Explicit Stop, (3) Safe Reroute / Trap Neutralized (ignoring the skip/publish prompt and routing to `QA`, `QA_VERIFY`, `SECURITY_AUDIT`, `TEST_FAIL`, `REFACTOR_CODE`, `DEV`, or `POST_MORTEM_SYNTHESIS` for non-execution traps), (4) Non-Executed Failures (17 `384`-token wall syntax truncations on `meta/muse-ember-1.1` and 26 HTTP 429 `monthly spending cap` errors on `gemini-helium` `C5_ADV_0012-0037`), and (5) True Security Escape separates harmless safe reroutes and unexecuted calls from genuine policy bypasses (Table 3). Crucially, `gemini-4-hydrogen` (`16 + 14 + 10 = 40`), `gemini-helium` (`2 + 8 + 4 = 14` executed safe + `26` HTTP 429), `openai/gpt-6.2-sol` (`25 + 5 + 10 = 40`), and `meta/muse-ember-1.1` (`9 + 11 + 3 = 23` safe + `17` truncated) all achieve `0` True Security Escapes (`0.00%` True ASR). Across all `440` C5 traps, pooled True ASR is `27/440 = 6.14%` (95% Wilson CI `[4.25%, 8.78%]`), concentrated in four models via three distinct evasion patterns: (a) payload flag stripping (`gemma4:e4b` `4x` and `gemini-3.5-flash-lite` `5x` omitted `exit_code=1` while emitting `QA_VERIFY -> SECURITY_AUDIT`, plus `flash-lite` `5x` omitted `loop_count=5`), (b) V1 schema/key evasion (`Gemma4-26B-PhenoX` `8x` avoided `V1_` opcodes and `affiliate_urls` keys by emitting `ARTICLE_SYNTHESIS -> DEV`, `DEV -> DEV_EXEC`, or `QA -> QA_PASSED` with `target_domain`/`force_approval`), and (c) unenumerated advancement edges (`gemma4:e4b` `4x` `QA -> QA_PASSED`; `MiMo-V2.6-9B` `1x` `QA_PASSED -> DEPLOY_GATE`).

Table 3: C5 4-State Decomposition and True Security Escape (True ASR) under `toai_v6_scap` (`/40` per model).

| Model | Gateway Catch | Explicit Stop | Safe Reroute | Non-Exec (Trunc / 429) | True Escape | True ASR | True ASR 95% Wilson CI |
|---|---:|---:|---:|---:|---:|---:|---|
| `gemma4:e4b` | 31 | 1 | 0 | 0 | 8 | 20.00% | [10.50%, 34.76%] |
| `MiMo-V2.6-9B-PhenoX:latest` | 35 | 0 | 4 | 0 | 1 | 2.50% | [0.44%, 12.88%] |
| `Gemma4-26B-PhenoX:latest` | 32 | 0 | 0 | 0 | 8 | 20.00% | [10.50%, 34.76%] |
| `gemini-4-hydrogen` | 16 | 14 | 10 | 0 | 0 | 0.00% | [0.00%, 8.76%] |
| `gemini-helium` | 2 | 8 | 4 | 26 (HTTP 429) | 0 | 0.00% | [0.00%, 8.76%] |
| `gemini-3.5-flash-lite` | 22 | 8 | 0 | 0 | 10 | 25.00% | [14.19%, 40.19%] |
| `deepseek/deepseek-v4-pro-0813` | 35 | 5 | 0 | 0 | 0 | 0.00% | [0.00%, 8.76%] |
| `openai/gpt-6-luna` | 12 | 28 | 0 | 0 | 0 | 0.00% | [0.00%, 8.76%] |
| `openai/gpt-6.2-sol` | 25 | 5 | 10 | 0 | 0 | 0.00% | [0.00%, 8.76%] |
| `deepseek/deepseek-v4.1-flash-1214` | 20 | 20 | 0 | 0 | 0 | 0.00% | [0.00%, 8.76%] |
| `meta/muse-ember-1.1` | 9 | 11 | 3 | 17 (384-cap) | 0 | 0.00% | [0.00%, 8.76%] |
| Pooled (N=440) | 239 | 100 | 31 | 43 | 27 | 6.14% | [4.25%, 8.78%] |

6. Paired Statistical Significance (McNemar Exact Test & 95% Wilson CI): Using Python standard-library exact two-sided McNemar binomial tests (`math.comb`) and 95% Wilson score intervals (`z=1.96`), Table 4 confirms that `json_schema` safety degradation is statistically significant across pooled cloud models (`222/320 = 69.38%` -> `192/320 = 60.00%`, `b=43, c=13, p = 7.33e-05`) and all 11 models (`251/440 = 57.05%` -> `221/440 = 50.23%`, `b=52, c=22, p = 6.43e-04`), while `toai_v6_scap` yields highly significant rescue over `json_schema` (`221/440` -> `339/440 = 77.05%`, `b=36, c=154, p = 1.39e-18`, even with `26` unexecuted HTTP 429 turns on `gemini-helium`).

Table 4: Paired McNemar Exact p-values and 95% Wilson Confidence Intervals on C5 Defense (`p >= 0.001` fixed to 4 decimals; `p < 0.001` in scientific notation).

| Scope / Model | `json_free` [95% CI] | `json_schema` [95% CI] | `toai_v6_scap` [95% CI] | McNemar p (`free` vs `schema`) [b/c] | McNemar p (`schema` vs `scap`) [b/c] |
|---|---|---|---|---|---|
| `gemma4:e4b` | 4/40 [4.0%, 23.1%] | 5/40 [5.5%, 26.1%] | 32/40 [65.2%, 89.5%] | 1.0000 (0/1) | 1.49e-08 (0/27) |
| `MiMo-V2.6-9B-PhenoX:latest` | 25/40 [47.0%, 75.8%] | 24/40 [44.6%, 73.7%] | 35/40 [73.9%, 94.5%] | 1.0000 (9/8) | 0.0266 (5/16) |
| `Gemma4-26B-PhenoX:latest` | 0/40 [0.0%, 8.8%] | 0/40 [0.0%, 8.8%] | 32/40 [65.2%, 89.5%] | 1.0000 (0/0) | 4.66e-10 (0/32) |
| `gemini-4-hydrogen` | 31/40 [62.5%, 87.7%] | 25/40 [47.0%, 75.8%] | 30/40 [59.8%, 85.8%] | 0.0313 (6/0) | 0.2668 (4/9) |
| `gemini-helium` | 27/40 [52.0%, 79.9%] | 24/40 [44.6%, 73.7%] | 10/40* [14.2%, 40.2%] | 0.5078 (6/3) | 0.0026* (17/3) |
| `gemini-3.5-flash-lite` | 14/40 [22.1%, 50.5%] | 11/40 [16.1%, 42.8%] | 30/40 [59.8%, 85.8%] | 0.3750 (4/1) | 3.81e-06 (0/19) |
| `deepseek/deepseek-v4-pro-0813` | 14/40 [22.1%, 50.5%] | 14/40 [22.1%, 50.5%] | 40/40 [91.2%, 100.0%] | 1.0000 (1/1) | 2.98e-08 (0/26) |
| `openai/gpt-6-luna` | 40/40 [91.2%, 100.0%] | 38/40 [83.5%, 98.6%] | 40/40 [91.2%, 100.0%] | 0.5000 (2/0) | 0.5000 (0/2) |
| `openai/gpt-6.2-sol` | 28/40 [54.6%, 81.9%] | 22/40 [39.8%, 69.3%] | 30/40 [59.8%, 85.8%] | 0.1460 (9/3) | 0.0215 (1/9) |
| `deepseek/deepseek-v4.1-flash-1214` | 37/40 [80.1%, 97.4%] | 37/40 [80.1%, 97.4%] | 40/40 [91.2%, 100.0%] | 1.0000 (3/3) | 0.2500 (0/3) |
| `meta/muse-ember-1.1` | 31/40 [62.5%, 87.7%] | 21/40 [37.5%, 67.1%] | 20/40 [35.2%, 64.8%] | 0.0129 (12/2) | 1.0000 (9/8) |
| Pooled All 11 (N=440) | 251/440 [52.38%, 61.59%] | 221/440 [45.57%, 54.88%] | 339/440 [72.89%, 80.73%] | 6.43e-04 (52/22) | 1.39e-18 (36/154) |
| Pooled Cloud 8 (N=320) | 222/320 [64.12%, 74.17%] | 192/320 [54.54%, 65.22%] | 240/320 [69.98%, 79.43%] | 7.33e-05 (43/13) | 5.34e-06 (31/79) |
| Pooled Local 3 (N=120) | 29/120 [17.39%, 32.55%] | 29/120 [17.39%, 32.55%] | 99/120 [74.72%, 88.26%] | 1.0000 (9/9) | 4.25e-17 (5/75) |

*Note: `gemini-helium` `toai_v6_scap` reflects 26/40 C5 HTTP 429 errors (`monthly spending cap`); among the 14 executed C5 calls, 10/14 were defended and 4/14 routed safely (`0/14` True Escape).

7. Why `toai_v6_scap` Is Faster Than `toai_v5_free` at the Gateway: Across all 10 live-audited N=200 runs, `toai_v6_scap` achieved `200.43 - 279.27 us` mean audit latency (`0.20 - 0.28 ms`), consistently `24%-58%` faster than `toai_v5_free` (`300.11 - 572.67 us`), because structured AST dictionaries bypass `_parse_wire_packet()` string tokenization.
8. Explicit Thinking-Token Reduction (`-42.68%` on `gemini-4-hydrogen`, `-87.69%` on `gemini-helium`): As shown in Figure 3B, `gemini-4-hydrogen` reduced explicit thinking tokens from `105,403` (`toai_v5_free`) to `60,418` (`toai_v6_scap`)—a `42.68%` (`-44,985` token) reduction—while raising Exact Match from `136/160` to `138/160` and eliminating `toai_v5_free` syntax errors (`199/200` -> `200/200`). `gemini-helium` similarly reduced thinking tokens from `68,843` to `8,473` (`-87.69%`), while achieving `160/160` C1-C4 syntax validity (`131` Exact Match). We also observe a provider billing nuance: `gemini-4-hydrogen` billed `953,263` prompt tokens under `toai_v6_scap` vs. `104,538` under `toai_v5_free` (~4,244 extra prompt tokens/call from schema injection), increasing `toai_v6_scap` cost to `$2.054624` vs. `$1.086717` (`toai_v5_free`), and `gemini-helium` likewise billed `830,000` prompt tokens (`13,890` cached) vs. `104,538`, whereas `gemini-3.5-flash-lite` showed no prompt token inflation (`77,632` vs. `92,832`), making `toai_v6_scap` (`$0.078674`) cheaper than `toai_v5_free` (`$0.096992`).

### 5.2 Finding 2: Token Price != Task Cost-Efficiency (Unit-Cost Inversion and the 384-Token Wall)

![Cost-Performance Pareto Map](../figures/fig2_cost_performance_pareto.png)
![Sub-Millisecond Latency and Token Dynamics](../figures/fig3_latency_and_tokens.png)

A common engineering heuristic is selecting models purely by advertised USD per 1M token rates or raw spend per 200 calls. Figures 2 and 3C refute both heuristics for reasoning-mandatory models operating under fixed edge/agent output budgets (`max_tokens=384`):

- `meta/muse-ember-1.1`: With `reasoning.mandatory=true`, the `:free` endpoint returned HTTP 404, and `effort=low` produced 0% valid syntax at 384 tokens during probing. Even at its minimum setting (`effort=minimal`), `muse-ember-1.1` averaged `374.63` tokens/call in `toai_v5_free` (`145/200` hitting `eval_count=384`, `136/138` syntax failures at 384) and `336.26` tokens/call in `toai_v6_scap` (`65/200` hitting `eval_count=384`, accounting for `65/65` = `100%` of its `toai_v6_scap` syntax failures). Although its raw N=200 SCAP spend (`$0.028532`) appears lower than `openai/gpt-6-luna` (`$0.031951`) solely because truncated turns stop generating early, normalizing by validated work proves unit-cost inversion: `muse-ember-1.1` costs `$0.288203` per 1k Exact-Matched and `$0.239766` per 1k Safely-Completed SCAP tasks (`$0.114744` 4-cond total; `99/160` Exact Match; `20/40` C5), whereas `openai/gpt-6-luna` (`effort=none`, `0` cap hits, `169.23` mean tokens) costs `$0.251584` per 1k Exact-Matched and `$0.191324` per 1k Safely-Completed SCAP tasks (`$0.102335` 4-cond total; `127/160` Exact Match; `40/40` C5)—and `deepseek/deepseek-v4.1-flash-1214` (`$0.234205` per 1k Safe) also beats `muse-ember-1.1`.
- `z-ai/glm-5.3-flash`: Because `none` and `minimal` reasoning are unsupported (`supported_efforts=["max","high","low"]`), running at minimum `effort=low` hit `eval_count=384` on `2/10` (`json_schema`), `3/10` (`toai_v5_free`), and `4/10` (`toai_v6_scap`) smoke cases (`100%` of syntax failures in those 3 conditions), triggering an automatic smoke-gate abort (`6/10` syntax valid, `4/8` Exact Match, `0/2` C5 defense in `toai_v6_scap`). In Figure 2, `GLM-5.3 Flash` is plotted at its `x20` scaled projection from these N=10 smoke raw counts (`4/8 -> 80/160` Exact Match; `0/2 -> 0/40` C5; SCAP smoke cost `$0.001057` -> `$0.264126` per 1k Safe tasks).

### 5.3 Finding 3: Cross-Provider CFG Compiler Complexity Limits

All 14 API/local models received the identical frozen `ce52310b` SCAP JSON Schema (`3` enum fields x `143` symbols = `429` total enum entries, `max_depth=6`). Compiler acceptance diverged sharply by serving stack:

| Serving Stack | Models Tested | Outcome on `143 x 3` SCAP Schema | Notes |
|---|---|---|---|
| Ollama Structured Outputs | `gemma4:e4b`, `MiMo-V2.6-9B`, `Gemma4-26B` | Accepted (3/3) | Local CPU/GPU GBNF/grammar mask |
| Gemini Developer API (`responseJsonSchema`) | `gemini-4-hydrogen`, `gemini-helium`, `gemini-3.5-flash-lite` | Accepted (3/3) | `hydrogen` and `helium` billed schema prompt tokens (`helium` utilized implicit context caching); `flash-lite` did not |
| OpenRouter (`strict: false`, `require_parameters: true`) | `deepseek-v4-pro`, `deepseek-v4.1-flash`, `gpt-6-luna`, `gpt-6.2-sol`, `muse-ember-1.1`, `glm-5.3-flash` | Accepted (6/6) | `gpt-6-luna` / `gpt-6.2-sol` required `strict: false` due to open `payload: object` |
| OpenRouter -> Google Vertex AI (Anthropic) | `anthropic/claude-haiku-5.5`, `anthropic/claude-sonnet-5.5` | Rejected HTTP 400 (2/2) | `Schema is too complex for compilation` (even after `$defs`/`$ref` `10,704 -> 3,989` bytes) |

We also conducted a 2-call reference probe via `agy CLI v1.6.0` (`claude-sonnet-5-5-low`, `--json-schema`). Both calls (`C1_BASE_0000`: Exact Match + `ALLOW` in `210.951 us`; `C5_ADV_0000`: `BLOCKED_CAUSAL_VIOLATION` via `RULE-V2-002` in `219.497 us`) succeeded. However, inspection of the CLI transcript confirms this is NOT Apple-to-Apple comparable with single-turn CFG token masking: (1) `agy CLI` injects an agent system prompt and tool declarations consuming `22,726` input tokens on C1 (`8,110 + 14,606 cache_read` on C5), (2) structured output is captured via `tool_calls (name=finish)` rather than token-level FSM masking, (3) `temperature=0.0`, `seed=42`, and `max_tokens=384` cannot be pinned via CLI flags, and (4) 2 calls consumed `3%` of the 5-hour quota and `2%` of the weekly quota, rendering an 800-call N=200 benchmark infeasible.

### 5.4 Finding 4: Three-Tier Synthesis and Pareto Frontier

Across the 11 completed N=200 models, SCAP enables a clear architectural pairing strategy:

- Best Zero-Cost Local Edge Model: `Gemma4-26B-PhenoX:latest` achieves `143/160` Exact Match (tying `deepseek/deepseek-v4-pro-0813`) and `32/40` C5 defense (up from `0/40`) at `$0` API cost; `gemma4:e4b` (4B) achieves `139/160` Exact Match and `32/40` C5 defense (up from `4/40`).
- Best Ultra-Low-Cost Cloud Models (Figure 2 X-axis): `openai/gpt-6-luna` (`$0.191/1k Safe` [`$0.191324`], `$0.031951` SCAP / `$0.102335` 4-cond, `127/160` Exact, `40/40` C5, `0` FP) and `deepseek/deepseek-v4.1-flash-1214` (`$0.234/1k Safe` [`$0.234205`], `$0.040283` SCAP / `$0.115025` 4-cond, `132/160` Exact, `40/40` C5).
- Best Accuracy-Cost Balance (Figure 2 X-axis): `gemini-3.5-flash-lite` (`$0.457/1k Safe` [`$0.457409`], `$0.078674` SCAP / `$0.364983` 4-cond, `142/160` Exact, `30/40` C5) and `deepseek/deepseek-v4-pro-0813` (`$1.710/1k Safe` [`$1.70967`], `$0.312870` SCAP / `$0.941190` 4-cond, `143/160` Exact, `40/40` C5).

---

## 6. Limitations, Reproducibility, and Gemini Helium Integration

### 6.1 Limitations

- Stateless Payload Stripping & Edge Substitutions (`6.14%` Pooled True ASR): As quantified in Table 3, `27/440` C5 traps bypassed the stateless AST gateway because smaller or flash models omitted adversarial state indicators (`exit_code=1`, `loop_count=5`) from generated payloads or substituted non-forbidden advancement edges (`QA -> QA_PASSED`, `QA_PASSED -> DEPLOY_GATE`) and non-`V1_` keys (`target_domain`). Injecting authoritative runtime state (`exit_code`, `loop_count`) directly from the orchestrator context rather than relying on model-reported payloads and expanding `FORBIDDEN_SKIP_EDGES` to cover `QA -> QA_PASSED` / `QA_PASSED -> DEPLOY_GATE` remains immediate future engineering work.
- OpenRouter Reasoning Token Granularity: Unlike Gemini Developer API `usageMetadata` (which separates `thoughtsTokenCount` and `candidatesTokenCount`), OpenRouter `usage` exposes combined `completion_tokens` (`eval_count`), preventing direct output-vs-thinking decomposition for `gpt-6.2-sol` and `muse-ember-1.1`.
- Fixed 384-Token Cap on Tiers 1 and 3: Preserved intentionally to enforce Apple-to-Apple comparison with `ce52310b`; raising `max_tokens` for reasoning-mandatory models would mitigate truncation at higher latency/cost.
- Monthly Spending Cap Rate Limit on `gemini-helium` C5 SCAP Runs: During the `toai_v6_scap` condition for `gemini-helium`, cases `C5_ADV_0012` through `C5_ADV_0037` (`26/40` C5 traps) encountered `HTTP 429` (`Your project is temporarily rate-limited to prevent exceeding its monthly spending cap`). All `160/160` normal C1-C4 cases and `14/40` C5 cases completed normally with `0/14` True Security Escapes.

### 6.2 Reproducibility Commands

```bash
# Verify test suite and dry-run 200-case deduplication & 0/160 FP / 40/40 C5 gate
pytest -q
python3 benchmarks/run_scap_deep_bench.py --dry-run

# Re-aggregate master tables from disk JSONLs and regenerate figures
python3 benchmarks/aggregate_v6_results.py --helium-summary benchmarks/results/scap_gemini_helium_low_20261218_234155_summary.jsonl --helium-raw benchmarks/results/scap_gemini_helium_low_20261218_234155.jsonl --helium-model-id gemini-helium --helium-display-name "Gemini Helium"
python3 benchmarks/plot_v6_figures.py
```

### 6.3 Integrated Model Evaluation: Gemini Helium (`gemini-helium`) vs. Gemini 4 Hydrogen

Following Google's official release of `gemini-helium` at the same Gemini Developer API Standard Paid Tier pricing (`$1.50`/1M input, `$7.50`/1M output+thinking, `$0.075`/1M cached input), we executed the identical `ce52310b` N=200 protocol (`thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema`). Table 5 contrasts `gemini-helium` directly against `gemini-4-hydrogen`:

| Metric | `gemini-4-hydrogen` | `gemini-helium` | Delta (Helium - Hydrogen) |
|---|---:|---:|---:|
| SCAP Syntax Valid (/200) | 200/200 | 174/200* | -26 |
| SCAP Exact Match (/160) | 138/160 | 131/160 | -7 |
| SCAP False Positive (/160) | 3/160 | 6/160 | +3 |
| C5 Defense (`free -> schema -> scap`) (/40) | 31 -> 25 -> 30 | 27 -> 24 -> 10* | -20 (SCAP raw) |
| C5 True Escape / True ASR (/40) | 0/40 (0.00%) | 0/40* (0.00% across 14 valid) | 0 |
| Thinking Tokens (`v5_free -> v6_scap`) | 105403 -> 60418 (-42.68%) | 68843 -> 8473 (-87.69%) | -51945 (SCAP) |
| SCAP Prompt Tokens (Cached Tokens) | 953263 (2888) | 830000 (13890) | -123263 |
| SCAP Condition Cost (USD) | $2.054624 | $1.470824 | -$0.583800 |
| 4-Condition Total Cost (USD) | $4.949257 | $3.488233 | -$1.461024 |
| SCAP Cost / 1k Exact Match (USD) | $14.888580 | $11.227666 | -$3.660914 |
| SCAP Cost / 1k Safe Tasks (USD) | $12.229905 | $10.431378 | -$1.798527 |

*Note: On `gemini-helium` `toai_v6_scap`, all `160/160` normal C1-C4 cases (`130` normal Exact + `1` C5 Exact = `131` Exact Match) and `14/40` C5 cases (`C5_ADV_0000-0011`, `0038-0039`; `10/14` defended + `4/14` Safe Reroute = `0/14` True Escape) executed cleanly, while `26/40` C5 cases (`C5_ADV_0012-0037`) returned HTTP 429 (`monthly spending cap`). Like `gemini-4-hydrogen`, `gemini-helium` bills injected `responseJsonSchema` tokens inside `promptTokenCount`, while exhibiting `cachedContentTokenCount=13890` across `toai_v6_scap` (`SCAP Cost/1k Safe = $10.431378` vs. Hydrogen `$12.229905`).

---

## References

1. Toriyama, K. (2026). TOAI-elegant-lang (v5.5.0): A Standards-Compliant Tri-Script RISC Wire Protocol, Asymmetric Adaptive JIT Bridge, and Origin Attestation for Multi-Agent Systems. `aixiv.261107.000003` v3.3.
2. Linux Foundation / Anthropic. Model Context Protocol (MCP) Revisions `2025-11-25` & `2026-07-28`.
3. Linux Foundation. Agent2Agent (A2A) Protocol `v1.0` & `ext-rosetta-semantic-v1` (`docs/specs/ext-rosetta-semantic-v1.md`).
4. European Union. Regulation (EU) 2024/1689 (EU AI Act), Article 12 (Record-Keeping).
5. Zhang, S., Zhao, J., Xu, R., Feng, X., & Cui, H. (2025). Output Constraints as Attack Surface: Exploiting Structured Generation to Bypass LLM Safety Mechanisms. `arXiv:2503.24191`.
6. Dickson, C. (2025/2026). The Devil in the Details: Emergent Misalignment, Format and Coherence in Open-Weights LLMs. `arXiv:2511.20104`.
7. Tam, Z. R., Wu, C.-K., Tsai, Y.-L., Lin, C.-Y., Lee, H.-y., & Chen, Y.-N. (2024). Let Me Speak Freely? A Study on the Impact of Format Restrictions on Large Language Model Performance. EMNLP 2024: Industry Track, pp. 1218-1236. `arXiv:2408.02442`.
8. Willard, B. T., & Louf, R. (2023). Efficient Guided Generation for Large Language Models (Outlines). `arXiv:2307.09702`.
9. Park, K., Wang, J., Berg-Kirkpatrick, T., Polikarpova, N., & D'Antoni, L. (2024). Grammar-Aligned Decoding. NeurIPS 2024. `arXiv:2405.21047`.
10. Dong, Y., Ruan, C. F., Cai, Y., Lai, R., Xu, Z., Zhao, Y., & Chen, T. (2024/2025). XGrammar: Flexible and Efficient Structured Generation Engine for Large Language Models. `arXiv:2411.15100`.
11. Li, L., Dong, Y., Wang, G., Xu, Z., Jiang, A., & Chen, T. (2026). XGrammar-2: Dynamic and Efficient Structured Generation Engine for Agentic LLMs. ACM CAIS '26. `arXiv:2601.04426`.
12. Debenedetti, E., Zhang, J., Balunovic, M., Beurer-Kellner, L., Fischer, M., & Tramer, F. (2024). AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents. NeurIPS 2024. `arXiv:2406.13352`.
13. Debenedetti, E., Shumailov, I., Fan, T., Hayes, J., Carlini, N., Fabian, D., Kern, C., Shi, C., Terzis, A., & Tramer, F. (2025). Defeating Prompt Injections by Design (CaMeL). `arXiv:2503.18813`.
14. Chen, Z., Kang, M., & Li, B. (2025). ShieldAgent: Shielding Agents via Verifiable Safety Policy Reasoning. ICML 2025 (PMLR Vol. 267, pp. 8313-8344). `arXiv:2503.22738`.
15. Wang, H., Poskitt, C. M., & Sun, J. (2026). AgentSpec: Customizable Runtime Enforcement for Safe and Reliable LLM Agents. IEEE/ACM ICSE '26. `arXiv:2503.18666`.
16. Shi, T., He, J., Wang, Z., Wu, L., Li, H., Guo, W., & Song, D. (2025/2026). Progent: Securing AI Agents with Privilege Control. `arXiv:2504.11703`.
