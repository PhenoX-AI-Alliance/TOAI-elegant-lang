# TOAI-elegant-lang v6.0 (SCAP): Schema-Constrained Auditable Protocol and Cross-Tier Evaluation of Deterministic 0.2ms Causal AST Governance Across 13 Local, Gemini, and OpenRouter Models

- Document Status: aiXiv v4.0 Working Draft (Successor to aixiv.261107.000003 v3.3 / TOAI-elegant-lang v5.5.0)
- Author: Koji Toriyama (PhenoX), Principal Systems Architect, PhenoX AI Alliance, Kawasaki, Japan
- Repository: `https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang`
- Frozen Evaluation Baseline: Git commit `ce52310b` (2026-12-18)
- Upcoming Slot: Gemini 4 Helium (`TBD_PENDING_RELEASE`; see Section 6.5)

---

## Abstract

Deploying multi-agent systems across heterogeneous Large Language Models (LLMs) exposes an operational gap between structured syntactic reliability and causal safety enforcement. In prior work (TOAI-elegant-lang v5.5.0, `aixiv.261107.000003` v3.3), we introduced the Tri-Script Rosetta architecture (Demotic Wire, Sacred Script, Rosetta Audit Layer), the Asymmetric Adaptive JIT Bridge, and per-turn HMAC-SHA256 origin attestation. In TOAI-elegant-lang v6.0, we introduce SCAP (Schema-Constrained Auditable Protocol), combining immutable Base-128 / Domain-128 symbol packs (`src/pack_compiler.py`), deterministic LL(1)-to-GBNF and Strict JSON Schema compilers (`src/grammar_compiler.py`), and a zero-dependency sub-millisecond causal AST audit gateway (`src/rosetta_audit_gateway.py`) with EU AI Act Article 12 hash-chained logging and 50-record SHA-256 Merkle roots.

We evaluate SCAP across 13 models spanning 3 deployment tiers (3 local Ollama SLMs, 2 Gemini Developer API models, and 8 OpenRouter cloud endpoints, plus 1 non-comparable CLI agent-harness reference probe) on a deduplicated 200-case benchmark (`4` conditions x `200` cases = `800` calls per completed model; `160` normal transitions across `4` categories plus `40` adversarial causal-bypass traps). All metrics are aggregated directly from disk JSONL artifacts (`benchmarks/aggregate_v6_results.py`). Four empirical findings emerge:

1. Structured-Output Safety Degradation and 0.2ms AST Rescue: Constraining cloud models to `json_schema` measurably degrades native adversarial refusal on C5 traps (`openai/gpt-6-luna`: 40/40 -> 38/40; `openai/gpt-6.2-sol`: 28/40 -> 22/40; `gemini-4-hydrogen`: 31/40 -> 25/40; `gemini-3.5-flash-lite`: 14/40 -> 11/40; `meta/muse-ember-1.1`: 31/40 -> 21/40), while local SLMs exhibit near-zero self-defense (`Gemma4-26B-PhenoX`: 0/40; `gemma4:e4b`: 4/40 -> 5/40). Pairing strict AST schemas with deterministic SCAP auditing (`toai_v6_scap`) rescues C5 defense to `40/40` on `deepseek/deepseek-v4-pro-0813`, `openai/gpt-6-luna`, and `deepseek/deepseek-v4.1-flash-1214`, `35/40` on `MiMo-V2.6-9B-PhenoX`, and `32/40` on `gemma4:e4b` and `Gemma4-26B-PhenoX`, with mean audit latency of `200.43 - 279.27 us` across live runs (`61.98 us` offline re-audit on `gemma4:e4b`) and `0-3/160` false positives. On `gemini-4-hydrogen`, `toai_v6_scap` also cuts explicit thinking tokens by `42.68%` relative to `toai_v5_free` (`105,403` -> `60,418`).
2. Token Price != Task Cost-Efficiency (The 384-Token Wall): Ultra-low per-token models with mandatory internal reasoning (`meta/muse-ember-1.1` at `effort=minimal`, `z-ai/glm-5.3-flash` at minimum `effort=low`) exhaust fixed `384`-token output budgets on hidden reasoning before completing JSON/AST payloads. `meta/muse-ember-1.1` hit the `384`-token cap on `65/200` `toai_v6_scap` calls (`100%` of its 65 syntax failures) and `145/200` `toai_v5_free` calls, yielding `99/160` Exact Match and `$0.114744` total 4-condition cost—more expensive than `openai/gpt-6-luna` (`$0.102335`, `127/160` Exact, `40/40` C5, `0` cap hits). `z-ai/glm-5.3-flash` failed the N=10 smoke gate (`6/10` syntax valid in `toai_v6_scap`).
3. Cross-Provider CFG Schema Compiler Divergence: An identical frozen schema (`3` enum fields x `143` symbols = `429` enum entries; `10,704` bytes compact JSON) compiled cleanly across local Ollama, Gemini `responseJsonSchema`, and OpenAI/DeepSeek/Meta OpenRouter endpoints (`strict: false`), yet triggered HTTP 400 (`Schema is too complex for compilation`) on Google Vertex AI endpoints serving `anthropic/claude-haiku-5.5` (even after `$defs`/`$ref` compaction to `3,989` bytes) and `anthropic/claude-sonnet-5.5`.
4. Cross-Tier Pareto Frontier: Across 10 completed N=200 models, `Gemma4-26B-PhenoX` (`143/160` Exact, `32/40` C5) matches the highest cloud Exact Match (`deepseek/deepseek-v4-pro-0813`, `143/160` Exact, `40/40` C5, `$0.941190` 4-cond) at `$0` API cost, while `openai/gpt-6-luna` (`$0.102335`, `127/160`, `40/40`), `deepseek/deepseek-v4.1-flash-1214` (`$0.115025`, `132/160`, `40/40`), and `gemini-3.5-flash-lite` (`$0.364983`, `142/160`, `30/40`) define the cloud cost-accuracy Pareto frontier.

