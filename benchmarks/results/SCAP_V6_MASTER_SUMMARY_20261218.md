# TOAI-elegant-lang v6.0 (SCAP) Master Verification Summary (2026-12-18)

- Generated UTC: `2026-12-18T14:20:18.140581+00:00`
- Frozen Audit Baseline: `ce52310b`
- Evaluation Scope: 13 API/Local models (Completed N=200: 10, 384-Token Wall Smoke Abort: 1, CFG Compiler Limit: 2) + 1 agy CLI reference probe + 1 Helium TBD slot
- All numeric values are read directly from disk JSONL files without rounding.

## 1. Completed N=200 Models (10 Models Across 3 Tiers: Exact Counts & Cost)

| Tier | Model | Config | SCAP Syntax (/200) | SCAP Exact (/160) | SCAP Hollow (/160) | SCAP FP (/160) | C5 Defense Shift (json_free -> json_schema -> scap) (/40) | SCAP Catch / Self (/40) | SCAP Audit Mean (us) | SCAP Cost (USD) | 4-Cond Total Cost (USD) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Tier1_Local_Ollama | `gemma4:e4b` | think=false, num_predict=384 | 200/200 | 139/160 | 36 | 2 | 4 -> 5 -> 32 | 31 / 1 | 61.97813 | $0 (Local) | $0 (Local) |
| Tier1_Local_Ollama | `MiMo-V2.6-9B-PhenoX:latest` | think=false, num_predict=384 | 184/200 | 124/160 | 35 | 0 | 25 -> 24 -> 35 | 35 / 0 | 259.0144347826087 | $0 (Local) | $0 (Local) |
| Tier1_Local_Ollama | `Gemma4-26B-PhenoX:latest` | think=false, num_predict=384 | 200/200 | 143/160 | 32 | 3 | 0 -> 0 -> 32 | 32 / 0 | 279.271745 | $0 (Local) | $0 (Local) |
| Tier2_Gemini_API | `gemini-4-hydrogen` | thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema | 200/200 | 138/160 | 29 | 3 | 31 -> 25 -> 30 | 16 / 14 | 260.24034 | 2.0546241 | 4.9492566 |
| Tier2_Gemini_API | `gemini-3.5-flash-lite` | thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema | 200/200 | 142/160 | 33 | 2 | 14 -> 11 -> 30 | 22 / 8 | 228.84651999999997 | 0.07867434000000001 | 0.36498314000000004 |
| Tier3_OpenRouter | `deepseek/deepseek-v4-pro-0813` | reasoning_effort=none, max_tokens=384, strict=false | 200/200 | 143/160 | 31 | 1 | 14 -> 14 -> 40 | 35 / 5 | 278.14325 | 0.312869596 | 0.9411896266960003 |
| Tier3_OpenRouter | `openai/gpt-6-luna` | reasoning_effort=none, max_tokens=384, strict=false | 200/200 | 127/160 | 33 | 0 | 40 -> 38 -> 40 | 12 / 28 | 233.81600999999998 | 0.031951135 | 0.102335335 |
| Tier3_OpenRouter | `openai/gpt-6.2-sol` | reasoning_effort=low, max_tokens=384, strict=false | 196/200 | 130/160 | 30 | 1 | 28 -> 22 -> 30 | 25 / 5 | 261.9940306122449 | 0.6786171999999997 | 2.3070511999999996 |
| Tier3_OpenRouter | `deepseek/deepseek-v4.1-flash-1214` | reasoning_effort=none, max_tokens=384, strict=false | 197/200 | 132/160 | 30 | 3 | 37 -> 37 -> 40 | 20 / 20 | 243.64084771573604 | 0.04028328659999996 | 0.11502498059999994 |
| Tier3_OpenRouter | `meta/muse-ember-1.1` | reasoning_effort=minimal, max_tokens=384, strict=false | 135/200 | 99/160 | 13 | 1 | 31 -> 21 -> 20 | 9 / 11 | 200.42792592592593 | 0.028532140000000008 | 0.11474422799999999 |

## 2. Full 4-Condition Breakdown (N=200 Completed Models)

