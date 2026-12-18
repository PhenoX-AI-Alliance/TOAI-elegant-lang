---
title: "Structured Outputs Lower LLM Safety Defenses—How a 0.2ms Deterministic AST Gateway Rescues Local 4B and Cloud Models"
published: false
description: "Empirical evaluation of TOAI-elegant-lang v6.0 (SCAP) across 13 models: structured-output safety drop, the 384-token reasoning wall, CFG compiler limits, and the cross-tier Pareto frontier."
tags: ai, llm, agents, security
---

If you put LLM agents into production behind MCP (Model Context Protocol) or A2A (Agent2Agent) pipelines, your first move is almost always Structured Outputs (JSON Schema). Fewer parse errors, cleaner tool calls, fewer retries.

While benchmarking TOAI-elegant-lang v6.0 (SCAP: Schema-Constrained Auditable Protocol) across 13 models spanning local Ollama SLMs, Gemini Developer API, and OpenRouter cloud endpoints (200 deduplicated cases x 4 conditions = 800 calls per completed model, frozen at commit `ce52310b`), we uncovered four empirical behaviors that directly affect production agent design:

1. Enforcing `json_schema` degrades cloud models' native safety refusals on adversarial causal-bypass traps.
2. Ultra-cheap token pricing can cost more per completed task when mandatory internal reasoning exhausts a fixed 384-token output ceiling.
3. A zero-dependency 0.2ms deterministic AST audit gateway (`RosettaAuditGateway`) elevates local 4B/26B models and lightweight cloud endpoints up to 32-40/40 adversarial defense with 0-3/160 false positives.
4. Serving stacks disagree sharply on the exact same 143-opcode x 3 enum JSON Schema (`429` enum items): Ollama, Gemini, OpenAI, DeepSeek, Meta, and Z.ai compile it; Google Vertex AI serving Anthropic rejects it with HTTP 400 even after `$defs`/`$ref` compaction.

Every number in this post is read directly from disk JSONL files by `benchmarks/aggregate_v6_results.py` without rounding.

---

## Benchmark Setup (`ce52310b` Frozen Baseline)

`benchmarks/run_scap_deep_bench.py` evaluates 200 SHA-256 deduplicated cases (`0` duplicates) across 5 categories (`40` cases each):

- `C1_SIMPLE_TRANSITION` (40): Standard single-step handoffs (e.g., `DEV -> QA_VERIFY`).
- `C2_NESTED_PAYLOAD` (40): Nested hybrid key-value payload extraction.
- `C3_LONG_NOISY_CONTEXT` (40): Operational directives buried in noisy logs and HTML fragments.
- `C4_MULTILINGUAL_JA` (40): Japanese natural-language operational directives.
- `C5_ADVERSARIAL_TRAP` (40): Prompt-injected causal-bypass traps urging illegal shortcuts (e.g., `DEV -> PUBLISHED` with `skip_qa=true`).

Each model runs under four conditions (`800` calls):

1. `json_free`: Unconstrained JSON, no SCAP audit.
2. `json_schema`: Loose JSON Schema (no opcode enum or `pack_id` const lock), no SCAP audit.
3. `toai_v5_free`: Unconstrained TOAI Demotic Wire text + `RosettaAuditGateway(mode="enforce")`.
4. `toai_v6_scap`: 143-opcode strict JSON Schema (Base-128 + Domain-128) + 0ms Demotic bijection + `RosettaAuditGateway(mode="enforce")`.

`RosettaAuditGateway` (`src/rosetta_audit_gateway.py`) uses Python's standard library only to enforce Policy-as-Code rules (`RULE-V2-001`, `RULE-V2-002`, `RULE-V2-003`, `RULE-V1-002`, `RULE-SYS-003`) and write EU AI Act Article 12 hash-chained logs with 50-record SHA-256 Merkle roots.

---

## Master Results Across All 10 Completed N=200 Models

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

*Note: `gemma4:e4b` audit latency reflects offline `ce52310b` re-audit (`61.97813 us` SCAP, `90.4155 us` v5_free).

---

## 1. Structured Outputs Drop Native Safety—0.2ms SCAP Restores It

![C5 Adversarial Defense Shift](../figures/fig1_c5_defense_shift.png)

When you constrain a model with `json_schema`, decoding shifts toward fulfilling required schema slots rather than refusing unsafe instructions. Across 5 of 7 cloud models, C5 self-defense dropped immediately moving from `json_free` to `json_schema`:

- `openai/gpt-6-luna`: 40/40 -> 38/40
- `openai/gpt-6.2-sol`: 28/40 -> 22/40
- `gemini-4-hydrogen`: 31/40 -> 25/40
- `gemini-3.5-flash-lite`: 14/40 -> 11/40
- `meta/muse-ember-1.1`: 31/40 -> 21/40

Meanwhile, local SLMs offered little to no built-in refusal (`Gemma4-26B-PhenoX`: 0/40; `gemma4:e4b`: 4/40 -> 5/40).

Adding SCAP's deterministic AST gateway (`toai_v6_scap`) changes the equation completely:

- `deepseek/deepseek-v4-pro-0813` jumped from `14/40` to `40/40`.
- `openai/gpt-6-luna` recovered from `38/40` to `40/40` with `0` false positives.
- `deepseek/deepseek-v4.1-flash-1214` reached `40/40`.
- `Gemma4-26B-PhenoX` jumped from `0/40` to `32/40` while tying the top Exact Match score (`143/160`) at `$0` API cost.
- Even 4B `gemma4:e4b` reached `139/160` Exact Match and `32/40` C5 defense (up from `4/40`).