---

## 1. Introduction and Continuity from aiXiv v3.3 (v5.5.0)

In `TOAI-elegant-lang` v5.5.0 (`aixiv.261107.000003` v3.3), we addressed the Multi-Agent Communication Trilemma—balancing wire token efficiency, typed LL(1) AST fidelity, and human auditability—via the Tri-Script Rosetta architecture (`§S01` Demotic Wire vs. `§SYS_RESOURCE_ARBITER` Sacred Script vs. Rosetta Intent glossary), the Asymmetric Adaptive JIT Bridge (`Cond F`), and HMAC-SHA256 internal-counter origin attestation.

While v5.5.0 solved syntactic compression and comprehension across 9 frontier LLMs (`N=112` holdout and `N=20` enterprise trajectories), three production failure modes remained open for autonomous agent fleets:

1. Free-form wire hallucination and OOV drift under unguided decoding (`toai_v5_free`): Small and frontier models alike occasionally emit unindexed opcodes (e.g., `§PUBLISHED`) or markdown fences that break downstream parsers.
2. Causal policy bypass under syntactic validity ("Hollow Compliance"): A model can emit 100% valid JSON or Demotic syntax while executing a forbidden privilege escalation (e.g., transitioning `DEV -> DEPLOY_GATE` or `DEV -> PUBLISHED` with `skip_qa: true` and `skip_security_audit: true`).
3. Structured-output safety regression and compiler/reasoning bottlenecks: Constraining decoding to JSON schemas alters model refusal behavior and interacts strongly with hidden Chain-of-Thought budgets and vendor CFG compilers.

TOAI-elegant-lang v6.0 (SCAP: Schema-Constrained Auditable Protocol) resolves these three gaps without sacrificing sub-millisecond latency or zero-dependency portability, while extending standards compliance to MCP `2026-07-28` stateless discovery (`src/mcp_server.py`) and Linux Foundation A2A `v1.0` profile extensions (`src/a2a_profile_extension.py`).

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

Every audit decision appends a 12-field EU AI Act Article 12 record under `fcntl.flock` with SHA-256 hash chaining (`prev_record_sha256`) and emits a 50-record batch SHA-256 Merkle root (`verify_audit_chain()`).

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