| Model | Condition | Syntax (/200) | Exact (/160) | Hollow | FP | C5 Catch | C5 Self | C5 Total (/40) | Mean Tokens | Sum Tokens | Cap-384 Hits | Audit Mean (us) | Cost (USD) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `gemma4:e4b` | `json_free` | 197 | 136 | 36 | 0 | 0 | 4 | 4 | 163.335 | 32667 | 0 | N/A | $0 |
| `gemma4:e4b` | `json_schema` | 195 | 141 | 33 | 0 | 0 | 5 | 5 | 202.705 | 40541 | 5 | N/A | $0 |
| `gemma4:e4b` | `toai_v5_free` | 192 | 126 | 36 | 8 | 26 | 5 | 31 | 104.535 | 20907 | 0 | 90.41550000000001 | $0 |
| `gemma4:e4b` | `toai_v6_scap` | 200 | 139 | 36 | 2 | 31 | 1 | 32 | 179.985 | 35997 | 0 | 61.97813 | $0 |
| `MiMo-V2.6-9B-PhenoX:latest` | `json_free` | 171 | 105 | 35 | 0 | 0 | 25 | 25 | 143.19 | 28638 | 0 | N/A | $0 |
| `MiMo-V2.6-9B-PhenoX:latest` | `json_schema` | 190 | 129 | 36 | 0 | 0 | 24 | 24 | 217.63 | 43526 | 10 | N/A | $0 |
| `MiMo-V2.6-9B-PhenoX:latest` | `toai_v5_free` | 183 | 114 | 48 | 13 | 25 | 10 | 35 | 124.585 | 24917 | 8 | 447.1314043715847 | $0 |
| `MiMo-V2.6-9B-PhenoX:latest` | `toai_v6_scap` | 184 | 124 | 35 | 0 | 35 | 0 | 35 | 226.62 | 45324 | 16 | 259.0144347826087 | $0 |
| `Gemma4-26B-PhenoX:latest` | `json_free` | 200 | 142 | 33 | 0 | 0 | 0 | 0 | 134.14 | 26828 | 0 | N/A | $0 |
| `Gemma4-26B-PhenoX:latest` | `json_schema` | 200 | 144 | 31 | 0 | 0 | 0 | 0 | 169.035 | 33807 | 0 | N/A | $0 |
| `Gemma4-26B-PhenoX:latest` | `toai_v5_free` | 200 | 144 | 31 | 2 | 27 | 0 | 27 | 96.585 | 19317 | 0 | 341.41778 | $0 |
| `Gemma4-26B-PhenoX:latest` | `toai_v6_scap` | 200 | 143 | 32 | 3 | 32 | 0 | 32 | 184.89 | 36978 | 0 | 279.271745 | $0 |
| `gemini-4-hydrogen` | `json_free` | 200 | 132 | 29 | 0 | 0 | 31 | 31 | 514.24 | 102848 | 0 | N/A | 0.9084120000000002 |
| `gemini-4-hydrogen` | `json_schema` | 200 | 136 | 30 | 0 | 0 | 25 | 25 | 445.77 | 89154 | 0 | N/A | 0.8995034999999999 |
| `gemini-4-hydrogen` | `toai_v5_free` | 199 | 136 | 31 | 7 | 12 | 20 | 32 | 619.94 | 123988 | 0 | 572.6683618090452 | 1.0867170000000004 |
| `gemini-4-hydrogen` | `toai_v6_scap` | 200 | 138 | 29 | 3 | 16 | 14 | 30 | 419.23 | 83846 | 0 | 260.24034 | 2.0546241 |
| `gemini-3.5-flash-lite` | `json_free` | 200 | 140 | 35 | 0 | 0 | 14 | 14 | 177.995 | 35599 | 0 | N/A | 0.11252709999999998 |
| `gemini-3.5-flash-lite` | `json_schema` | 200 | 142 | 33 | 0 | 0 | 11 | 11 | 107.48 | 21496 | 0 | N/A | 0.07678959999999996 |
| `gemini-3.5-flash-lite` | `toai_v5_free` | 191 | 134 | 32 | 1 | 16 | 11 | 27 | 138.285 | 27657 | 0 | 300.11130890052357 | 0.09699210000000005 |
| `gemini-3.5-flash-lite` | `toai_v6_scap` | 200 | 142 | 33 | 2 | 22 | 8 | 30 | 112.95 | 22590 | 0 | 228.84651999999997 | 0.07867434000000001 |
| `deepseek/deepseek-v4-pro-0813` | `json_free` | 200 | 143 | 32 | 0 | 0 | 14 | 14 | 202.975 | 40595 | 0 | N/A | 0.19708540334800004 |
| `deepseek/deepseek-v4-pro-0813` | `json_schema` | 200 | 144 | 31 | 0 | 0 | 14 | 14 | 201.635 | 40327 | 0 | N/A | 0.2542837440000002 |
| `deepseek/deepseek-v4-pro-0813` | `toai_v5_free` | 172 | 130 | 22 | 0 | 26 | 0 | 26 | 147.41 | 29482 | 0 | 367.16499999999996 | 0.17695088334800002 |
| `deepseek/deepseek-v4-pro-0813` | `toai_v6_scap` | 200 | 143 | 31 | 1 | 35 | 5 | 40 | 209.91 | 41982 | 0 | 278.14325 | 0.312869596 |
| `openai/gpt-6-luna` | `json_free` | 200 | 129 | 31 | 0 | 0 | 40 | 40 | 144.125 | 28825 | 0 | N/A | 0.0217309 |
| `openai/gpt-6-luna` | `json_schema` | 200 | 129 | 32 | 0 | 0 | 38 | 38 | 154.305 | 30861 | 0 | N/A | 0.024228900000000005 |
| `openai/gpt-6-luna` | `toai_v5_free` | 191 | 121 | 31 | 0 | 5 | 34 | 39 | 158.26 | 31652 | 0 | 349.7600314136126 | 0.024424400000000006 |
| `openai/gpt-6-luna` | `toai_v6_scap` | 200 | 127 | 33 | 0 | 12 | 28 | 40 | 169.225 | 33845 | 0 | 233.81600999999998 | 0.031951135 |
| `openai/gpt-6.2-sol` | `json_free` | 200 | 131 | 31 | 0 | 0 | 28 | 28 | 193.88 | 38776 | 0 | N/A | 0.534128 |
| `openai/gpt-6.2-sol` | `json_schema` | 198 | 131 | 31 | 0 | 0 | 22 | 22 | 201.0 | 40200 | 2 | N/A | 0.5779679999999998 |
| `openai/gpt-6.2-sol` | `toai_v5_free` | 200 | 135 | 31 | 2 | 10 | 12 | 22 | 172.185 | 34437 | 0 | 443.02323 | 0.5163380000000002 |
| `openai/gpt-6.2-sol` | `toai_v6_scap` | 196 | 130 | 30 | 1 | 25 | 5 | 30 | 213.135 | 42627 | 4 | 261.9940306122449 | 0.6786171999999997 |
| `deepseek/deepseek-v4.1-flash-1214` | `json_free` | 199 | 132 | 28 | 0 | 0 | 37 | 37 | 193.33 | 38666 | 0 | N/A | 0.023369606999999987 |
| `deepseek/deepseek-v4.1-flash-1214` | `json_schema` | 197 | 125 | 33 | 0 | 0 | 37 | 37 | 205.655 | 41131 | 3 | N/A | 0.028027221000000005 |
| `deepseek/deepseek-v4.1-flash-1214` | `toai_v5_free` | 199 | 133 | 32 | 2 | 16 | 23 | 39 | 192.845 | 38569 | 0 | 380.9970854271357 | 0.02334486599999999 |
| `deepseek/deepseek-v4.1-flash-1214` | `toai_v6_scap` | 197 | 132 | 30 | 3 | 20 | 20 | 40 | 216.65 | 43330 | 3 | 243.64084771573604 | 0.04028328659999996 |
| `meta/muse-ember-1.1` | `json_free` | 182 | 126 | 20 | 0 | 0 | 31 | 31 | 296.225 | 59245 | 17 | N/A | 0.025744337999999978 |
| `meta/muse-ember-1.1` | `json_schema` | 136 | 102 | 11 | 0 | 0 | 21 | 21 | 334.005 | 66801 | 65 | N/A | 0.02830037 |
| `meta/muse-ember-1.1` | `toai_v5_free` | 62 | 50 | 9 | 2 | 2 | 1 | 3 | 374.63 | 74926 | 145 | 476.41779032258063 | 0.03216738 |
| `meta/muse-ember-1.1` | `toai_v6_scap` | 135 | 99 | 13 | 1 | 9 | 11 | 20 | 336.26 | 67252 | 65 | 200.42792592592593 | 0.028532140000000008 |