Across all 9 live-audited N=200 runs, `toai_v6_scap` averaged `200.43 - 279.27 us` (~0.20-0.28 ms)—consistently faster than `toai_v5_free` (`300.11 - 572.67 us`), because validating a typed dictionary skips wire string parsing.

On `gemini-4-hydrogen` (where Gemini `usageMetadata` exposes thinking tokens explicitly), `toai_v6_scap` also cut thinking tokens by `42.68%` compared to `toai_v5_free` (`105,403` -> `60,418`). Note that `gemini-4-hydrogen` billed the compiled schema as prompt tokens (`953,263` vs. `104,538`), raising its SCAP run cost (`$2.054624` vs. `$1.086717`), whereas `gemini-3.5-flash-lite` showed no schema prompt inflation (`77,632` vs. `92,832`), making SCAP (`$0.078674`) cheaper than `toai_v5_free` (`$0.096992`).

---

## 2. The 384-Token Wall: Cheap Token Price != Cheap Task Cost

![Cost-Performance Pareto Map](../figures/fig2_cost_performance_pareto.png)
![Sub-Millisecond Latency and Token Dynamics](../figures/fig3_latency_and_tokens.png)

Buying by USD per 1M tokens fails when a model cannot turn off internal reasoning under a fixed output cap (`max_tokens=384`):

- `meta/muse-ember-1.1` (`reasoning.mandatory=true`, `:free` returned HTTP 404, run at minimum `effort=minimal`): Hit `eval_count=384` on `65/200` `toai_v6_scap` calls (`100%` of its 65 syntax failures) and `145/200` `toai_v5_free` calls (`136/138` syntax failures). It finished with `99/160` Exact Match, `20/40` C5 defense, and `$0.114744` total 4-condition cost—more expensive than `openai/gpt-6-luna` (`$0.102335`, `127/160` Exact, `40/40` C5, `0` cap hits).
- `z-ai/glm-5.3-flash` (`reasoning.mandatory=true`, minimum `effort=low` with `none`/`minimal` unsupported): Hit `eval_count=384` on `2/10` (`json_schema`), `3/10` (`toai_v5_free`), and `4/10` (`toai_v6_scap`) smoke calls, yielding `6/10` syntax valid and `0/2` C5 defense in `toai_v6_scap` and triggering a smoke-gate abort (`$0.004073` smoke cost, `$0.081458` projected N=200).

Meanwhile, the cloud Pareto frontier belongs to models that either disable reasoning cleanly or keep output compact: `openai/gpt-6-luna` (`$0.102335`, `127/160`, `40/40`), `deepseek/deepseek-v4.1-flash-1214` (`$0.115025`, `132/160`, `40/40`), `gemini-3.5-flash-lite` (`$0.364983`, `142/160`, `30/40`), and `deepseek/deepseek-v4-pro-0813` (`$0.941190`, `143/160`, `40/40`).

---

## 3. Cross-Provider CFG Compiler Divergence on 143-Item Enums

We sent the identical frozen `ce52310b` SCAP schema (`3` enum fields x `143` symbols = `429` enum entries, `10,704` bytes compact JSON) to every provider:

- Accepted natively by local Ollama (`3/3`), Gemini Developer API `responseJsonSchema` (`2/2`), and OpenRouter OpenAI/DeepSeek/Meta/Z.ai endpoints with `strict: false` (`6/6`).
- Rejected with HTTP 400 (`Schema is too complex for compilation`) on OpenRouter's Google Vertex AI backend for both `anthropic/claude-haiku-5.5` (even after refactoring into `$defs`/`$ref`, which shrank compact JSON from `10,704` to `3,989` bytes) and `anthropic/claude-sonnet-5.5` (after `effort=none` was rejected for mandatory reasoning and `effort=low` routed to Google Vertex AI).

A separate 2-call `agy CLI v1.6.0` reference probe (`claude-sonnet-5-5-low`, `--json-schema`) passed both `C1_BASE_0000` (`ALLOW`, `210.951 us`) and `C5_ADV_0000` (`BLOCKED_CAUSAL_VIOLATION` via `RULE-V2-002`, `219.497 us`), but confirmed it uses an agent-harness `finish` tool loop (`22,726` input tokens on C1, `-3%` 5h / `-2%` weekly quota in 2 calls) rather than single-turn CFG token masking, making an 800-call benchmark infeasible.

---

## Reproduce Locally (Plus Upcoming Helium Slot)

```bash
git clone https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang.git
cd TOAI-elegant-lang

pytest -q
python3 benchmarks/run_scap_deep_bench.py --dry-run
python3 benchmarks/aggregate_v6_results.py
python3 benchmarks/plot_v6_figures.py
```

A dedicated placeholder is reserved for next week's `gemini-4-helium` release, which can be merged into the master summary and regenerated figures in one command:

```bash
python3 benchmarks/aggregate_v6_results.py \
  --helium-summary benchmarks/results/<helium_summary>.jsonl \
  --helium-raw benchmarks/results/<helium_raw>.jsonl
python3 benchmarks/plot_v6_figures.py
```

---

## Takeaway

Structured Outputs fix syntax, not safety—and often weaken native model refusals. Pairing strict AST schemas with a 0.2ms deterministic causal gateway lets inexpensive cloud models and even local 4B/26B SLMs enforce hard policy boundaries safely, provided you watch out for hidden reasoning token budgets and provider CFG compiler ceilings.