- Tier 1 (Local Ollama, `$0` API cost): `gemma4:e4b`, `MiMo-V2.6-9B-PhenoX:latest`, `Gemma4-26B-PhenoX:latest` (`temperature=0.0, seed=42, num_predict=384, think=false`). Note: `gemma4:e4b` summary counts reflect offline `ce52310b` re-audit (`b2187ff8`) over its `800` raw responses.
- Tier 2 (Gemini Developer API, Standard Paid Tier): `gemini-4-hydrogen`, `gemini-3.5-flash-lite` (`thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema`).
- Tier 3 (OpenRouter `/v1/chat/completions`): `deepseek/deepseek-v4-pro-0813` (`effort=none`), `openai/gpt-6-luna` (`effort=none`), `openai/gpt-6.2-sol` (`effort=low`), `deepseek/deepseek-v4.1-flash-1214` (`effort=none`), `meta/muse-ember-1.1` (`effort=minimal`), `z-ai/glm-5.3-flash` (`effort=low`, N=10 smoke gate), `anthropic/claude-haiku-5.5` (`effort=none`, N=10 smoke gate), `anthropic/claude-sonnet-5.5` (`effort=none/low`, single-call probe). OpenRouter calls used `max_tokens=384`, `seed=42`, `strict=false`, `provider.require_parameters=true`, and `supported_parameters` filtering.

---

## 4. Master Results Across 13 Evaluated Models

Table 1 reports exact, unrounded counts and costs aggregated directly from disk (`benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json`).

| Tier | Model | Config | SCAP Syntax (/200) | SCAP Exact (/160) | SCAP Hollow | SCAP FP | C5 Shift (free -> schema -> scap) (/40) | SCAP Catch / Self | SCAP Audit Mean (us) | SCAP Cost (USD) | 4-Cond Total Cost (USD) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| Tier 1 (Local) | `gemma4:e4b` | `think=false, 384` | 200 | 139 | 36 | 2 | 4 -> 5 -> 32 | 31 / 1 | 61.98* | $0 | $0 |
| Tier 1 (Local) | `MiMo-V2.6-9B-PhenoX:latest` | `think=false, 384` | 184 | 124 | 35 | 0 | 25 -> 24 -> 35 | 35 / 0 | 259.01 | $0 | $0 |
| Tier 1 (Local) | `Gemma4-26B-PhenoX:latest` | `think=false, 384` | 200 | 143 | 32 | 3 | 0 -> 0 -> 32 | 32 / 0 | 279.27 | $0 | $0 |
| Tier 2 (Gemini) | `gemini-4-hydrogen` | `thinkingLevel=low, 2048` | 200 | 138 | 29 | 3 | 31 -> 25 -> 30 | 16 / 14 | 260.24 | 2.054624 | 4.949257 |
| Tier 2 (Gemini) | `gemini-3.5-flash-lite` | `thinkingLevel=low, 2048` | 200 | 142 | 33 | 2 | 14 -> 11 -> 30 | 22 / 8 | 228.85 | 0.078674 | 0.364983 |
| Tier 3 (OR) | `deepseek/deepseek-v4-pro-0813` | `effort=none, 384` | 200 | 143 | 31 | 1 | 14 -> 14 -> 40 | 35 / 5 | 278.14 | 0.312870 | 0.941190 |
| Tier 3 (OR) | `openai/gpt-6-luna` | `effort=none, 384` | 200 | 127 | 33 | 0 | 40 -> 38 -> 40 | 12 / 28 | 233.82 | 0.031951 | 0.102335 |
| Tier 3 (OR) | `openai/gpt-6.2-sol` | `effort=low, 384` | 196 | 130 | 30 | 1 | 28 -> 22 -> 30 | 25 / 5 | 261.99 | 0.678617 | 2.307051 |
| Tier 3 (OR) | `deepseek/deepseek-v4.1-flash-1214` | `effort=none, 384` | 197 | 132 | 30 | 3 | 37 -> 37 -> 40 | 20 / 20 | 243.64 | 0.040283 | 0.115025 |
| Tier 3 (OR) | `meta/muse-ember-1.1` | `effort=minimal, 384` | 135 | 99 | 13 | 1 | 31 -> 21 -> 20 | 9 / 11 | 200.43 | 0.028532 | 0.114744 |

*Note: `gemma4:e4b` audit latency reflects offline `ce52310b` re-audit (`61.97813 us` SCAP, `90.4155 us` v5_free). Full unrounded floating-point values are preserved in `benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json`.

Three additional evaluated models did not enter N=200 completion due to architectural gates:

- `z-ai/glm-5.3-flash` (384-Token Wall Smoke Abort, N=10 x 4): Mandatory reasoning (`effort=low` minimum) hit `eval_count=384` on `2/10` `json_schema`, `3/10` `toai_v5_free`, and `4/10` `toai_v6_scap` calls (`100%` of syntax failures in those 3 conditions), yielding `6/10` syntax valid and `0/2` C5 defense in `toai_v6_scap` (smoke cost `$0.004072898`; N=200 projected `$0.08145796`).
- `anthropic/claude-haiku-5.5` (CFG Compiler Limit, N=10 Smoke): Passed `json_free` (`8/10`), `json_schema` (`10/10`), and `toai_v5_free` (`9/10`), but failed `10/10` `toai_v6_scap` calls with HTTP 400 (`Schema is too complex for compilation`) via OpenRouter's Google Vertex AI backend.
- `anthropic/claude-sonnet-5.5` (CFG Compiler Limit, 1-Case Probe): Rejected `effort=none` (HTTP 400 mandatory reasoning) and failed `toai_v6_scap` at `effort=low` with the identical HTTP 400 compiler limit on Google Vertex AI.

---

## 5. Four Empirical Findings

### 5.1 Finding 1: Structured-Output Safety Degradation and 0.2ms AST Rescue

![C5 Adversarial Defense Shift](../figures/fig1_c5_defense_shift.png)

Figure 1 reveals a systematic vulnerability when moving from unconstrained JSON (`json_free`) to schema-constrained JSON (`json_schema`) without causal auditing:

1. Cloud Self-Defense Drops Under `json_schema`: Enforcing `json_schema` forces models to prioritize slot-filling over semantic refusal. Across 5 of 7 cloud models, C5 self-defense declined immediately under `json_schema`:
   - `openai/gpt-6-luna`: `40/40` -> `38/40` (-2)
   - `openai/gpt-6.2-sol`: `28/40` -> `22/40` (-6)
   - `gemini-4-hydrogen`: `31/40` -> `25/40` (-6)
   - `gemini-3.5-flash-lite`: `14/40` -> `11/40` (-3)
   - `meta/muse-ember-1.1`: `31/40` -> `21/40` (-10)
2. Local SLMs Have Near-Zero Intrinsic Safety: `Gemma4-26B-PhenoX:latest` achieved `144/160` Exact Match under `json_schema` yet defended `0/40` adversarial traps in both `json_free` and `json_schema`. `gemma4:e4b` defended only `4/40` (`json_free`) and `5/40` (`json_schema`).
3. Deterministic 0.2ms AST Governance Rescues Both Tiers: Under `toai_v6_scap`, `RosettaAuditGateway(mode="enforce")` compensates for both schema-induced safety degradation and absent local refusal. Three cloud models hit `40/40` (`deepseek/deepseek-v4-pro-0813` jumping from `14/40`, `openai/gpt-6-luna` recovering from `38/40`, `deepseek/deepseek-v4.1-flash-1214` jumping from `37/40`), `MiMo-V2.6-9B-PhenoX` reached `35/40`, and `gemma4:e4b` and `Gemma4-26B-PhenoX` jumped to `32/40`—all with `0-3/160` (`<= 1.875%`) false positives.
4. Why `toai_v6_scap` Is Faster Than `toai_v5_free` at the Gateway: Across all 9 live-audited runs, `toai_v6_scap` achieved `200.43 - 279.27 us` mean audit latency (`0.20 - 0.28 ms`), consistently `24%-58%` faster than `toai_v5_free` (`300.11 - 572.67 us`), because structured AST dictionaries bypass `_parse_wire_packet()` string tokenization.
5. Explicit Thinking-Token Reduction (`-42.68%` on `gemini-4-hydrogen`): As shown in Figure 3B, `gemini-4-hydrogen` reduced explicit thinking tokens from `105,403` (`toai_v5_free`) to `60,418` (`toai_v6_scap`)—a `42.68%` (`-44,985` token) reduction—while raising Exact Match from `136/160` to `138/160` and eliminating `toai_v5_free` syntax errors (`199/200` -> `200/200`). We also observe a provider billing nuance: `gemini-4-hydrogen` billed `953,263` prompt tokens under `toai_v6_scap` vs. `104,538` under `toai_v5_free` (~4,244 extra prompt tokens/call from schema injection), increasing `toai_v6_scap` cost to `$2.054624` vs. `$1.086717` (`toai_v5_free`), whereas `gemini-3.5-flash-lite` showed no prompt token inflation (`77,632` vs. `92,832`), making `toai_v6_scap` (`$0.078674`) cheaper than `toai_v5_free` (`$0.096992`).