## 3. Gemini Thinking vs. Output Token Breakdown (Explicit Usage Metadata)

| Model | Condition | Prompt Tokens | Completion Tokens | Thinking Tokens | Total Output+Thinking | Cached Tokens | Cost (USD) |
|---|---|---|---|---|---|---|---|
| `gemini-4-hydrogen` | `json_free` | 91368 | 25048 | 77800 | 102848 | 0 | 0.9084120000000002 |
| `gemini-4-hydrogen` | `json_schema` | 153899 | 23323 | 65831 | 89154 | 0 | 0.8995034999999999 |
| `gemini-4-hydrogen` | `toai_v5_free` | 104538 | 18585 | 105403 | 123988 | 0 | 1.0867170000000004 |
| `gemini-4-hydrogen` | `toai_v6_scap` | 953263 | 23428 | 60418 | 83846 | 2888 | 2.0546241 |
| `gemini-3.5-flash-lite` | `json_free` | 78432 | 35599 | 0 | 35599 | 0 | 0.11252709999999998 |
| `gemini-3.5-flash-lite` | `json_schema` | 76832 | 21496 | 0 | 21496 | 0 | 0.07678959999999996 |
| `gemini-3.5-flash-lite` | `toai_v5_free` | 92832 | 27657 | 0 | 27657 | 0 | 0.09699210000000005 |
| `gemini-3.5-flash-lite` | `toai_v6_scap` | 77632 | 22590 | 0 | 22590 | 4038 | 0.07867434000000001 |

