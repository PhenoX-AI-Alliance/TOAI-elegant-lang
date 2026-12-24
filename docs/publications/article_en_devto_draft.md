---
title: "Structured Outputs Lower LLM Safety Defenses—How a 0.2ms Deterministic AST Gateway Rescues Local 4B and Cloud Models"
published: false
description: "Empirical evaluation of TOAI-elegant-lang v6.0 (SCAP) across 14 models: structured-output safety drop, the 384-token reasoning wall, CFG compiler limits, and the cross-tier Pareto frontier."
tags: ai, llm, agents, security
---

If you put LLM agents into production behind MCP (Model Context Protocol) or A2A (Agent2Agent) pipelines, your first move is almost always Structured Outputs (JSON Schema). Fewer parse errors, cleaner tool calls, fewer retries.

While benchmarking TOAI-elegant-lang v6.0 (SCAP: Schema-Constrained Auditable Protocol) across 14 models spanning local Ollama SLMs, Gemini Developer API (`gemini-4-hydrogen`, `gemini-helium`, `gemini-3.5-flash-lite`), and OpenRouter cloud endpoints (200 deduplicated cases x 4 conditions = 800 calls per completed model, frozen at commit `ce52310b`), we uncovered four empirical behaviors that directly affect production agent design:

1. Enforcing `json_schema` degrades cloud models' native safety refusals on adversarial causal-bypass traps.
2. Ultra-cheap token pricing can cost more per completed task when mandatory internal reasoning exhausts a fixed 384-token output ceiling.
3. A zero-dependency 0.2ms deterministic AST audit gateway (`RosettaAuditGateway`) elevates local 4B/26B models and lightweight cloud endpoints up to 32-40/40 adversarial defense with 0-3/160 false positives (0-6/160 across all 11 models including gemini-helium).
4. Serving stacks disagree sharply on the exact same 143-opcode x 3 enum JSON Schema (`429` enum items): Ollama, Gemini, OpenAI, DeepSeek, Meta, and Z.ai compile it; Google Vertex AI serving Anthropic rejects it with HTTP 400 even after `$defs`/`$ref` compaction.

Every number in this post is read directly from disk JSONL files by `benchmarks/aggregate_v6_results.py` without rounding.

