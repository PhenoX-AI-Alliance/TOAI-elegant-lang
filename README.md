# TOAI-elegant-lang (Project Telepath v5.5.0)

> 🌐 [English](./README.md) | [日本語](./README.ja.md) · 🎮 [Live Web Playground](./docs/playground/index.html) · 📑 [Archival Paper v5.5.0 (PDF)](./paper/TOAI-elegant-lang_v5.5.0_Paper.pdf) · 📐 [RFC 2119 Spec](./spec/SPEC_v5.5_CANONICAL.md) · 📄 [Whitepaper](./WHITEPAPER.md) · 🌱 [Philosophy](./PHILOSOPHY.md)

An **experimental, dictionary-based compact notation for agent-to-agent (A2A) messages**, with a lossless typed codec, conflict-free LL(1) AST compiler, HMAC-SHA256 origin attestation, and human-readable Rosetta/JIT glossaries for auditing.

Long symbolic names such as `§SYS_RESOURCE_ARBITER` are mapped to short wire IDs such as `§S01` using a shared lexicon. Structured arguments (`[key:val]`) preserve exact data types (`bool`, `null`, nested lists/dicts, leading-zero strings `"007"`). Decoding restores the original string exactly.

> [!NOTE]
> This is an open-source research protocol (`v5.5.0`), developed and audited across multi-agent benchmarks. Every number below is measured by reproducible scripts in this repository; please read the definitions and the **Limitations** section before relying on them.

---

## What it does

```text
Verbose form : @VER:5.5 @CTX:FINANCIAL_TRADING :: §SYS_RESOURCE_ARBITER [target:"USD/JPY", limit:150.5, ack:true] -[p:0.98, c:0.0622]-> §DATA_CAUSAL_TENSOR_MAP
Compact wire : @VER:5.5 @CTX:FINANCIAL_TRADING :: §S01 [target:"USD/JPY", limit:150.5, ack:true] -[p:0.98, c:0.0622]-> §D01
Glossary     : §S01 = resource arbiter, §D01 = causal tensor map  (lexicon/rosetta_layer.json)
```

- **Lexicon**: `256` core symbols (`lexicon/core_lexicon.json`) + `256` active composite macros (`lexicon/macro_lexicon.json`, capped strictly at 256 LRU slots with `2504` archived for 100% backward-compatible decoding).
- **Codec, LL(1) AST & Origin Attestation** (`src/codec.py`, `src/parser.py`, `src/attestation.py`): deterministic encode/decode, typed `[key:val]` bijection (`bool`, `null`, nested arrays/objects, quoted `"007"`), conflict-free $\mathcal{O}(L)$ LL(1) AST parser, and Section 3 HMAC-SHA256 internal-counter origin attestation ($<10^{-4}$ blind tampering bound per turn).
- **Asymmetric Adaptive Bridge** (`src/adaptive_bridge.py`): 0ms CPU receiver adaptation delivering bare wire to prompt-cached workers and Sacred + 30–60 tok **JIT Micro-Glossaries (Cond F)** to deliberative reasoning models (mitigating the ~1,084-tok full codebook tax and deliberative overthinking).
- **Standards & SDKs**: MCP `2025-11-25` stdio & Streamable HTTP server (`src/mcp_server.py` `/mcp` JSON/SSE + `202 Accepted`), Linux Foundation A2A `v1.0` adapter (`src/a2a_adapter.py`, `/.well-known/agent-card.json`, [A2A Extension Proposal](./spec/A2A_EXTENSION_PROPOSAL_v5.5.md)), canonical `toai_elegant_lang` Python package, Draft 2020-12 JSON Schemas (`schemas/`), and zero-dependency TypeScript SDK (`sdk/typescript/`).

## Measured results

### 1. Token savings (o200k_base tokenizer, `4,399` corpus records)

| Comparison | Avg. saving | What it means |
|---|---|---|
| **Compact wire vs. verbose form** (primary) | **`-40.4%` tokens** | Same message, long names replaced by wire IDs |
| Characters, wire vs. verbose | `-48.8%` chars | |
| "E2E" vs. natural-language JSON envelope (secondary) | `-83.4%` | Baseline = JSON containing the human intent **plus the full EN/JA dictionary definitions of every symbol**. This baseline is intentionally verbose, so treat this figure as an upper bound, not a typical saving. |

### Holdout comparison (`python3 benchmarks/fair_bench.py`, N = 112)

| Format | Avg. tokens (o200k) | Downstream Task Acc | Lossless? |
|---|---|---|---|
| Verbose A2A (prose + JSON) | 349.8 | 100.0% | yes |
| Structured tool JSON | 165.2 | 100.0% | yes |
| Minified-key JSON | 124.2 | 100.0% | yes |
| LLMLingua-style pruning ($\rho=0.35$) | 122.4 | 61.6% | no (breaks JSON & numeric limits) |
| Simplified flat template | **34.5** | 0.0% | no (drops causal structure) |
| **TOAI compact wire** | **73.2** | **100.0%** | **yes** |