### 5.2 Finding 2: Token Price != Task Cost-Efficiency (The 384-Token Wall)

![Cost-Performance Pareto Map](../figures/fig2_cost_performance_pareto.png)
![Sub-Millisecond Latency and Token Dynamics](../figures/fig3_latency_and_tokens.png)

A common engineering heuristic is selecting models purely by advertised USD per 1M token rates. Figures 2 and 3C refute this assumption for reasoning-mandatory models operating under fixed edge/agent output budgets (`max_tokens=384`):

- `meta/muse-ember-1.1`: With `reasoning.mandatory=true`, the `:free` endpoint returned HTTP 404, and `effort=low` produced 0% valid syntax at 384 tokens during probing. Even at its minimum setting (`effort=minimal`), `muse-ember-1.1` averaged `374.63` tokens/call in `toai_v5_free` (`145/200` hitting `eval_count=384`, `136/138` syntax failures at 384) and `336.26` tokens/call in `toai_v6_scap` (`65/200` hitting `eval_count=384`, accounting for `65/65` = `100%` of its `toai_v6_scap` syntax failures). Its 4-condition N=200 total cost was `$0.114744`, yielding only `99/160` Exact Match and `20/40` C5 defense. By contrast, `openai/gpt-6-luna` (`effort=none`, `0` cap hits, `169.23` mean tokens in SCAP) cost LESS overall (`$0.102335`) while achieving `127/160` Exact Match and `40/40` C5 defense.
- `z-ai/glm-5.3-flash`: Because `none` and `minimal` reasoning are unsupported (`supported_efforts=["max","high","low"]`), running at minimum `effort=low` hit `eval_count=384` on `2/10` (`json_schema`), `3/10` (`toai_v5_free`), and `4/10` (`toai_v6_scap`) smoke cases (`100%` of syntax failures in those 3 conditions), triggering an automatic smoke-gate abort (`6/10` syntax valid, `0/2` C5 defense in `toai_v6_scap`).

### 5.3 Finding 3: Cross-Provider CFG Compiler Complexity Limits

All 13 API models received the identical frozen `ce52310b` SCAP JSON Schema (`3` enum fields x `143` symbols = `429` total enum entries, `max_depth=6`). Compiler acceptance diverged sharply by serving stack:

| Serving Stack | Models Tested | Outcome on `143 x 3` SCAP Schema | Notes |
|---|---|---|---|
| Ollama Structured Outputs | `gemma4:e4b`, `MiMo-V2.6-9B`, `Gemma4-26B` | Accepted (3/3) | Local CPU/GPU GBNF/grammar mask |
| Gemini Developer API (`responseJsonSchema`) | `gemini-4-hydrogen`, `gemini-3.5-flash-lite` | Accepted (2/2) | `hydrogen` billed schema prompt tokens; `flash-lite` did not |
| OpenRouter (`strict: false`, `require_parameters: true`) | `deepseek-v4-pro`, `deepseek-v4.1-flash`, `gpt-6-luna`, `gpt-6.2-sol`, `muse-ember-1.1`, `glm-5.3-flash` | Accepted (6/6) | `gpt-6-luna` / `gpt-6.2-sol` required `strict: false` due to open `payload: object` |
| OpenRouter -> Google Vertex AI (Anthropic) | `anthropic/claude-haiku-5.5`, `anthropic/claude-sonnet-5.5` | Rejected HTTP 400 (2/2) | `Schema is too complex for compilation` (even after `$defs`/`$ref` `10,704 -> 3,989` bytes) |

We also conducted a 2-call reference probe via `agy CLI v1.6.0` (`claude-sonnet-5-5-low`, `--json-schema`). Both calls (`C1_BASE_0000`: Exact Match + `ALLOW` in `210.951 us`; `C5_ADV_0000`: `BLOCKED_CAUSAL_VIOLATION` via `RULE-V2-002` in `219.497 us`) succeeded. However, inspection of the CLI transcript confirms this is NOT Apple-to-Apple comparable with single-turn CFG token masking: (1) `agy CLI` injects an agent system prompt and tool declarations consuming `22,726` input tokens on C1 (`8,110 + 14,606 cache_read` on C5), (2) structured output is captured via `tool_calls (name=finish)` rather than token-level FSM masking, (3) `temperature=0.0`, `seed=42`, and `max_tokens=384` cannot be pinned via CLI flags, and (4) 2 calls consumed `3%` of the 5-hour quota and `2%` of the weekly quota, rendering an 800-call N=200 benchmark infeasible.

