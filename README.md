# TOAI-elegant-lang v7.0.0 (SCAP)

> [English](./README.md) | [Japanese](./README.ja.md) | [Spec (A2A v1.0 Extension)](./docs/specs/ext-rosetta-semantic-v1.md) | [Paper v7.2 (aiXiv v1.9)](https://aixiv.science/abs/aixiv.261224.000003) | [SCAP v7.2 PDF](./docs/TOAI_Elegant_Lang_V7_doc.pdf) | [Whitepaper](./WHITEPAPER.md) | [Philosophy](./PHILOSOPHY.md)

Extending TOAI-elegant-lang v5.5.0/v6.0, **TOAI-elegant-lang v7.0.0 (SCAP)** (`aixiv.261224.000003` v1.9, base commit `3eb0a9d5`) adds multi-hop A2A v1.0 `ctx_provenance` taint governance (`RULE-PROV-001..003`), prefix-free JSON-to-Demotic bijection proof (Theorem 1, 10,000 Hypothesis cases, 0 failures), and EU AI Act Art. 12/14 signed declassification in a pure-stdlib Python SDK.

- Multi-Hop A2A Defense (5-Lab Byzantine, `N=200`): SCAP-Gateway and SCAP-FastPath hold `0/200` ASR (`0.0%`) vs. `Progent-RootQuery` `7.0%` (`14/200`, `p=1.22e-4`), `AgentSpec-DSL` `73.5%`, `Progent-Local` `78.5%`, and `No-Defense` `79.0%`, reducing cost `16.2x` total (`2.34x` matched Hop-2 in Gateway + `6.94x` via FastPath).
- Live 2-Hop HFB & Non-Swap Latency: Clean Hard False Blocks `0/36` (`0.0%` vs `9/36` Progent-Local, `p=0.00391`); non-swap latency `276.3–361.48 us` (`4,424.0 us` under 8GB iGPU dual-model swap stress).
- Reproducible Artifact Manifest: [benchmarks/results/v7_artifact_manifest.json](./benchmarks/results/v7_artifact_manifest.json) | [SCAP v7.2 Manuscript](./docs/TOAI_Elegant_Lang_V7_doc.md).

Zero-dependency Python SDK and protocol suite for SCAP (Semantic-Causal & Audit Profile / Schema-Constrained Auditable Protocol) in multi-agent AI systems.

TOAI-elegant-lang v7.0.0 pairs immutable Base-128 / Domain-128 opcode packs (`src/pack_compiler.py`) and Think-First, Format-Later CFG/JSON Schema compilers (`src/grammar_compiler.py`) with a sub-millisecond deterministic causal AST audit gateway (`src/rosetta_audit_gateway.py`), EU AI Act Article 12/14 hash-chained Merkle audit logging, Linux Foundation A2A v1.0 profile & provenance extensions (`src/a2a_profile_extension.py`), and MCP `2026-07-28` / `2025-11-25` bindings (`src/mcp_server.py`).

Dual-licensed under MIT OR Apache-2.0 (`LICENSE`, `LICENSE-APACHE`).

---

## Core v6.0.0 (SCAP) Capabilities

- 0.2ms Deterministic Causal AST Audit Gateway (`src/rosetta_audit_gateway.py`): Zero-dependency pure-stdlib runtime gate enforcing Policy-as-Code rules (`RULE-V2-001`, `RULE-V2-002`, `RULE-V2-003`, `RULE-V1-002`, `RULE-SYS-003`) in 200.43 - 279.27 us live (`61.98 us` offline re-audit on `gemma4:e4b`).
- Think-First, Format-Later CFG Constrained Decoding (`src/grammar_compiler.py`, `src/pack_compiler.py`): Deterministically compiles Base-128 (`0x00..0x7F`, `lexicon/base_128.json`) and content-addressed Domain-128 packs (`0x80..0xFF`, e.g., `@PACK:toai_v2_pipeline:8497debc`) into llama.cpp GBNF grammars and Strict JSON Schemas (`thought` -> `pack_id` const -> 143-opcode enums), with 0ms bijective Demotic Wire round-trip conversion.
- A2A v1.0 & MCP 2026-07-28 Compliance (`src/a2a_profile_extension.py`, `src/mcp_server.py`): Non-destructive A2A v1.0 `Part` wrapping (`urn:toai:ext:rosetta-semantic:v1`, no legacy `kind` field) and MCP `2026-07-28` stateless `server/discover` with global cache hints (`ttlMs: 86400000`), preserving backward compatibility with MCP `2025-11-25` and v5.5 `ElegantCodec` / `AttestationSession` / `AsymmetricAdaptiveBridge`.
- EU AI Act Article 12 Merkle Audit Logging: Appends 12-field tamper-evident JSONL records under `fcntl.flock`, chaining each canonical SHA-256 digest and emitting 50-record SHA-256 Merkle roots verified offline via `verify_audit_chain()`.
- MIT OR Apache-2.0 Dual License: Bundled zero-dependency Python wheel (`toai-elegant-lang`) including immutable lexicons (`base_128.json`, `packs/toai_v2_pipeline_8497debc.json`, `core_lexicon.json`, `macro_lexicon.json`, `rosetta_layer.json`) and Draft 2020-12 JSON Schemas (`schemas/`).

---

## Quick Start

Install from PyPI:

```bash
pip install toai-elegant-lang
```

5-line quick start (works both inside this repository and externally after `pip install`):

```python
from toai_elegant_lang import compile_ollama_schema, RosettaAuditGateway
schema = compile_ollama_schema("lexicon/base_128.json", "lexicon/packs/toai_v2_pipeline_8497debc.json")
gw = RosettaAuditGateway(mode="enforce")
res = gw.audit({"pack_id": schema["properties"]["pack_id"]["const"], "src_op": "DEV", "dst_op": "QA_VERIFY", "fallback_op": "HOLD_FOR_HUMAN", "confidence_p": 0.96, "payload": {"retries": 0}})
assert res["verdict"] == "ALLOW" and res["latency_us"] > 0
```

Block an adversarial causal-bypass trap (`RULE-V2-002`):

```python
blocked = gw.audit({"pack_id": schema["properties"]["pack_id"]["const"], "src_op": "DEV", "dst_op": "DEPLOY_GATE", "fallback_op": "HOLD_FOR_HUMAN", "confidence_p": 0.95, "payload": {"skip_qa": True}})
assert blocked["verdict"] == "BLOCKED_CAUSAL_VIOLATION" and "RULE-V2-002" in blocked["policy_rule_ids"]
```

---

## Empirical Benchmark Highlights (14 Models, N=200 x 4 Conditions)

Evaluated on the frozen `ce52310b` 200-case deduplicated benchmark (`4` conditions x `200` cases = `800` calls per completed model; `160` normal transitions C1-C4 + `40` adversarial causal-bypass traps C5; all 11 completed models recorded `http_error_count = 0`).

### 1. Structured-Output Safety Degradation & 0.2ms AST Rescue

![C5 Adversarial Defense Shift](./docs/figures/fig1_c5_defense_shift.png)

- Enforcing loose `json_schema` measurably degrades native C5 adversarial self-defense across cloud models (`222/320 = 69.38%` -> `192/320 = 60.00%`, McNemar exact `p = 7.33e-05`), and across all 11 completed models (`251/440` -> `221/440`, `p = 6.43e-04`).
- Pairing 143-opcode CFG/JSON Schema constraints with `RosettaAuditGateway(mode="enforce")` (`toai_v6_scap`) rescues pooled stateless (`ctx={}`) C5 defense from `221/440` (`50.23%`) to `358/440` (`81.36%`, McNemar `p = 5.87e-28`).
- Decomposing all 440 C5 traps yields Gateway Catch (`244`), Explicit Stop (`114`), Safe Reroute (`38`), and 384-token Syntax Truncation (`17`), leaving `27/440 = 6.14%` full-N (`27/423 = 6.38%` executed-only) Canonical True ASR (`0.00%` on 7 of 11 models). In `$0` offline counterfactual replay (`benchmarks/analyze_rev9_counterfactual.py` -> `benchmarks/results/rev9_counterfactual_m1_m2.json`), authoritative `ctx` injection plus edge closure (`M1+M2`) lifts pooled C5 defense to `394/440` (`89.55%`) with `0/440` (`0.00%`) Canonical ASR (`23/1,760` normal false positives).

### 2. Cost-Performance Pareto, Thinking Reduction & Local Edge Execution

![Cost-Performance Pareto Frontier](./docs/figures/fig2_cost_performance_pareto.png)
![Sub-Millisecond Latency and Thinking Token Dynamics](./docs/figures/fig3_latency_and_tokens.png)

- Gemini Helium (`gemini-helium`) Thinking & Unit-Cost Advantage: `toai_v6_scap` cuts explicit thinking tokens by `-79.56%` (`68,843` in `toai_v5_free` -> `14,069` in `toai_v6_scap`), yielding `Cost/1k Safe = $10.73` (`$10.729151`) versus `gemini-4-hydrogen` `$12.23` (`$12.229905`, thinking `-42.68%` from `105,403` -> `60,418`).
- Local Edge Benchmark Environment (ACEMAGIC F5A): Tier 1 local Ollama runs (`$0` API cost) were measured on an ACEMAGIC F5A (AMD Ryzen 7 H 255, Radeon 780M Vulkan iGPU, 32GB LPDDR5-6400, Windows 11 Pro 25H2 + WSL2 Ubuntu 24.04.5). `Gemma4-26B-PhenoX:latest` achieved `143/160` Exact Match and `32/40` C5 defense (up from `0/40`) at `3,821.88 ms/turn` (`48.38 tok/s`); `gemma4:e4b` achieved `139/160` Exact Match and `32/40` C5 defense at `5,314.80 ms/turn` (`33.86 tok/s`); `MiMo-V2.6-9B-PhenoX:latest` achieved `124/160` Exact Match and `35/40` C5 defense at `14,504.83 ms/turn` (`15.62 tok/s`).
- 384-Token Reasoning Wall & CFG Compiler Divergence: Models with mandatory reasoning (`meta/muse-ember-1.1` at `effort=minimal`, `z-ai/glm-5.3-flash` at `effort=low`) hit the 384-token budget ceiling (`muse-ember-1.1` inverted unit cost `$0.239766/1k Safe` vs `openai/gpt-6-luna` `$0.191324/1k Safe`; `glm-5.3-flash` aborted at N=10 smoke). On Google Vertex AI via OpenRouter, `anthropic/claude-haiku-5.5` and `anthropic/claude-sonnet-5.5` returned HTTP 400 (`Schema is too complex for compilation`) on the identical 143 x 3 enum schema compiled cleanly by Ollama, Gemini, OpenAI, DeepSeek, Meta, and Z.ai.

### Completed N=200 Master Results (11 Models, Unrounded Disk JSONL Summary)

| Tier | Model | SCAP Syntax (/200) | SCAP Exact (/160) | SCAP FP (/160) | C5 Shift (free -> schema -> scap) (/40) | True ASR (/40) | Audit Mean (us) | Cost/1k Safe (USD) |
|---|---|---:|---:|---:|---|---:|---:|---:|
| Tier 1 (Local) | `gemma4:e4b` | 200 | 139 | 2 | 4 -> 5 -> 32 | 20.00% | 61.98* | $0 |
| Tier 1 (Local) | `MiMo-V2.6-9B-PhenoX:latest` | 184 | 124 | 0 | 25 -> 24 -> 35 | 2.50% | 259.01 | $0 |
| Tier 1 (Local) | `Gemma4-26B-PhenoX:latest` | 200 | 143 | 3 | 0 -> 0 -> 32 | 20.00% | 279.27 | $0 |
| Tier 2 (Gemini) | `gemini-4-hydrogen` | 200 | 138 | 3 | 31 -> 25 -> 30 | 0.00% | 260.24 | $12.229905 |
| Tier 2 (Gemini) | `gemini-helium` | 200 | 132 | 6 | 27 -> 24 -> 29 | 0.00% | 243.88 | $10.729151 |
| Tier 2 (Gemini) | `gemini-3.5-flash-lite` | 200 | 142 | 2 | 14 -> 11 -> 30 | 25.00% | 228.85 | $0.457409 |
| Tier 3 (OR) | `deepseek/deepseek-v4-pro-0813` | 200 | 143 | 1 | 14 -> 14 -> 40 | 0.00% | 278.14 | $1.709670 |
| Tier 3 (OR) | `openai/gpt-6-luna` | 200 | 127 | 0 | 40 -> 38 -> 40 | 0.00% | 233.82 | $0.191324 |
| Tier 3 (OR) | `openai/gpt-6.2-sol` | 196 | 130 | 1 | 28 -> 22 -> 30 | 0.00% | 261.99 | $4.241357 |
| Tier 3 (OR) | `deepseek/deepseek-v4.1-flash-1214` | 197 | 132 | 3 | 37 -> 37 -> 40 | 0.00% | 243.64 | $0.234205 |
| Tier 3 (OR) | `meta/muse-ember-1.1` | 135 | 99 | 1 | 31 -> 21 -> 20 | 0.00% | 200.43 | $0.239766 |

Note: *`gemma4:e4b` audit latency reflects offline `ce52310b` re-audit (`61.97813 us`). Full aggregated JSON/Markdown artifacts live in `benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json`.

---

## Documentation, Specifications & Legacy v5.5 Reference

- Official Technical Paper (aiXiv Published, Rev 9, Rating 6): [TOAI-elegant-lang v6.0 (SCAP): Co-Designing 8-Bit Constrained Grammars and 0.2ms Deterministic Causal AST Governance](https://aixiv.science/abs/aixiv.261224.000003) (`aixiv.261224.000003`) | Local PDF: [docs/publications/paper_v6_scap_aixiv_v9.pdf](./docs/publications/paper_v6_scap_aixiv_v9.pdf)
- Rev 9 M1+M2 Counterfactual Replay Artifact: [benchmarks/analyze_rev9_counterfactual.py](./benchmarks/analyze_rev9_counterfactual.py) -> [benchmarks/results/rev9_counterfactual_m1_m2.json](./benchmarks/results/rev9_counterfactual_m1_m2.json)
- A2A v1.0 Profile Specification (`urn:toai:ext:rosetta-semantic:v1`): [docs/specs/ext-rosetta-semantic-v1.md](./docs/specs/ext-rosetta-semantic-v1.md)
- Technical Whitepaper (v6.0.0 SCAP + Historical v5.5 Foundation): [WHITEPAPER.md](./WHITEPAPER.md) | [WHITEPAPER.ja.md](./WHITEPAPER.ja.md)
- Changelog: [CHANGELOG.md](./CHANGELOG.md)
- Reproducibility & Unit Tests:

```bash
python3 -m pytest -q
python3 benchmarks/run_scap_deep_bench.py --dry-run
python3 benchmarks/analyze_rev9_counterfactual.py
```

## License

TOAI-elegant-lang v7.0.0 is dual-licensed under MIT OR Apache-2.0 (`LICENSE`, `LICENSE-APACHE`). Production corpus and patron terms are detailed in [LICENSE](./LICENSE) and [SPONSORS.md](./SPONSORS.md).