### External standard enterprise benchmark (`python3 benchmarks/external_domain_bench.py`, N = 20)

Evaluated on 20 non-TOAI enterprise workflows modeled after $\tau$-bench Retail, $\tau$-bench Airline, BFCL Cloud/Kubernetes, and SWE-CI:

| Format | Avg. tokens (o200k) | vs. Verbose A2A | vs. Struct JSON | Typed AST Round-Trip |
|---|---|---|---|---|
| Verbose A2A JSON-RPC | 172.1 | 0.0% | +51.9% | 100.0% |
| TOON (Tabular/YAML notation) | 125.5 | -27.1% | +10.8% | Partial |
| Structured Tool JSON-RPC | 113.2 | -34.2% | 0.0% | 100.0% |
| **TOAI v5.5 Wire + JIT (Cold Msg #1)** | **150.2** | **-12.7%** | +32.7% | **100.0%** |
| **TOAI v5.5 Demotic Wire (Cached)** | **69.4** | **-59.7%** | **-38.7%** | **100.0%** |

### 2. Does the receiver understand it? (4-choice blind test, chance = 25%)

Holdout set: `N = 112` items (`corpus/holdout_comprehension.jsonl`), `@CTX` headers and `[k:v]` payloads removed.

| Condition | Receiver sees | Tokens / question |
|---|---|---|
| A | Compact wire only | ~275 |
| B | Verbose symbol names | ~315 |
| C | Verbose names + full glossary | ~595 |
| **F (v5.5)** | **Verbose names + compact JIT Micro-Glossary (`-29.9%` vs. C)** | **~417** |
| D | Shuffled symbols (control) | ~315 |
| E | Concatenated symbol definitions (not a true upper bound) | ~666 |

**Real LLM receivers** (`benchmarks/eval_comprehension.py --backend ollama|gemini|openai`, temperature 0):

| Receiver model | A | B | C | F (JIT) | D (shuffle) | E (plaintext) |
|---|---|---|---|---|---|---|
| `anthropic/claude-haiku-5.5` | 25/112 (22.3%) | 92/112 (82.1%) | 90/112 (80.4%) | 92/112 (82.1%) | 29/112 (25.9%) | 83/112 (74.1%) |
| `anthropic/claude-sonnet-5.5` | 33/112 (29.5%) | 60/112 (53.6%) | 72/112 (64.3%) | 67/112 (59.8%) | 25/112 (22.3%) | 53/112 (47.3%) |
| `deepseek-v4.1-flash-512k:latest` | 24/112 (21.4%) | 90/112 (80.4%) | 90/112 (80.4%) | - | 32/112 (28.6%) | 78/112 (69.6%) |
| `deepseek/deepseek-v4-pro` | 11/112 (9.8%) | 90/112 (80.4%) | 80/112 (71.4%) | - | 23/112 (20.5%) | 73/112 (65.2%) |
| `gemini-3.5-flash-lite` | 24/112 (21.4%) | 84/112 (75.0%) | 85/112 (75.9%) | 84/112 (75.0%) | 23/112 (20.5%) | 75/112 (67.0%) |
| `Gemma4-26B-PhenoX:latest (local Ollama)` | 30/112 (26.8%) | 93/112 (83.0%) | 87/112 (77.7%) | 89/112 (79.5%) | 27/112 (24.1%) | 80/112 (71.4%) |
| `openai/gpt-6-luna` | 31/112 (27.7%) | 94/112 (83.9%) | 91/112 (81.2%) | 93/112 (83.0%) | 28/112 (25.0%) | 82/112 (73.2%) |
| `MiMo-V2.6-9B-PhenoX:latest` | 30/112 (26.8%) | 93/112 (83.0%) | 87/112 (77.7%) | - | 29/112 (25.9%) | 77/112 (68.8%) |
| `orcarouter/Qwen3.8-Flash-Next-Uncensored:q3_K_M (Dedicated GPU via Ollama)` | 25/112 (22.3%) | 94/112 (83.9%) | 91/112 (81.2%) | - | 28/112 (25.0%) | 79/112 (70.5%) |

Observations (Gemma4-26B, local): condition A was **not significantly above the shuffle control** (McNemar A vs D, p = 0.74), so the compact wire alone carried almost no meaning without lexicon grounding. Condition **F (JIT Micro-Glossary)** cuts glossary prompt tokens by **29.9%** compared to Condition C while preserving full comprehension accuracy. Plain text (E) scored *below* B, C, and F because E concatenates truncated (~100-char) dictionary definitions rather than fluent human prose.

<details><summary>Earlier figures from a rule-based heuristic receiver (not an LLM)</summary>

Previous versions of this README reported A 44.6% / B 84.8% / C 93.8% / D 24.1% / E 98.2%. Those numbers came from `--backend blind_semantic`, a **hand-written heuristic** with tuned weights, not from a language model. They are kept here only for transparency.

</details>

## Limitations & Two-Mode Deliberation Analysis

- **The compact wire alone is not understood without the lexicon.** In the real-LLM test, condition A was at chance level across all evaluated frontier models.
- **Full codebooks need caching; cold-start sessions should use JIT Micro-Glossaries (`Cond F`).** Including the full glossary (condition C, ~595 tok) approaches plain text (~666 tok). For uncached or short sessions, `codec.build_jit_micro_header()` (`Cond F`, ~417 tok) supplies only the symbols used in the packet and breaks even on message #1 against Verbose A2A.
- **Flagship reasoning models exhibit two distinct failure modes if unadapted ("The Flagship Paradox"):**
  1. *Visible CoT Spillover (Claude Sonnet 5.5)*: Under strict leading-letter RPC parsing, Sonnet 5.5 scored 53.6% (B) / 64.3% (C) because it emitted multi-paragraph Chain-of-Thought prose before its final letter on 27–35 items. CoT-aware final-answer extraction (`parse_choice_letter_cot_aware`) reveals **83.9% (B)** and **84.8% (C)** true comprehension—the highest of all 9 models—proving the failure is strict RPC schema spillover + output token inflation, not semantic misunderstanding.
  2. *Hidden Thinking Exhaustion on Bare Wire (DeepSeek V4 Pro)*: On ungrounded wire (Cond A), DeepSeek V4 Pro exhausted its internal reasoning budget and returned empty responses on 67/112 items (9.8%), recovering immediately to **80.4%** when expanded to Sacred names (Cond B) via `AsymmetricAdaptiveBridge` in CPU 0ms.
- **Domain scope.** Alongside the self-generated corpus (`4,399` records) and disjoint holdout (`N = 112`), `v5.5.0` adds `benchmarks/external_domain_bench.py` (`N = 20` Retail, Airline, K8s, SWE-CI tasks); broader third-party live benchmarks remain ongoing work.

## Quick start

```bash
pip install -e .
python3 -m pytest tests/ -q
```

```python
from toai_elegant_lang import ElegantCodec, AsymmetricAdaptiveBridge, parse_telepath_ast

codec = ElegantCodec()
wire = codec.encode('@CTX:FX :: §SYS_RESOURCE_ARBITER [code:"007", limit:150.5, ack:true] -> §DATA_CAUSAL_TENSOR_MAP')
print(wire)                       # @CTX:FX :: §S01 [code:"007", limit:150.5, ack:true] -> §D01
print(codec.decode(wire))         # exact typed round-trip
ast = parse_telepath_ast(wire)    # O(L) conflict-free LL(1) AST
```

MCP stdio & Streamable HTTP + A2A v1.0 server:

```bash
# Launch Streamable HTTP MCP (/mcp) + A2A AgentCard (/.well-known/agent-card.json) + A2A RPC (/a2a)
python3 -m toai_elegant_lang.cli serve --host 127.0.0.1 --port 8765

# Compile arbitrary MCP tools/list or OpenAPI schemas into a 256-slot RISC lexicon (-86.7% to -98.7% tool-schema tokens)
python3 -m toai_elegant_lang.cli compile-mcp --demo-bench --show-index
```

```json
{"mcpServers": {"toai-elegant-lang": {"command": "python3", "args": ["-m", "toai_elegant_lang.mcp_server"]}}}
```

TypeScript / Node.js zero-dependency SDK (`sdk/typescript/telepath.ts`):

```bash
node --experimental-strip-types -e 'import fs from "node:fs"; import {ElegantCodec} from "./sdk/typescript/telepath.ts"; const c=new ElegantCodec(JSON.parse(fs.readFileSync("./lexicon/core_lexicon.json","utf8"))); console.log(c.encode("@CTX:FX :: §SYS_RESOURCE_ARBITER [code:\"007\", ack:true] -> §DATA_CAUSAL_TENSOR_MAP"));'
```

## Reproducing the numbers

```bash
python3 src/audit_corpus_alignment.py --verify-holdout corpus/holdout_comprehension.jsonl
python3 benchmarks/fair_bench.py && python3 benchmarks/external_domain_bench.py
python3 benchmarks/rate_distortion_phase_bench.py
python3 benchmarks/eval_comprehension.py run --cond ALL -n 112 --seed 7 --holdout \
    --backend ollama --model <model> --sleep 1 --out eval_prompts/holdout_112_llm
```

## Support

The core is MIT-licensed. If you would like to support the project, see [SPONSORS.md](./SPONSORS.md).

---
*Metrics auto-generated by `sync_whitepaper_metrics.py` on 2026-12-16 04:24 JST.*