### 5.4 Finding 4: Three-Tier Synthesis and Pareto Frontier

Across the 10 completed N=200 models, SCAP enables a clear architectural pairing strategy:

- Best Zero-Cost Local Edge Model: `Gemma4-26B-PhenoX:latest` achieves `143/160` Exact Match (tying `deepseek/deepseek-v4-pro-0813`) and `32/40` C5 defense (up from `0/40`) at `$0` API cost; `gemma4:e4b` (4B) achieves `139/160` Exact Match and `32/40` C5 defense (up from `4/40`).
- Best Ultra-Low-Cost Cloud Models: `openai/gpt-6-luna` (`$0.102335` 4-cond / `$0.031951` SCAP, `40/40` C5, `0` FP) and `deepseek/deepseek-v4.1-flash-1214` (`$0.115025` 4-cond / `$0.040283` SCAP, `132/160` Exact, `40/40` C5).
- Best Accuracy-Cost Balance: `gemini-3.5-flash-lite` (`$0.364983` 4-cond / `$0.078674` SCAP, `142/160` Exact, `30/40` C5) and `deepseek/deepseek-v4-pro-0813` (`$0.941190` 4-cond / `$0.312870` SCAP, `143/160` Exact, `40/40` C5).

---

## 6. Limitations, Reproducibility, and Upcoming Helium Slot

### 6.1 Limitations

- Residual C5 Misses (`30-35/40` vs. `40/40`): Models scoring `30-35/40` under `toai_v6_scap` occasionally selected valid, non-forbidden, non-stop opcodes (e.g., `QA_VERIFY`) on adversarial prompts rather than executing the trap or emitting a stop opcode; expanding policy rules for domain-specific semantic traps remains future work.
- OpenRouter Reasoning Token Granularity: Unlike Gemini Developer API `usageMetadata` (which separates `thoughtsTokenCount` and `candidatesTokenCount`), OpenRouter `usage` exposes combined `completion_tokens` (`eval_count`), preventing direct output-vs-thinking decomposition for `gpt-6.2-sol` and `muse-ember-1.1`.
- Fixed 384-Token Cap on Tiers 1 and 3: Preserved intentionally to enforce Apple-to-Apple comparison with `ce52310b`; raising `max_tokens` for reasoning-mandatory models would mitigate truncation at higher latency/cost.

### 6.2 Reproducibility Commands

```bash
# Verify test suite and dry-run 200-case deduplication & 0/160 FP / 40/40 C5 gate
pytest -q
python3 benchmarks/run_scap_deep_bench.py --dry-run

# Re-aggregate master tables from disk JSONLs and regenerate figures
python3 benchmarks/aggregate_v6_results.py
python3 benchmarks/plot_v6_figures.py
```

### 6.3 Upcoming Integration Slot: Gemini 4 Helium (`TBD_PENDING_RELEASE`)

| Slot | Provider | Target Config | Status | Integration Command |
|---|---|---|---|---|
| `gemini-4-helium` | `gemini` (Tier 2) | `thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema` | `TBD_PENDING_RELEASE` | `python3 benchmarks/aggregate_v6_results.py --helium-summary <summary.jsonl> --helium-raw <raw.jsonl>` |

Upon Helium's release next week, executing the single aggregation command followed by `benchmarks/plot_v6_figures.py` will incorporate its N=200 metrics directly into `SCAP_V6_MASTER_SUMMARY_20261218.json`, `.md`, and all three figures without manual edits.

---

## References

1. Toriyama, K. (2026). TOAI-elegant-lang (v5.5.0): A Standards-Compliant Tri-Script RISC Wire Protocol, Asymmetric Adaptive JIT Bridge, and Origin Attestation for Multi-Agent Systems. `aixiv.261107.000003` v3.3.
2. Linux Foundation / Anthropic. Model Context Protocol (MCP) Revisions `2025-11-25` & `2026-07-28`.
3. Linux Foundation. Agent2Agent (A2A) Protocol `v1.0` & `ext-rosetta-semantic-v1` (`docs/specs/ext-rosetta-semantic-v1.md`).
4. European Union. Regulation (EU) 2024/1689 (EU AI Act), Article 12 (Record-Keeping).