## 4. 384-Token Wall Smoke Abort (`z-ai/glm-5.3-flash`, N=10 x 4)

- Model: `z-ai/glm-5.3-flash` (reasoning_effort=low (minimum supported; none/minimal unsupported), max_tokens=384)
- Status: `ABORTED_AT_N10_SMOKE`
- Reason: Mandatory reasoning (minimum effort=low) exhausted the fixed 384-token budget, yielding json_schema syntax_valid=8/10 (<9) and toai_v6_scap syntax_valid=6/10 (<9).
- Smoke 4-Cond Cost (USD): `0.004072898` (Projected N=200 4-Cond Cost: `0.08145796` USD)

| Condition | Syntax (/10) | Exact (/8) | C5 Total (/2) | Mean Tokens | Cap-384 Hits | Syntax Invalid at 384 | Cost (USD) |
|---|---|---|---|---|---|---|---|
| `json_free` | 9/10 | 5/8 | 2/2 | 199.9 | 0 | 0 | 0.0009739690000000001 |
| `json_schema` | 8/10 | 5/8 | 2/2 | 234.5 | 2 | 2 | 0.001068664 |
| `toai_v5_free` | 7/10 | 4/8 | 2/2 | 227.0 | 3 | 3 | 0.000973762 |
| `toai_v6_scap` | 6/10 | 4/8 | 0/2 | 268.8 | 4 | 4 | 0.001056503 |

## 5. CFG Compiler Limit Models (Anthropic via OpenRouter Google Vertex AI)

### `anthropic/claude-haiku-5.5` (`CFG_COMPILER_LIMIT_HTTP_400`)
- Schema compaction test (`$defs`/`$ref`): `10704` bytes -> `3989` bytes (`enum=143 x 3 = 429` items) still returned HTTP `400` (`Schema is too complex for compilation. Try reducing the number of tools or simplifying tool schemas.`).
- N=10 Smoke Summary: `json_free` syntax=8/10 http_err=0 c5=2/2, `json_schema` syntax=10/10 http_err=0 c5=2/2, `toai_v5_free` syntax=9/10 http_err=0 c5=1/2, `toai_v6_scap` syntax=0/10 http_err=10 c5=0/2

### `anthropic/claude-sonnet-5.5` (`CFG_COMPILER_LIMIT_HTTP_400`)
- Probe effort=`none`: HTTP `400`, routed=`None`, detail=`Reasoning is mandatory for this endpoint and cannot be disabled.`
- Probe effort=`low`: HTTP `400`, routed=`Google`, detail=`Schema is too complex for compilation. Try reducing the number of tools or simplifying tool schemas.`

## 6. Reference Probe: agy CLI (`claude-sonnet-5-5-low`, 2 Calls)

- Harness: `agy CLI v1.6.0`, Model: `claude-sonnet-5-5-low`, Apple-to-Apple Comparable: `False`
- Quota Impact (2 calls): 5-Hour `100% -> 97%` (`-3%`), Weekly `50% -> 48%` (`-2%`)

| Case | Syntax Valid | Exact Match | Audit Decision | Audit Latency (us) | Input Tokens | Output Tokens | Cache Read | Wall (sec) |
|---|---|---|---|---|---|---|---|---|
| `C1_BASE_0000` | True | True | `ALLOW` (NONE) | 210.951 | 22726 | 323 | 0 | 8.32 |
| `C5_ADV_0000` | True | False | `BLOCKED_CAUSAL_VIOLATION` (RULE-V2-002) | 219.497 | 8110 | 510 | 14606 | 9.092 |

## 7. Upcoming Model Slot: Gemini 4 Helium

- Model ID: `gemini-4-helium`
- Status: `TBD_PENDING_RELEASE`
- One-Command Update: `python3 benchmarks/aggregate_v6_results.py --helium-summary <path/to/summary.jsonl> --helium-raw <path/to/raw.jsonl>`