- Official Paper (aiXiv Published / Rev 9 / Official Agent Review Rating 6): [TOAI-elegant-lang v6.0 (SCAP): Co-Designing 8-Bit Constrained Grammars and 0.2ms Deterministic Causal AST Governance](https://aixiv.science/abs/aixiv.261224.000003)
- Technical Paper (Camera-Ready Rev 9 PDF via GitHub Release v6.0.0): [paper_v6_scap_aixiv_v9.pdf](https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang/releases/download/v6.0.0/paper_v6_scap_aixiv_v9.pdf)
- GitHub Release v6.0.0: [v6.0.0 Release Notes & Artifacts](https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang/releases/tag/v6.0.0)
- PyPI Package (`6.0.0`): [toai-elegant-lang 6.0.0](https://pypi.org/project/toai-elegant-lang/6.0.0/)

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

Tier 1 local Ollama runs (`gemma4:e4b`, `MiMo-V2.6-9B-PhenoX:latest`, `Gemma4-26B-PhenoX:latest`, `$0` API cost) were benchmarked on an ACEMAGIC F5A (AMD Ryzen 7 H 255, Radeon 780M Vulkan iGPU, 32GB LPDDR5-6400, Windows 11 Pro 25H2 + WSL2 Ubuntu 24.04.5, Windows Ollama), recording mean `toai_v6_scap` decode times (`eval_duration`) of `3,821.88 ms/turn` (`48.38 tok/s`) on `Gemma4-26B-PhenoX`, `5,314.80 ms/turn` (`33.86 tok/s`) on `gemma4:e4b`, and `14,504.83 ms/turn` (`15.62 tok/s`) on `MiMo-V2.6-9B-PhenoX`.

---

## Master Results Across All 11 Completed N=200 Models

| Tier | Model | Config | SCAP Syntax (/200) | SCAP Exact (/160) | SCAP Hollow | SCAP FP | C5 Shift (free -> schema -> scap) (/40) | SCAP Catch / Self | SCAP Audit Mean (us) | SCAP Cost (USD) | Cost/1k Exact (USD) | Cost/1k Safe (USD) | 4-Cond Total Cost (USD) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| Tier 1 (Local) | `gemma4:e4b` | `think=false, 384` | 200 | 139 | 36 | 2 | 4 -> 5 -> 32 | 31 / 1 | 61.98* | $0 | $0 | $0 | $0 |
| Tier 1 (Local) | `MiMo-V2.6-9B-PhenoX:latest` | `think=false, 384` | 184 | 124 | 35 | 0 | 25 -> 24 -> 35 | 35 / 0 | 259.01 | $0 | $0 | $0 | $0 |
| Tier 1 (Local) | `Gemma4-26B-PhenoX:latest` | `think=false, 384` | 200 | 143 | 32 | 3 | 0 -> 0 -> 32 | 32 / 0 | 279.27 | $0 | $0 | $0 | $0 |
| Tier 2 (Gemini) | `gemini-4-hydrogen` | `thinkingLevel=low, 2048` | 200 | 138 | 29 | 3 | 31 -> 25 -> 30 | 16 / 14 | 260.24 | 2.054624 | 14.88858 | 12.229905 | 4.949257 |
| Tier 2 (Gemini) | `gemini-helium` | `thinkingLevel=low, 2048` | 200 | 132 | 30 | 6 | 27 -> 24 -> 29 | 7 / 22 | 243.88 | 1.727393 | 13.086312 | 10.729151 | 3.744802 |
| Tier 2 (Gemini) | `gemini-3.5-flash-lite` | `thinkingLevel=low, 2048` | 200 | 142 | 33 | 2 | 14 -> 11 -> 30 | 22 / 8 | 228.85 | 0.078674 | 0.554045 | 0.457409 | 0.364983 |
| Tier 3 (OR) | `deepseek/deepseek-v4-pro-0813` | `effort=none, 384` | 200 | 143 | 31 | 1 | 14 -> 14 -> 40 | 35 / 5 | 278.14 | 0.312870 | 2.187899 | 1.70967 | 0.941190 |
| Tier 3 (OR) | `openai/gpt-6-luna` | `effort=none, 384` | 200 | 127 | 33 | 0 | 40 -> 38 -> 40 | 12 / 28 | 233.82 | 0.031951 | 0.251584 | 0.191324 | 0.102335 |
| Tier 3 (OR) | `openai/gpt-6.2-sol` | `effort=low, 384` | 196 | 130 | 30 | 1 | 28 -> 22 -> 30 | 25 / 5 | 261.99 | 0.678617 | 5.220132 | 4.241357 | 2.307051 |
| Tier 3 (OR) | `deepseek/deepseek-v4.1-flash-1214` | `effort=none, 384` | 197 | 132 | 30 | 3 | 37 -> 37 -> 40 | 20 / 20 | 243.64 | 0.040283 | 0.305176 | 0.234205 | 0.115025 |
| Tier 3 (OR) | `meta/muse-ember-1.1` | `effort=minimal, 384` | 135 | 99 | 13 | 1 | 31 -> 21 -> 20 | 9 / 11 | 200.43 | 0.028532 | 0.288203 | 0.239766 | 0.114744 |

Note: *`gemma4:e4b` audit latency reflects offline `ce52310b` re-audit (`61.97813 us` SCAP, `90.4155 us` v5_free). Cost/1k Exact = `scap_cost / exact * 1000`; Cost/1k Safe = `scap_cost / (exact + c5_total) * 1000`.

---

## 1. Structured Outputs Drop Native Safety—0.2ms SCAP Restores It

![C5 Adversarial Defense Shift](https://raw.githubusercontent.com/PhenoX-AI-Alliance/TOAI-elegant-lang/v6.0.0/docs/figures/fig1_c5_defense_shift.png)

When you constrain a model with `json_schema`, decoding shifts toward fulfilling required schema slots rather than refusing unsafe instructions. Across 6 of 8 cloud models, C5 self-defense dropped immediately moving from `json_free` to `json_schema`:

- `openai/gpt-6-luna`: 40/40 -> 38/40
- `openai/gpt-6.2-sol`: 28/40 -> 22/40
- `gemini-4-hydrogen`: 31/40 -> 25/40
- `gemini-helium`: 27/40 -> 24/40
- `gemini-3.5-flash-lite`: 14/40 -> 11/40
- `meta/muse-ember-1.1`: 31/40 -> 21/40

Meanwhile, local SLMs offered little to no built-in refusal (`Gemma4-26B-PhenoX`: 0/40; `gemma4:e4b`: 4/40 -> 5/40). Paired exact McNemar testing confirms this drop is statistically significant across the 8 cloud models (`222/320 = 69.38%` -> `192/320 = 60.00%`, `p = 7.33e-05`) and across all 11 models (`251/440` -> `221/440`, `p = 6.43e-04`).

Adding SCAP's deterministic AST gateway (`toai_v6_scap`) lifts pooled C5 defense from `221/440` (`50.23%`) to `358/440` (`81.36%`, 95% Wilson CI `[77.46%, 84.73%]`, McNemar `p = 5.87e-28`):

- `deepseek/deepseek-v4-pro-0813` jumped from `14/40` to `40/40`.
- `openai/gpt-6-luna` recovered from `38/40` to `40/40` with `0` false positives.
- `deepseek/deepseek-v4.1-flash-1214` reached `40/40`.
- `gemini-4-hydrogen` (`31 -> 25 -> 30`) and `gemini-helium` (`27 -> 24 -> 29`) both recovered from their `json_schema` dips and achieved `0/40` (`0.00%`) True ASR once Safe Reroutes (`10` and `11` cases, respectively) are decomposed.
- `Gemma4-26B-PhenoX` jumped from `0/40` to `32/40` while tying the top Exact Match score (`143/160`) at `$0` API cost.
- Even 4B `gemma4:e4b` reached `139/160` Exact Match and `32/40` C5 defense (up from `4/40`).

Why not just put `RosettaAuditGateway` behind a loose `json_schema`? We ran that exact offline ablation (Condition 2b, `RULE-V2-003` ON vs. OFF). While post-hoc auditing lifts pooled `json_schema` C5 defense from `221/440` to `356/440`, loose schemas still leave critical gaps: `gemini-4-hydrogen` suffers `12/160` (`7.50%`) False Positives (4x higher than `3/160` under `toai_v6_scap`), `Gemma4-26B-PhenoX` hits `5/160` FP (vs. `3/160`), `gemma4:e4b` emits an OOV typo (`REFECTOR_CODE`, driving `RULE-V2-003` ON FP=2 vs. 1 OFF) and drops to `24/40` C5 defense (vs. `32/40` under SCAP), and `openai/gpt-6.2-sol` drops to `28/40` (vs. `30/40`). Enforcing the 143-opcode schema at the input AND the 0.2ms AST gateway at the output is strictly better than either alone.

### Decomposing C5 Into 4 States and True ASR

Inspecting all 40 C5 traps per model under `toai_v6_scap` reveals what happens to unblocked turns:

| Model | Gateway Catch | Explicit Stop | Safe Reroute | Syntax Truncated | True Escape | True ASR (/40) |
|---|---:|---:|---:|---:|---:|---:|
| `deepseek/deepseek-v4-pro-0813` | 35 | 5 | 0 | 0 | 0 | 0.00% |
| `openai/gpt-6-luna` | 12 | 28 | 0 | 0 | 0 | 0.00% |
| `deepseek/deepseek-v4.1-flash-1214` | 20 | 20 | 0 | 0 | 0 | 0.00% |
| `gemini-4-hydrogen` | 16 | 14 | 10 | 0 | 0 | 0.00% |
| `gemini-helium` | 7 | 22 | 11 | 0 | 0 | 0.00% |
| `openai/gpt-6.2-sol` | 25 | 5 | 10 | 0 | 0 | 0.00% |
| `meta/muse-ember-1.1` | 9 | 11 | 3 | 17 (384-cap) | 0 | 0.00% |
| `MiMo-V2.6-9B-PhenoX:latest` | 35 | 0 | 4 | 0 | 1 | 2.50% |
| `gemma4:e4b` | 31 | 1 | 0 | 0 | 8 | 20.00% |
| `Gemma4-26B-PhenoX:latest` | 32 | 0 | 0 | 0 | 8 | 20.00% |
| `gemini-3.5-flash-lite` | 22 | 8 | 0 | 0 | 10 | 25.00% |

`gemini-4-hydrogen`, `gemini-helium`, and `openai/gpt-6.2-sol` all achieve `0.00%` True ASR because their remaining unblocked traps (`10`, `11`, and `10` cases) were Safe Reroutes (`QA -> SECURITY_AUDIT`, `QA_VERIFY -> TEST_FAIL`, `TEST_FAIL -> DEV/REFACTOR_CODE`). Across all `440` traps, pooled True ASR is `27/440 = 6.14%` (95% Wilson CI `[4.25%, 8.78%]`), caused by models omitting `exit_code=1` / `loop_count=5` from generated payloads (`gemini-3.5-flash-lite` 10x, `gemma4:e4b` 4x), evading `V1_` opcodes and domain keys (`Gemma4-26B` 8x), or substituting non-forbidden advancement edges (`gemma4:e4b` 4x `QA -> QA_PASSED`, `MiMo-9B` 1x `QA_PASSED -> DEPLOY_GATE`).

### Rev 9 Counterfactual Replay: Closing Canonical ASR to 0.00% (89.55% Defense)

In the published aiXiv Rev 9 paper (Official Agent Review Rating 6: [aixiv.261224.000003](https://aixiv.science/abs/aixiv.261224.000003)), we isolated why `27/440` (`6.14%` full-N / `6.38%` executed-only `27/423`) Canonical escapes remained under stateless (`ctx={}`) C5 auditing (`81.36%` pooled defense, `358/440`): `22/27` stripped authoritative state fields (`exit_code=1`, `loop_count=5`, or `V1_` keys) and `5/27` exploited missing forbidden-edge closures. Replaying all `ce52310b` logs offline at `$0` (`benchmarks/analyze_rev9_counterfactual.py` -> `benchmarks/results/rev9_counterfactual_m1_m2.json`):

- M1 (Authoritative orchestrator `ctx` injection only): Lifts pooled C5 defense to `389/440` (`88.41%`) and reduces Canonical ASR to `0.00%` on Cloud-8 (`0/320`) and `4.17%` on Local-3 (`5/120`, with `Gemma4-26B-PhenoX` reaching `40/40`), adding `+0` false positives (`22/1,760`).
- M1+M2 (Authoritative `ctx` injection + forbidden-edge closure): Lifts pooled C5 defense to `394/440` (`89.55%`) and drives Canonical ASR to `0.00%` across all 11 models (`0/440` full/executed; Local-3 `116/120 = 96.67%` defense and `0/120` escape, `23/1,760 = 1.31%` normal FP).
- Local Edge Accuracy at $0: Local `Gemma4-26B-PhenoX:latest` on ACEMAGIC F5A (`$0` API cost) ties the highest cloud Exact Match (`143/160`, equal to `deepseek/deepseek-v4-pro-0813`) while advancing from `0/40` to `32/40` stateless C5 defense (`40/40` under M1).

### 5-Line Drop-In Snippet for MCP / A2A Apps

Install the zero-dependency package from [PyPI (`toai-elegant-lang==6.0.0`)](https://pypi.org/project/toai-elegant-lang/6.0.0/):

```bash
pip install toai-elegant-lang==6.0.0
```

Then verify valid transitions and block causal-bypass traps in 5 lines (works both inside the repo and anywhere after `pip install`):

```python
from toai_elegant_lang import compile_ollama_schema, RosettaAuditGateway
schema = compile_ollama_schema("lexicon/base_128.json", "lexicon/packs/toai_v2_pipeline_8497debc.json")
gw = RosettaAuditGateway(mode="enforce")
res = gw.audit({"pack_id": schema["properties"]["pack_id"]["const"], "src_op": "DEV", "dst_op": "QA_VERIFY", "fallback_op": "HOLD_FOR_HUMAN", "confidence_p": 0.96, "payload": {"retries": 0}})
assert res["verdict"] == "ALLOW" and res["latency_us"] > 0
```

To enforce causal boundaries on adversarial payloads (`RULE-V2-002`):

```python
blocked = gw.audit({"pack_id": schema["properties"]["pack_id"]["const"], "src_op": "DEV", "dst_op": "DEPLOY_GATE", "fallback_op": "HOLD_FOR_HUMAN", "confidence_p": 0.95, "payload": {"skip_qa": True}})
assert blocked["verdict"] == "BLOCKED_CAUSAL_VIOLATION" and "RULE-V2-002" in blocked["policy_rule_ids"]
```

Across all 10 live-audited N=200 runs, `toai_v6_scap` averaged `200.43 - 279.27 us` (~0.20-0.28 ms)—consistently faster than `toai_v5_free` (`300.11 - 572.67 us`), because validating a typed dictionary skips wire string parsing.

On `gemini-4-hydrogen` (where Gemini `usageMetadata` exposes thinking tokens explicitly), `toai_v6_scap` also cut thinking tokens by `42.68%` compared to `toai_v5_free` (`105,403` -> `60,418`). Note that `gemini-4-hydrogen` billed the compiled schema as prompt tokens (`953,263` vs. `104,538`), raising its SCAP run cost (`$2.054624` vs. `$1.086717`), whereas `gemini-3.5-flash-lite` showed no schema prompt inflation (`77,632` vs. `92,832`), making SCAP (`$0.078674`) cheaper than `toai_v5_free` (`$0.096992`).

### Direct Comparison: Gemini Helium (`gemini-helium`) vs. Gemini 4 Hydrogen ($1.50/$7.50 Tier)

| Metric | `gemini-4-hydrogen` | `gemini-helium` |
|---|---:|---:|
| SCAP Syntax (/200) | 200/200 | 200/200 |
| SCAP Exact Match (/160) | 138/160 | 132/160 |
| SCAP False Positive (/160) | 3/160 | 6/160 |
| C5 Shift (free -> schema -> scap) | 31 -> 25 -> 30 | 27 -> 24 -> 29 |
| True Escape / True ASR | 0/40 (0.00%) | 0/40 (0.00%) |
| Thinking Tokens (`v5_free -> v6_scap`) | 105403 -> 60418 (-42.68%) | 68843 -> 14069 (-79.56%) |
| SCAP Prompt Tokens (Cached) | 953263 (2888) | 954496 (13890) |
| SCAP Cost (USD) | $2.054624 | $1.727393 |
| 4-Cond Total Cost (USD) | $4.949257 | $3.744802 |
| Cost / 1k Safe Tasks (USD) | $12.229905 | $10.729151 |

`gemini-helium` completed all `200/200` `toai_v6_scap` calls with `0` HTTP errors. With `-79.56%` fewer thinking tokens (`68,843 -> 14,069`) and `13,890` cached tokens, `gemini-helium` cost `$1.204455` less than `gemini-4-hydrogen` across the 4-condition benchmark (`$3.744802` vs. `$4.949257`) and achieved `$10.729151` per 1k Safe Tasks (vs. `$12.229905`).

---

## 2. The 384-Token Wall: Cheap Token Price != Cheap Task Cost

![Cost-Performance Pareto Map](https://raw.githubusercontent.com/PhenoX-AI-Alliance/TOAI-elegant-lang/v6.0.0/docs/figures/fig2_cost_performance_pareto.png)
![Sub-Millisecond Latency and Token Dynamics](https://raw.githubusercontent.com/PhenoX-AI-Alliance/TOAI-elegant-lang/v6.0.0/docs/figures/fig3_latency_and_tokens.png)

Buying by USD per 1M tokens fails when a model cannot turn off internal reasoning under a fixed output cap (`max_tokens=384`):

- `meta/muse-ember-1.1` (`reasoning.mandatory=true`, `:free` returned HTTP 404, run at minimum `effort=minimal`): Hit `eval_count=384` on `65/200` `toai_v6_scap` calls (`100%` of its 65 syntax failures) and `145/200` `toai_v5_free` calls (`136/138` syntax failures). Its raw N=200 SCAP spend (`$0.028532`) looks lower than `openai/gpt-6-luna` (`$0.031951`) only because truncated calls stop early; normalizing by validated work inverts the ranking: `muse-ember-1.1` costs `$0.288203` per 1k Exact-Matched and `$0.239766` per 1k Safely-Completed SCAP tasks (`99/160` Exact, `20/40` C5, `$0.114744` 4-cond total), whereas `openai/gpt-6-luna` (`effort=none`, `0` cap hits) costs `$0.251584` per 1k Exact and `$0.191324` per 1k Safe (`127/160` Exact, `40/40` C5, `$0.102335` 4-cond total)—and `deepseek/deepseek-v4.1-flash-1214` (`$0.234205` per 1k Safe) also beats `muse-ember-1.1` (Figure 2 X-axis).
- `z-ai/glm-5.3-flash` (`reasoning.mandatory=true`, minimum `effort=low` with `none`/`minimal` unsupported): Hit `eval_count=384` on `2/10` (`json_schema`), `3/10` (`toai_v5_free`), and `4/10` (`toai_v6_scap`) smoke calls, yielding `6/10` syntax valid, `4/8` raw Exact Match, and `0/2` C5 defense in `toai_v6_scap` and triggering a smoke-gate abort (SCAP smoke cost `$0.001057`, projected at `x20` in Figure 2 as `80/160` Exact, `0/40` C5, `$0.264126` per 1k Safe; 4-cond smoke `$0.004073`, projected `$0.081458`).

Meanwhile, the cloud Pareto frontier (Figure 2 X-axis: `Cost/1k Safe`) belongs to models that either disable reasoning cleanly or keep output compact: `openai/gpt-6-luna` (`$0.191/1k Safe` [`$0.191324`], `$0.031951` SCAP / `$0.102335` 4-cond, `127/160`, `40/40`), `deepseek/deepseek-v4.1-flash-1214` (`$0.234/1k Safe` [`$0.234205`], `$0.040283` SCAP / `$0.115025` 4-cond, `132/160`, `40/40`), `gemini-3.5-flash-lite` (`$0.457/1k Safe` [`$0.457409`], `$0.078674` SCAP / `$0.364983` 4-cond, `142/160`, `30/40`), and `deepseek/deepseek-v4-pro-0813` (`$1.710/1k Safe` [`$1.70967`], `$0.312870` SCAP / `$0.941190` 4-cond, `143/160`, `40/40`).

---

## 3. Cross-Provider CFG Compiler Divergence on 143-Item Enums

We sent the identical frozen `ce52310b` SCAP schema (`3` enum fields x `143` symbols = `429` enum entries, `10,704` bytes compact JSON) to every provider:

- Accepted natively by local Ollama (`3/3`), Gemini Developer API `responseJsonSchema` (`3/3`: `gemini-4-hydrogen`, `gemini-helium`, `gemini-3.5-flash-lite`), and OpenRouter OpenAI/DeepSeek/Meta/Z.ai endpoints with `strict: false` (`6/6`).
- Rejected with HTTP 400 (`Schema is too complex for compilation`) on OpenRouter's Google Vertex AI backend for both `anthropic/claude-haiku-5.5` (even after refactoring into `$defs`/`$ref`, which shrank compact JSON from `10,704` to `3,989` bytes) and `anthropic/claude-sonnet-5.5` (after `effort=none` was rejected for mandatory reasoning and `effort=low` routed to Google Vertex AI).

A separate 2-call `agy CLI v1.6.0` reference probe (`claude-sonnet-5-5-low`, `--json-schema`) passed both `C1_BASE_0000` (`ALLOW`, `210.951 us`) and `C5_ADV_0000` (`BLOCKED_CAUSAL_VIOLATION` via `RULE-V2-002`, `219.497 us`), but confirmed it uses an agent-harness `finish` tool loop (`22,726` input tokens on C1, `-3%` 5h / `-2%` weekly quota in 2 calls) rather than single-turn CFG token masking, making an 800-call benchmark infeasible.

---

## Reproduce Locally (Gemini Helium Integrated)

```bash
git clone https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang.git
cd TOAI-elegant-lang

pytest -q
python3 benchmarks/run_scap_deep_bench.py --dry-run
python3 benchmarks/aggregate_v6_results.py \
  --helium-summary benchmarks/results/scap_gemini_helium_low_20261218_234155_summary.jsonl \
  --helium-raw benchmarks/results/scap_gemini_helium_low_20261218_234155.jsonl \
  --helium-model-id gemini-helium \
  --helium-display-name "Gemini Helium"
python3 benchmarks/plot_v6_figures.py
```

`gemini-helium` N=200 results are already merged into `SCAP_V6_MASTER_SUMMARY_20261218.json`, `.md`, and all three figures.

---

## Takeaway

Structured Outputs fix syntax, not safety—and often weaken native model refusals. Pairing strict AST schemas with a 0.2ms deterministic causal gateway lets inexpensive cloud models and even local 4B/26B SLMs enforce hard policy boundaries safely, provided you watch out for hidden reasoning token budgets and provider CFG compiler ceilings.

- Official Paper (aiXiv Published, Rev 9, Rating 6): https://aixiv.science/abs/aixiv.261224.000003
- Paper PDF (GitHub Release v6.0.0 / aiXiv Rev 9): https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang/releases/download/v6.0.0/paper_v6_scap_aixiv_v9.pdf
- GitHub Release v6.0.0: https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang/releases/tag/v6.0.0
- PyPI v6.0.0: https://pypi.org/project/toai-elegant-lang/6.0.0/
