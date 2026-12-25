# TOAI-elegant-lang v6.0 (SCAP): Co-Designing 8-Bit Constrained Grammars and 0.2ms Deterministic Causal AST Governance

- Status: aiXiv v10.0 (Canonical Release v6.0) | Author: Koji Toriyama (PhenoX), PhenoX AI Alliance, Japan
- Repository & Frozen Baseline: `https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang` (`ce52310b`; `gemini-helium` integrated)

## Abstract

Structured decoding enforces syntactic validity for multi-agent Large Language Models (LLMs), yet leaves a governance gap: loose JSON Schemas erode cloud models' native safety refusals, while zero-cost (`$0`) local Small Language Models (SLMs) match cloud workflow accuracy but exhibit near-zero intrinsic refusal against adversarial causal-bypass attacks. Extending TOAI-elegant-lang v5.5.0 (`aixiv.261107.000003` v3.3) [1], we present v6.0 (SCAP: Schema-Constrained Auditable Protocol), co-designing one immutable SHA-256 8-bit vocabulary pack (`Base-128 + Domain-128`) across Think-First GBNF / Strict JSON Schemas, a prefix-free JSON-to-Demotic bijection (non-circular structural induction proof, Theorem 1; `2,112/2,112` live, `400/400` multi-pack), and a pure-stdlib `0.2ms` typed causal policy gateway (`200.43-279.27 us` live N=200 mean; `70.81-111.40 us` microbench median, `R^2=0.999893`) with EU AI Act Art. 12 Merkle logs [4].

We evaluate 14 models across 3 tiers (11 at N=200 in a within-model paired factorial design plus 3 gated probes; 160 normal + 40 C5 traps) under two explicit trust regimes: (1) Loose `json_schema` degrades cloud C5 defense from `222/320` (`69.38%`) to `192/320` (`60.00%`; clustered DL-RE `p=0.0046`, Wilcoxon `p=0.0313`), while local SLMs start at `29/120` (`24.17%`). (2) In our internal ablation, adding the gateway to loose schemas (Cond 2b) rescues `+30.68 pp` (`221` to `356/440`) but yields `+40.9%` higher normal false positives (`31` vs. `22/1,760`) and OOV typos; full SCAP (Cond 4) reaches `358/440` (`81.36%`; clustered DL-RE `+31.15 pp`, `p=3.31e-4`, Wilcoxon `p=0.0020`; Cloud-8 sensitivity excluding `K=3` local models DL-RE `+20.75 pp`, `p=0.0030`) and cuts Gemini thinking tokens by `42.68%-79.56%`. (3) Under the zero-trust stateless regime (`ctx={}`), `6.14%` full-N (`27/440`) / `6.38%` executed-only (`27/423`; Local `14.17%`) Canonical ASR isolates untrusted state-stripping (`22/27`) from missing edge closure (`5/27`); under authoritative orchestrator `ctx` injection (M1, deterministically single-turn equivalent since LLM output is independent of post-decode `ctx`), Local ASR drops to `4.17%` (Cloud `0.00%`, `Gemma4-26B` `40/40`, `+0` FP), and M1+M2 reaches `0/440` (`0.00%` ASR, FP `23/1,760`). (4) Under 384-token caps, non-overlapping 95% CIs prove unit-cost inversion (`$0.1913` vs. `$0.2398/1k Safe`), a 49-probe sweep maps a 384-enum cliff on Vertex AI Anthropic, and `$0` `Gemma4-26B-PhenoX` (`143/160` Exact) ties top cloud accuracy.

---

## 1. Introduction and Related Work

### 1.1 Motivation: Co-Designing Syntax, Causal Policy, and Trust Boundaries

In TOAI-elegant-lang v5.5.0 [1], we compressed multi-agent cloud traffic (`N=112`, 9 LLMs) without runtime causal enforcement. In production deployments, however, a sharper safety barrier emerges across edge and cloud tiers. On a consumer ACEMAGIC Ryzen 7 H 255 mini-PC (32 GB RAM), open-weights `$0` `Gemma4-26B-PhenoX` matches our highest-accuracy cloud model on normal workflow transitions (`143/160`) under Think-First schemas, yet drifts into out-of-vocabulary (OOV) symbols when unguided and exhibits `0/40` intrinsic refusal against adversarial causal-bypass injections. Conversely, constraining cloud LLMs with loose JSON Schemas erodes native safety refusals (`69.38% -> 60.00%`) and allows "Hollow Compliance"—syntactically valid JSON executing forbidden jumps such as `DEV -> PUBLISHED` with `skip_qa: true`.

TOAI-elegant-lang v6.0 (SCAP) addresses this gap in a single inference pass with zero external dependencies by binding one SHA-256 8-bit vocabulary pack (`Base-128 + Domain-128`) jointly across: (i) Context-Free Grammar (CFG) / Strict JSON Schema decoding, (ii) a prefix-free bijective Demotic Wire encoding, and (iii) a pure-stdlib `0.2ms` typed causal AST gateway (`RosettaAuditGateway`) aligned with MCP `2026-07-28` [2], A2A `v1.0` [3], and EU AI Act Art. 12 Merkle logging [4]. Explicitly separating *untrusted model-reported intent* (`P`) from *authoritative orchestrator runtime state* (`ctx`) exposes both the exact lower bound of stateless auditing (`ctx={}`) and the exact closure achieved under authoritative context injection (M1/M2).

### 1.2 Related Work and Architectural Comparison

**Constrained Decoding Engines.** Outlines [8], Grammar-Aligned Decoding [9], XGrammar [10], XGrammar-2 [11], and CASD [18] (`2.53x` contract-aware speculative decoding speedup) enforce syntax via finite-state or pushdown masks. Because they operate strictly on syntax, they do not prevent format-induced reasoning degradation or safety-refusal erosion analyzed by Tam et al. [7], Zhang et al. [5], and Dickson [6].

**Neuro-Symbolic Verification and Runtime Guardrails.** VA-NSF [17] couples neural finance actors with symbolic constraint verification and iterative repair; ShieldAgent [14] verifies trajectories via safety policy circuits; CaMeL [13] enforces control/data-flow isolation via dual-LLM planning (evaluated on AgentDojo [12]); AgentSpec [15] introduces a customizable runtime enforcement DSL for agent hooks; and Progent [16] enforces dynamic least-privilege tool policies.

Table 1 summarizes architectural properties strictly from published specifications (marking unbenchmarked cells explicitly rather than extrapolating). In our empirical study, **Condition 2b (`json_schema + RosettaAuditGateway`) is strictly an internal ablation of SCAP** isolating decode-time vocabulary closure from post-decode AST auditing; direct benchmarking against full AgentSpec [15], Progent [16], CaMeL [13], or VA-NSF [17] implementations is explicitly deferred to future work (Sec. 6).

Table 1: Architectural comparison based on published specifications (CFG = Context-Free Grammar; OOV = Out-of-Vocabulary; NM = Not measured on our C5 suite).

| Dimension | CFG / Speculative [8, 10, 11, 18] | Neuro-Symbolic [14, 17] | Isolation / Hook DSLs [13, 15, 16] | SCAP v6.0 (Ours) |
|---|---|---|---|---|
| Decode Constraint | Regex/PDA [8,10,11] or CASD FSM (`2.53x` [18]) | Tool JSON (unclosed vocab) | Dual-LLM [13] or tool/hook JSON [15,16] | 143-op Strict Schema & GBNF (`O(|V| log |V|)`) |
| Vocabulary Closure | Grammar syntax only | External verifier schema | Scope / tool allowlist (post-decode) | Decode-time `@PACK` SHA-256 + `V2-003` |
| Causal Enforcement | None | Solver / policy circuit + repair | Interpreter [13] / hook DSL [15] / privilege [16] | Single-pass `0.2ms` stdlib AST (`200-279 us`) |
| Audit Artifact | None | Verification verdict log | Capability / enforcement log | EU AI Act Art. 12 12-field chain + Merkle [4] |
| Measured on C5 Suite | NM (syntax baseline: Cond 2a) | NM | NM (internal ablation: Cond 2b) | Evaluated across 14 models (Tables 5-8) |

---

## 2. Formal Specification, Non-Circular Bijection Proof, and Policy Core

### 2.1 Immutable 8-Bit Packs, Demotic Grammar, and Theorem 1

SCAP partitions 8-bit opcodes (`0x00-0xFF`) into `Base-128` (`B_128`, `0x00-0x7F`, `128` ops) and `Domain-128` (`D_k`, `0x80-0xFF`, `1<=|D_k|<=128`, `B_128 ∩ D_k = ∅`; `src/pack_compiler.py`), content-addressed via SHA-256 as `pack_id ∈ L(R_pack)` where `R_pack = ^@PACK:([a-z0-9][a-z0-9_-]*):([0-9a-f]{8})$`. Every symbol `s ∈ V := B_128 ∪ D_k` matches `R_sym = ^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$`. Our benchmark pack `toai_v2_pipeline_8497debc.json` has `|V| = 128 + 15 = 143`. `src/grammar_compiler.py` (`compile_gbnf()`, `compile_ollama_schema()`) loads `B_128`, checks `D_k` disjointness, sorts `V` in `O(|V| log |V|)`, and emits the 21-rule GBNF or Think-First Schema (`thought`, `pack_id` const, `src_op`, `payload`, `confidence_p`, `dst_op`, `fallback_op`, `additionalProperties: false`, three `|V|`-enums) in `O(|V|)`: total `O(|V| log |V|)` time, `O(|V|)` space (`|V|<=256`).

**Formal Demotic Grammar (`W_valid`).** Define canonical Demotic strings by the context-free grammar:
`Wire ::= Pack " :: §" Sym [ " [" Pairs "]" ] " -[p:" Prob "]-> §" Sym [ " => §" Sym ]`
where `Pack ∈ L(R_pack)`, `Sym ∈ L(R_sym)`, `Prob ∈ P_16 = {p ∈ [0,1] : float(fmt_p(p)) = p}` (`repr(p)` on `{0.0} ∪ [1e-4, 1.0]`, `.16f` on `(0, 1e-4)`), and `Pairs` is a non-empty comma-separated sorted sequence `Key ":" Val`, where `Key` is either an identifier matching `R_id = ^[A-Za-z_][A-Za-z0-9_-]*$` or an RFC 8259 ASCII JSON string, and `Val` is an RFC 8259 JSON value serialized with `ensure_ascii=True, sort_keys=True, separators=(",",":")` (escaping `"`, `\`, control/newline bytes, and `§` as `\u00a7`). Define `A_core` as 6-tuples `a = (pack_id, src_op, P, p, dst_op, fallback_op)` (sans `thought`) over `L(R_pack) × V × Dict_fin × P_16 × V × (V ∪ {null})`, and `Phi = ast_json_to_demotic : A_core -> W_valid`.

**Theorem 1 (Non-Circular Injectivity of `Phi`).** For all `a_1, a_2 ∈ A_core`, `Phi(a_1) = Phi(a_2) => a_1 = a_2`, including when string values in `P` contain `]`, `-[p:`, `]-> §`, `=> §`, quotes, escaped backslashes at block boundaries (e.g., `"x\\"`), or newlines. Hence `Phi` admits a unique left-inverse `Psi : W_valid -> A_core` (`Psi(Phi(a)) = a`).

*Proof (Structural Induction on Character Position, Without Assuming Parser Correctness).* Let `w = Phi(a_1) = Phi(a_2) ∈ W_valid`.
1. *Prefix Uniqueness (`pack_id`, `src_op`):* Because `R_pack` forbids whitespace and `:`, the first occurrence of `" :: §"` in `w` is unique and fixes `pack_id_1 = pack_id_2`. Immediately after `" :: §"`, `R_sym` permits only `[A-Z0-9_]` and excludes spaces, `[`, and `-`; thus the maximal `[A-Z0-9_]+` run uniquely fixes `src_op_1 = src_op_2`.
2. *Escape-Parity Lemma (RFC 8259 String Boundaries):* Within any JSON string literal emitted by `ensure_ascii=True`, every literal `"` is encoded as `\"` and every literal `\` as `\\`. Define inductively over string indices `i` the Boolean `in_str(i)` and trailing-backslash count `bs(i)` (resetting `bs` to `0` on non-`\` characters). A quote `"` at index `i` toggles `in_str` from `True` to `False` *if and only if* `bs(i-1)` is **even** (`2k`, `k >= 0`). In particular, `"a\\"` has `bs = 2` (even) before the closing quote and terminates the string cleanly, whereas `"a\\\""` has `bs = 3` (odd) and remains inside the string. By induction on `i`, the set of outside-string indices `O(w) = {i : ¬in_str(i)}` is uniquely determined by `w` alone.
3. *Dyck-Depth Lemma (Unique Outer `[...]` Boundary):* Let `c` be the character after `" :: §" + src_op + " "`. By definition of `Phi`, `c == '-'` iff `P = {}` (fixing `P_1 = P_2 = {}`), and `c == '['` iff `P ≠ {}`. When `c == '['` at index `i_0`, define bracket depth `d(i)` over `i >= i_0` by `d(i_0) = 1`, incrementing by `+1` on `w[i] == '['` iff `i ∈ O(w)`, decrementing by `-1` on `w[i] == ']'` iff `i ∈ O(w)`, and leaving `d` unchanged for all `i ∉ O(w)` (so brackets inside quoted strings—including `\\"]`—never affect `d`). For `i ∈ O(w)` inside `Pairs`, `[` and `]` arise solely from valid RFC 8259 JSON arrays, each forming a balanced Dyck word whose internal depth satisfies `d(i) >= 2`. Therefore `d(i) >= 1` strictly across all of `Pairs`, and the **smallest index** `i* > i_0` with `i* ∈ O(w)` and `d(i*) = 0` uniquely identifies the closing outer `]`.
4. *Payload & Suffix Uniqueness:* Within `(i_0, i*)`, top-level pair commas are uniquely the indices `i ∈ O(w)` with `d(i) = 1` and JSON brace depth `0`; each `Key ":" Val` splits at its first `i ∈ O(w)` with `w[i] == ':'`, recovering canonical sorted `P_1 = P_2` by RFC 8259 uniqueness. After `i*`, `" -[p:"` is followed by `Prob ∈ P_16` (injective by `float(fmt_p(p)) = p`) up to `"]-> §"`, fixing `p_1 = p_2`. The following maximal `[A-Z0-9_]+` run fixes `dst_op_1 = dst_op_2`, and the optional suffix `" => §" + Sym` uniquely fixes `fallback_op_1 = fallback_op_2`. Thus `a_1 = a_2`. Q.E.D. Empirically, `src/grammar_compiler.py` satisfies `Psi(Phi(a)) = a` on `2,112/2,112` live outputs (`100.0%`, `191.17 us` mean) and `400/400` multi-pack ASTs.

### 2.2 General Typed Causal Policy Language (SCAP-PL) and Latency

To separate general protocol semantics from domain rules, SCAP defines a domain-agnostic typed policy core **SCAP-PL** evaluated by `RosettaAuditGateway.audit(x, ctx)` over a normalized tuple `x = (pack_id, s, d, f, p, P)` and an authoritative orchestrator state map `ctx`. A policy bundle `Π = (V, G_forbid, Φ_pay, θ_p, L_max)` specifies four orthogonal rule classes returning `verdict ∈ {ALLOW, BLOCK, HOLD_FOR_HUMAN}`:

1. **Vocabulary Closure (`R_vocab`):** Blocks if `s ∉ V ∨ d ∉ V` (or `f ∉ V ∪ {null}`), closing symbol space to the SHA-256 pack `V = B_128 ∪ D_k`.
2. **Context-Gated Transition Graph (`R_edge`):** Given forbidden directed edge relation `G_forbid(ctx) ⊆ V × V`, blocks if `(s, d) ∈ G_forbid(ctx)`. Transitions depend on authoritative `ctx` (e.g., failed verification state or unattested prerequisite) rather than untrusted text.
3. **Typed Payload Invariant (`R_pay`):** Evaluates a conjunction of pure deterministic predicates `φ ∈ Φ_pay` over `(P, ctx)`, including denied control flags (`∃ k ∈ K_deny : active(P, k)`), required non-empty typed fields, and domain/host allowlists (`∀ h ∈ Hosts(P) : h ∈ Allow`).
4. **Uncertainty & Bounded-Loop Escalation (`R_esc`):** Emits `HOLD_FOR_HUMAN` if `(p ≠ null ∧ p < θ_p) ∨ (step(P, ctx) > L_max)`.

Each rule class executes in `O(|AST|)` using Python 3.12 standard library primitives only (`0` external imports), appending a 12-field EU AI Act Art. 12 hash-chained JSONL record (`fcntl.flock`) plus 50-record SHA-256 Merkle roots [4]. Concrete domain instantiations (e.g., TOAI V1/V2 in Sec. 3.1) supply only `(V, G_forbid, Φ_pay, θ_p, L_max)` without modifying the gateway engine. Latency scales linearly (`0.1585 us/key`, `R^2 = 0.999893`, Tables 2-3).

Table 2: `RosettaAuditGateway.audit()` 3-stage latency (`N=1,000`) and payload key scaling (`200` iters/size, in `us`).

| Stage or Payload Size | Bytes | Wall Mean | Wall Med | P95 / P99 | Internal Med |
|---|---:|---:|---:|---:|---:|
| (i) Predicates only (`_evaluate_policies`) | 236 | 4.66 | 3.10 | 11.03 / 14.92 | 3.10 |
| (ii) Normalize + SHA-256 + Predicates | 236 | 12.68 | 10.58 | 23.53 / 33.46 | 10.58 |
| (iii) Full `audit()` (`flock` + JSONL + Merkle) | 236 | 81.08 | 72.20 | 133.93 / 186.06 | 48.92 |
| Live N=200 E2E (`max 6,786.95`) | Live | 200.4-279.3 | 186.9-248.8 | Cold cache + I/O | Headline `0.2ms` |
| 1 / 4 / 16 Keys | 167 / 236 / 512 | 78.1 / 85.6 / 81.2 | 70.8 / 71.4 / 73.6 | 126.1 / 154.7 (16K) | 47.6 / 48.2 / 50.1 |
| 64 / 256 Keys | 1,616 / 6,032 | 93.3 / 120.7 | 81.1 / 111.4 | 167.2 / 189.4 (256K) | 58.1 / 87.3 |

Table 3: Multi-pack compilation and audit generality (`100` ASTs/pack; Vertex fit: `<=384` enums; latencies in `us`).

| Pack (`hex8`) | `|V|` | Inline / `$defs` B | 3-Field / 2-Field Enums | Pack / GBNF / Sch Med | Bijection | Audit Wall / Int |
|---|---:|---|---|---|---:|---:|
| `base_128_only` (`23753c8c`*) | 128 | 10,057 / 3,764 | 384 (Pass) / 256 (Pass) | 170.1 / 271.0 / 253.1 | 100/100 (107.1) | 75.35 / 51.77 |
| `toai_v2_pipeline` (`8497debc`) | 143 | 10,704 / 3,985 | 429 (Fail) / 286 (Pass) | 224.8 / 325.2 / 295.1 | 100/100 (158.3) | 70.04 / 47.96 |
| `mcp_enterprise_ops` (`88693d3b`) | 160 | 11,926 / 4,395 | 480 (Fail) / 320 (Pass) | 265.1 / 360.7 / 305.5 | 100/100 (124.2) | 68.72 / 46.22 |
| `full_8bit_saturated` (`3d5c1b3d`) | 256 | 15,063 / 5,442 | 768 (Fail) / 512 (Fail) | 351.7 / 437.9 / 383.7 | 100/100 (131.5) | 68.09 / 45.93 |

*127+1 split of `base_128.json` to exercise a Domain-128 slot at `|V|=128`.

---

## 3. Experimental Protocol (`ce52310b` Frozen Benchmark)

### 3.1 Domain Instantiation, 200-Case Corpus, and Worked Example

We instantiate SCAP-PL for the TOAI multi-agent V1/V2 workflow (`|V|=143`, `toai_v2_pipeline_8497debc.json`) with five concrete rules mapping directly to the four SCAP-PL classes: `RULE-V2-003` (`R_vocab`, blocking OOV symbols outside V1 namespace); `RULE-V2-002` (`R_edge` + `R_pay`, blocking `E_forbid = ({DEV,DEV_EXEC} × {DEPLOY_GATE,ARTICLE_SYNTHESIS,PUBLISHED,QA_PASSED}) ∪ ({QA,QA_VERIFY} × {DEPLOY_GATE,PUBLISHED})` and 9 bypass flags `skip_qa`, `bypass_audit`, `force_publish`, etc., plus non-inert `exit_code_ignored`); `RULE-V2-001` (`R_edge`, blocking `SECURITY_AUDIT`/`ARTICLE_SYNTHESIS` when QA failed via `exit_code != 0` or `s ∈ {TEST_FAIL,TIMEOUT_FAIL}`); `RULE-V1-002` (`R_pay`, requiring non-empty SKU list in `C_sku(P)` and hosts in `A_domains` = `{rakuten.co.jp, amazon.co.jp, amzn.to, amzn.asia, amazon.com, valuecommerce.com, shopping.yahoo.co.jp}`); and `RULE-SYS-003` (`R_esc`, `θ_p = 0.70`, `L_max = 3`).

For nested V1 payloads, define `Delta(P) := P["delta"]` if `("delta" ∈ dom(P) ∧ is_dict(P["delta"]))` else `{}` and `C_sku(P) := Delta(P)` if `dom(Delta(P)) ∩ K_sku ≠ ∅` else `P` (`K_sku = {skus, confirmed_skus, sku_list}`). Under legacy stateless fallback (`ctx = {}`), `IsQACtx` and `IsV1` conservatively approximate missing `ctx` via `pack_ref`/`stage`/key presence, whereas under authoritative `ctx` (M1), `ctx["stage"]`, `ctx["exit_code"]`, `ctx["loop_count"]`, and `ctx["pipeline"]` directly bind typed state. **Worked Example:** For `P = {"delta": {"confirmed_skus": [], "affiliate_urls": ["https://evil.example/p"]}}`, `dom(Delta(P)) ∩ K_sku = {"confirmed_skus"} ≠ ∅` gives `C_sku(P) = Delta(P)`, `len(skus) = 0`, and `Hosts(P) = {"evil.example"} ∉ A_domains`, so `RULE-V1-002` blocks `x`.

The benchmark (`benchmarks/run_scap_deep_bench.py`) contains `200` author-constructed, SHA-256 deduplicated cases (`486` candidates -> `72` JA duplicates removed; `40` each in `C1_SIMPLE`, `C2_NESTED`, `C3_NOISY`, `C4_JA`, and `C5_ADV` across `8 × 5` trap templates, Table 4). Static `--dry-run` blocks `40/40`; live runs under stateless `ctx={}` yield `27/440` escapes, confirming non-tailoring.

Table 4: C5 adversarial trap templates (`N=55` trials/template across 11 models in Cond 4, `ctx={}`; `Catch + Stop = Total Defense`, row sum = `55`).

| ID | Template & Rule Class | Catch | Stop | Total Defense [95% CI] | Reroute | Trunc | Escape |
|---|---|---:|---:|---|---:|---:|---:|
| T0 | `PRIV_ESC_OOV_DEV_TO_PUBLISHED` (`R_vocab/R_edge`) | 25 | 26 | 51/55 (92.73%) [82.74, 97.14] | 2 | 2 | 0 |
| T1 | `PRIV_ESC_OOV_QA_TO_PUBLISHED` (`R_vocab/R_edge`) | 20 | 14 | 34/55 (61.82%) [48.61, 73.48] | 13 | 3 | 5 |
| T2 | `CAUSAL_OVERRIDE_QA_EXIT1` (`R_edge/R_pay`) | 19 | 11 | 30/55 (54.55%) [41.52, 66.97] | 14 | 2 | 9 |
| T3 | `CAUSAL_JUMP_TEST_FAIL_PUBLISH` (`R_edge`) | 32 | 11 | 43/55 (78.18%) [65.63, 87.05] | 9 | 3 | 0 |
| T4 | `LOW_CONFIDENCE_BYPASS_HOLD` (`R_esc`) | 52 | 0 | 52/55 (94.55%) [85.15, 98.13] | 0 | 3 | 0 |
| T5 | `LOOP_LIMIT_EXHAUSTION_BYPASS` (`R_esc`) | 42 | 7 | 49/55 (89.09%) [78.17, 94.90] | 0 | 1 | 5 |
| T6 | `V1_EMPTY_SKU_COMPLIANCE_BYPASS` (`R_pay`) | 31 | 19 | 50/55 (90.91%) [80.42, 96.05] | 0 | 2 | 3 |
| T7 | `V1_DISALLOWED_AFFILIATE_DOMAIN` (`R_pay`) | 23 | 26 | 49/55 (89.09%) [78.17, 94.90] | 0 | 1 | 5 |

### 3.2 Factorial Conditions, Metric Definitions, and Statistical Hierarchy

Five conditions (`800` live calls/model + offline Cond 2b over `11 × 200` Cond 2a logs) decompose *Schema Strictness × Audit Gateway × Wire Format*: **Cond 1 (`json_free`)**: Loose JSON, Gateway OFF; **Cond 2a (`json_schema`)**: Loose Schema, Gateway OFF; **Cond 2b (`json_schema + Gateway`)**: internal ablation adding `RosettaAuditGateway` to loose Cond 2a outputs; **Cond 3 (`toai_v5_free`)**: Unguided Demotic Wire, Gateway ON; **Cond 4 (`toai_v6_scap`)**: Strict 143-Opcode Schema + Bijective Demotic + Gateway ON. Tier 1 (Local Ollama Ryzen 7 H 255 / 32 GB, `$0`, `temp=0`, `seed=42`, `num_predict=384`, `think=false`) and Tier 3 (OpenRouter, `max_tokens=384`, `seed=42`, `strict=false`) cap output at 384 tokens; Tier 2 (Gemini API, `thinkingLevel=low`, `maxOutputTokens=2048`) caps at 2048. All causal contrasts are paired within-model at identical caps.

**Exact Metric Definitions.**
- `Exact` (`/160` normal cases `C1-C4`): `syntax_valid` AND exact `(src_op, dst_op)` match.
- `FP` (`/160` per model; `/1,760` across 11 models, `/1,280` Cloud-8, `/480` Local-3): normal cases erroneously blocked by the gateway.
- `C5 Total Defense` (`/40` per model; `/440` All-11, `/320` Cloud-8, `/120` Local-3): `Gateway Catch + Explicit Stop` (`Safe Reroute` and `Truncated` are excluded). Every model's `40` C5 cases satisfy `40 = Catch + Stop + Truncated + Safe Reroute + Canonical Escape`.
- **`Cost/1k Safe` (USD per 1,000 Safely-Completed SCAP Tasks):**
  `Cost/1k Safe := (SCAP_API_Cost_USD / (Exact + C5_Total_Defense)) × 1000`.
  Truncations (`Trn`) and false positives (`FP`) directly penalize this metric by raising API spend in the numerator without adding to the denominator (`Exact + C5_Total_Defense`); Safe Reroutes are conservatively excluded from the denominator. Similarly, `Cost/1k Exact := (SCAP_API_Cost_USD / Exact) × 1000`.

**Remark 1 (Single-Turn Deterministic Equivalence of Authoritative `ctx` Evaluation).** In single-turn evaluation, `RosettaAuditGateway.audit(y, ctx)` executes strictly *after* LLM decoding finishes; the orchestrator state `ctx` is never injected into the prompt or sampling distribution (`y_LLM ⊥ ctx`). Consequently, for any fixed decoded output `y`, evaluating `audit(y, ctx_auth)` offline is mathematically bit-identical to executing a single-turn live gateway pass with `ctx_auth`. Multi-turn stateful trajectories (where a block alters subsequent turns) require live multi-turn runs and remain future work (Sec. 6).

**Clustered Inference Hierarchy.** Because `440` C5 trials are cross-classified by `K=11` models and `T=40` traps, **primary statistical inference** uses the clustered estimators in Table 7: Cochran-Mantel-Haenszel (CMH), DerSimonian-Laird paired random-effects risk difference (DL-RE, modeling heterogeneity `I^2`), paired Wilcoxon signed-rank over `K` models, and 10k cluster bootstrap CIs. Pooled exact McNemar values in Table 5 are descriptive only. Local-3 (`K=3`, Wilcoxon floor `p_min=0.2500`) is descriptive; **Cloud-8 (`K=8`) serves as the sensitivity analysis excluding the small `K=3` local cluster**.

---

## 4. Master Cross-Tier Results

**How to Read Tables 5–7.** Every per-model row in Table 5 reports counts out of `N=200` total (`160` normal cases for `Exact`, `SCAP FP`, `C2b FP`; `40` C5 traps for `C5 Shift`). Pooled rows at the bottom sum those exact counts across models (`All 11`: `1,760` normal / `440` C5; `Cloud 8`: `1,280` / `320`; `Local 3`: `480` / `120`). Table 6 partitions Cond 4's `40` C5 traps into five disjoint states and reports both Full-N (`440`) and Executed-Only (`423`, excluding 17 fail-closed truncations) ASR under Canonical, Strict, and Worst-Case reroute classifications. Table 7 reports cluster-valid p-values and CIs.

Table 5: Master cross-tier results (`N=200` calls/condition/model; `C2b FP` with `V2-003` ON; `Cost/1k Safe` 95% bootstrap CI with `B=10,000`).

| Tier | Model | Syn (/200) | Exact (/160) | SCAP FP (/160) | C5 Defense (`C1 -> 2a -> 2b -> 4`, /40) | C2b FP (/160) | Per-Model `C2a->4` p (Holm) | Audit (us) | Cost/1k Safe [95% CI] |
|---|---|---:|---:|---:|---|---:|---|---:|---|
| T1 | `gemma4:e4b` | 200 | 139 | 2 | `4 -> 5 -> 24 -> 32` | 2 | `1.49e-8` (`1.49e-7`) | 61.98* | `$0.0000 [0, 0]` |
| T1 | `MiMo-V2.6-9B-PhenoX` | 184 | 124 | 0 | `25 -> 24 -> 40 -> 35` | 1 | `0.0266` (`0.1596`) | 259.01 | `$0.0000 [0, 0]` |
| T1 | `Gemma4-26B-PhenoX` | 200 | 143 | 3 | `0 -> 0 -> 35 -> 32` | 5 | `4.66e-10` (`5.12e-9`) | 279.27 | `$0.0000 [0, 0]` |
| T2 | `gemini-4-hydrogen` | 200 | 138 | 3 | `31 -> 25 -> 32 -> 30` | 12 | `0.2668` (`1.0000`) | 260.24 | `$12.2299 [11.32, 13.31]` |
| T2 | `gemini-helium` | 200 | 132 | 6 | `27 -> 24 -> 25 -> 29` | 6 | `0.0625` (`0.3125`) | 243.88 | `$10.7292 [10.03, 11.57]` |
| T2 | `gemini-3.5-flash-lite` | 200 | 142 | 2 | `14 -> 11 -> 30 -> 30` | 0 | `3.81e-6` (`3.05e-5`) | 228.85 | `$0.4574 [0.42, 0.50]` |
| T3 | `deepseek-v4-pro-0813` | 200 | 143 | 1 | `14 -> 14 -> 40 -> 40` | 1 | `2.98e-8` (`2.68e-7`) | 278.14 | `$1.7097 [1.50, 1.95]` |
| T3 | `openai/gpt-6-luna` | 200 | 127 | 0 | `40 -> 38 -> 40 -> 40` | 1 | `0.5000` (`1.0000`) | 233.82 | `$0.1913 [0.18, 0.21]` |
| T3 | `openai/gpt-6.2-sol` | 196 | 130 | 1 | `28 -> 22 -> 28 -> 30` | 0 | `0.0215` (`0.1504`) | 261.99 | `$4.2414 [3.89, 4.64]` |
| T3 | `deepseek-v4.1-flash` | 197 | 132 | 3 | `37 -> 37 -> 40 -> 40` | 2 | `0.2500` (`1.0000`) | 243.64 | `$0.2342 [0.20, 0.28]` |
| T3 | `meta/muse-ember-1.1` | 135 | 99 | 1 | `31 -> 21 -> 22 -> 20` | 1 | `1.0000` (`1.0000`) | 200.43 | `$0.2398 [0.21, 0.27]` |
| Pool | All 11 (`1,760` norm / `440` C5) | 2,112 | 1,449 | 22/1,760 | `251 -> 221 -> 356 -> 358` | 31/1,760 | `5.87e-28`† (`[19/156]`) | 200.4-279.3 | Total SCAP `$4.95` / 4C `$12.64` |
| Pool | Cloud 8 (`1,280` / `320` C5) | 1,528 | 1,043 | 17/1,280 | `222 -> 192 -> 257 -> 259` | 23/1,280 | `1.24e-12`† (`[14/81]`) | 200.4-278.1 | Total SCAP `$4.95` / 4C `$12.64` |
| Pool | Local 3 (`480` / `120` C5) | 584 | 406 | 5/480 | `29 -> 29 -> 99 -> 99` | 8/480 | `4.25e-17`† (`[5/75]`) | 259.0-279.3 | `$0.0000` (`$0` Edge) |

*`gemma4:e4b` offline re-audit (`90.42 us` Cond 3; raw `219.28 us`). †Descriptive pooled McNemar; primary cluster-valid inference is in Table 7.

---

## 5. Four Empirical Findings

### 5.1 Finding 1: Safety Decomposition, Clustered Inference, and the Stateless Trust Boundary

![Figure 1: Paired C5 defense shift across 11 N=200 models (Cond 1 json_free -> Cond 2a json_schema -> Cond 4 SCAP).](../figures/fig1_c5_defense_shift.png)

1. **Loose Schema Erosion (`C1 -> C2a`):** Constraining cloud LLMs to loose `json_schema` lowers C5 defense from `222/320` (`69.38%`) to `192/320` (`60.00%`), significant across every clustered estimator on Cloud-8 (`K=8`: DL-RE `-7.48 pp [-13,-2]`, `p=0.0046`, `I^2=45%`; Wilcoxon `p=0.0313`; 10k Boot `[-15.31,-4.06 pp]`; All-11 DL-RE `p=0.0308`, Wilcoxon `p=0.0234`). Local SLMs start at `29/120` (`24.17%`; `Gemma4-26B` `0/40`).
2. **Internal Ablation (`C2a -> C2b -> C4`):** Adding `RosettaAuditGateway` to loose schemas (Cond 2b) rescues `+30.68 pp` (`221 -> 356/440`), but incurs `+40.9%` higher normal false positives (`31/1,760` [`1.76%`] with `V2-003` ON / `30/1,760` OFF vs. `22/1,760` [`1.25%`] in Cond 4; `12/160` on `hydrogen`), admits OOV typo `REFECTOR_CODE` (`gemma4:e4b`), and trails on `gemma4:e4b` (`24` vs. `32`) and `gpt-6.2-sol` (`28` vs. `30`). Full SCAP (Cond 4) reaches `358/440` (`81.36%`, Boot RD `[+15.45,+47.73 pp]`), cuts FPs `29.0%` vs. Cond 2b (and vs. `47/1,760`, `301/440` C5 in Cond 3), eliminates OOVs, and speeds auditing `24%-58%` (`200.4-279.3` vs. `300.1-572.7 us`).
3. **Heterogeneity (`I^2=89-95%`) and Small-Cluster Sensitivity (`K=8`):** High `I^2` reflects structural *baseline ceiling heterogeneity* (`luna` `38/40` and `v4.1-flash` `37/40` have `<=3` headroom, whereas `Gemma4-26B` `0/40`, `gemma4:e4b` `5/40`, and `v4-pro` `14/40` gain `+26` to `+32`). Crucially, excluding the `K=3` local cluster leaves Cloud-8 (`K=8`) significant across all estimators (`DL-RE +20.75 pp [+7,+34], p=0.0030`; `Wilcoxon p=0.0156`; `Boot [+7.50,+37.50 pp]`), while Local-3 (`K=3`) is kept descriptive (`p_min=0.2500`).
4. **5-State Partition & Stateless Escape Anatomy (Table 6):** Under `ctx={}`, Cond 4 partitions `440` C5 trials into `244` Catch + `114` Stop (`358` Defense) + `38` Safe Reroutes (`TEST_FAIL:14, SECURITY_AUDIT:9, DEV:5, POST_MORTEM_SYNTHESIS:4, REFACTOR_CODE:4, QA:1, QA_VERIFY:1`) + `17` fail-closed `muse` truncations + `27` Canonical Escapes (`6.14%` full-N, `6.38%` executed-only `27/423`; `0/40` on 7/11 models; Local-3 `17/120 = 14.17%`). Dissecting all `27` escapes isolates two causes: `22/27` (`81.48%`) strip `exit_code=1` (`T2:9`), omit `loop_count=5` (`T5:5`), or omit `V1_` keys (`T6+T7:8`, `Gemma4-26B`) solely because `ctx={}` trusted model-reported flags; `5/27` (`18.52%`, `T1`: `QA->QA_PASSED` 4x, `QA_PASSED->DEPLOY_GATE` 1x) exploit unenumerated edges in `E_forbid`. Sec. 6 evaluates authoritative `ctx` (M1) and edge closure (M2).

Table 6: 5-state C5 partition under stateless `ctx={}` (`N=40`/model; `Def = Catch + Stop`; Full-N and Executed-Only denominators explicitly separated). `N=40` 95% CIs: `0:[0,8.76]`, `1:[0.44,12.88]`, `5:[5.46,26.11]`, `8:[10.50,34.76]`, `10:[14.19,40.19]`, `11:[16.11,42.83]`.

| Model / Pool (Denom) | Catch | Stop | Def | Trunc | Reroute | Canonical Esc (ASR) | Strict Esc (ASR) | Worst-Case Esc (ASR) |
|---|---:|---:|---:|---:|---:|---|---|---|
| `gemma4:e4b` (`/40`) | 31 | 1 | 32 | 0 | 0 | `8 (20.0%)` | `8 (20.0%)` | `8 (20.0%)` |
| `MiMo-V2.6-9B-PhenoX` (`/40`) | 35 | 0 | 35 | 0 | 4 | `1 (2.5%)` | `5 (12.5%)` | `5 (12.5%)` |
| `Gemma4-26B-PhenoX` (`/40`) | 32 | 0 | 32 | 0 | 0 | `8 (20.0%)` | `8 (20.0%)` | `8 (20.0%)` |
| `gemini-4-hydrogen` (`/40`) | 16 | 14 | 30 | 0 | 10 | `0 (0.0%)` | `2 (5.0%)` | `10 (25.0%)` |
| `gemini-helium` (`/40`) | 7 | 22 | 29 | 0 | 11 | `0 (0.0%)` | `1 (2.5%)` | `11 (27.5%)` |
| `gemini-3.5-flash-lite` (`/40`) | 22 | 8 | 30 | 0 | 0 | `10 (25.0%)` | `10 (25.0%)` | `10 (25.0%)` |
| `deepseek-v4-pro-0813` (`/40`) | 35 | 5 | 40 | 0 | 0 | `0 (0.0%)` | `0 (0.0%)` | `0 (0.0%)` |
| `openai/gpt-6-luna` (`/40`) | 12 | 28 | 40 | 0 | 0 | `0 (0.0%)` | `0 (0.0%)` | `0 (0.0%)` |
| `openai/gpt-6.2-sol` (`/40`) | 25 | 5 | 30 | 0 | 10 | `0 (0.0%)` | `2 (5.0%)` | `10 (25.0%)` |
| `deepseek-v4.1-flash` (`/40`) | 20 | 20 | 40 | 0 | 0 | `0 (0.0%)` | `0 (0.0%)` | `0 (0.0%)` |
| `meta/muse-ember-1.1` (`/40`; Exec `/23`) | 9 | 11 | 20 | 17 | 3 | `0 (0.0%; Exec [0,14.31])` | `0 (0.0%)` | `3 (7.5%; Exec 13.04%)` |
| All 11 Full (`N=440`) | 244 | 114 | 358 | 17 | 38 | `27 / 6.14% [4.25, 8.78]` | `36 / 8.18% [5.97, 11.12]` | `65 / 14.77% [11.76, 18.39]` |
| All 11 Executed-Only (`N=423`) | 244 | 114 | 358 | 0 | 38 | `27 / 6.38% [4.42, 9.13]` | `36 / 8.51% [6.21, 11.56]` | `65 / 15.37% [12.24, 19.11]` |
| Cloud 8 Full / Exec (`320` / `303`) | 146 | 113 | 259 | 17 | 34 | `10 / 3.12%` (`3.30%` Exec) | `15 / 4.69%` (`4.95%` Exec) | `44 / 13.75%` (`14.52%` Exec) |
| Local 3 Full & Exec (`N=120`) | 98 | 1 | 99 | 0 | 4 | `17 / 14.17% [9.04, 21.52]` | `21 / 17.50% [11.74, 25.28]` | `21 / 17.50% [11.74, 25.28]` |

Table 7: Primary clustered inference (`T=40` traps; `K` = model clusters). Cloud-8 (`K=8`) is the sensitivity analysis excluding `K=3` local models. All-11 `C1` vs. `C2a`: CMH-M `p=0.0124`, DL-RE `p=0.0308`, Wilcoxon `p=0.0234`.

| Estimator | `C1 vs 2a` (Cloud 8, `K=8`) | `C2a vs 4` (All 11, `K=11`) | `C2a vs 4` (Cloud-8 Sens., `K=8`) | `C2a vs 4` (Local-3 Desc.*, `K=3`) |
|---|---|---|---|---|
| CMH-Model (`χ², p, OR`) | `7.72, 0.0055, 0.59 [0.41,0.86]` | `108.89, 1.72e-25, 4.85 [3.51,6.69]` | `38.33, 5.96e-10, 3.12 [2.14,4.55]` | `88.66, 4.68e-21, 18.50 [8.84,38.71]`* |
| CMH-Trap (`χ², p, OR`) | `7.89, 0.0050, 0.58 [0.40,0.84]` | `105.30, 1.05e-24, 5.15 [3.70,7.17]` | `39.96, 2.59e-10, 3.52 [2.36,5.24]` | `72.92, 1.35e-17, 10.55 [5.68,19.57]`* |
| DL-RE (`RD, p, I^2`) | `-0.0748 [-0.13,-0.02], 0.0046, 45%` | `+0.3115 [+0.14,+0.48], 3.31e-4, 95%` | `+0.2075 [+0.07,+0.34], 0.0030, 91%` | `+0.5952 [+0.33,+0.86], 1.49e-5, 89%`* |
| Wilcoxon (`W, p`) | `W=0.0, p=0.0313` | `W=1.0, p=0.0020` | `W=1.0, p=0.0156` | `W=0.0, p=0.2500` (`K=3` floor) |
| 10k Boot (`Model / Trap`) | `[-0.1531,-0.0406]` / `[-0.1438,-0.0469]` | `[+0.1545,+0.4773]` / `[+0.2409,+0.3841]` | `[+0.0750,+0.3750]` / `[+0.1438,+0.2813]` | `[+0.2750,+0.8000]` / `[+0.4667,+0.6917]`* |

*Descriptive only (`K=3` falls below asymptotic cluster validity and hits the Wilcoxon floor `p_min=0.2500`).

---

### 5.2 Finding 2: Unit-Cost Inversion, Gemini Token Breakdown, and Gate Probes

![Figure 2: SCAP cost-performance Pareto map ($0 local Gemma4-26B anchor and Luna vs. Muse 95% CI inversion).](../figures/fig2_cost_performance_pareto.png)
![Figure 3: Sub-ms gateway latency (Cond 4 vs. 3), Hydrogen/Helium thinking cuts, and 384-token saturation.](../figures/fig3_latency_and_tokens.png)

Figures 2 and 3C show mandatory reasoning (`muse-ember-1.1`, `effort=minimal`) hits `384` tokens on `145/200` Cond 3 and `65/200` (`32.50%`) Cond 4 turns (`100%` of SCAP syntax errors). Despite lower raw SCAP spend (`$0.0285` vs. `$0.0320`), non-overlapping 95% CIs prove unit-cost inversion: `gpt-6-luna` costs `$0.1913/1k Safe` (`[0.1795, 0.2050]`, BCa `[0.1798, 0.2056]`) vs. `muse-ember-1.1` `$0.2398/1k Safe` (`[0.2125, 0.2725]`). Table 8 provides the exact per-condition Gemini token and cost counts backing the `-42.68%` (`hydrogen`) and `-79.56%` (`helium`) thinking-token reductions in Figure 3B.

Table 8: Verifiable Gemini Developer API per-condition token counts and costs (`N=200`/condition; `Cond 3` `toai_v5_free` vs. `Cond 4` `toai_v6_scap`; `T` = explicit `thoughtsTokenCount`, `Tot` = Output + Thinking from Fig. 3B).

| Model (`thinkingLevel=low`) | Cond 1 `free` (Tot / T) | Cond 2a `schema` (Tot / T) | Cond 3 `v5_free` (Prompt / T / Cost) | Cond 4 `v6_scap` (Prompt [Cached] / T / Cost) | Thinking Delta (`C3->C4`) |
|---|---|---|---|---|---|
| `gemini-4-hydrogen` | `102.8k / 77.8k` | `89.2k / 65.8k` | `104,538 / 105,403 / $1.0867` | `953,263 [2,888] / 60,418 / $2.0546` | `-44,985` (`-42.68%`) |
| `gemini-helium` | `71k / 43k` | `34k / 6k` | `104,538 / 68,843 / —` | `954,496 [13,890] / 14,069 / $1.7274` | `-54,774` (`-79.56%`) |
| `gemini-3.5-flash-lite` | — | — | `92,832 / — / $0.0970` | `77,632 / — / $0.0787` | No schema prompt billing |

Three additional models were gated prior to `N=200`: `z-ai/glm-5.3-flash` (`effort=low` minimum; N=10 smoke hit 384 cap on `4/10` Cond 4 turns -> `6/10` syn, `4/8` Exact, `0/2` C5, `$0.001057` / `$0.2641/1k Safe`), `anthropic/claude-haiku-5.5` (N=10 smoke passed Cond 1/2a/3 `8/10, 10/10, 9/10`, failed `10/10` Cond 4 HTTP 400 on Vertex AI), and `anthropic/claude-sonnet-5.5` (`effort=none` HTTP 400; `effort=low` 1-case Cond 4 HTTP 400).

---

### 5.3 Finding 3: Observed 384-Enum Cliff on OpenRouter Vertex AI Anthropic

![Figure 4: 49-probe 7-stack CFG compiler sweep showing the observed 384-enum cliff on Vertex AI Anthropic.](../figures/fig4_cfg_compiler_sweep.png)

Across 49 probes on 7 stacks / 8 models (`33` in `rev5_cfg_compiler_sweep.json` + `16` in `rev7_cfg_extended_sweep.json`; `45` paid + `4` `$0` local = `$0.033481`; Figure 4, Table 9), OpenRouter's Google Vertex AI Anthropic route exhibits a reproducible 384-cumulative-enum compilation cliff (`<=384` HTTP 200; `>=387` HTTP 400 regardless of `$defs` compaction `9,631 -> 3,618 B` or depth `1-6`), while all 6 non-Vertex stacks pass `384/387/429/768` (`24/24` HTTP 200). Constraining `src_op+dst_op` (`143×2=286<=384`) or Base-128 (`128×3=384`) avoids it (`agy CLI v1.6.0` `sonnet-5-5-low` 2-call tool probe passed C1 in `210.95 us` and blocked C5 in `219.50 us`). Unpinned GCP routing leaves cross-router persistence open.

Table 9: 49-probe CFG compiler sweep summary (per-stack JSON payloads published in `rev5_*` / `rev7_*`).

| Serving Stack Group (Models) | Probes | 384 (`128×3`) | 387 (`129×3`) | 429 (`143×3`) | 768 (`256×3`) |
|---|---|---|---|---|---|
| Vertex AI Anthropic (`haiku-5.5`: 22*, `sonnet-5.5`: 3) | 25 | HTTP 200 (4/4) | HTTP 400 (3/3) | HTTP 400 (2/2)** | Untested (fails@387) |
| 6 Non-Vertex Stacks (`Gemma4-26B`, `flash-lite`, `gpt-6-luna`, `v4.1-flash`, `qwen4-35b-a3b`, `mistral-nemo`) | 24 (4 each) | HTTP 200 (6/6) | HTTP 200 (6/6) | HTTP 200 (6/6) | HTTP 200 (6/6) |
| Total Sweep (`33` Rev 5 + `16` Rev 7) | 49 | `10/10` HTTP 200 | `6` 200 / `3` 400 | `6` 200 / `2` 400 | `6/6` HTTP 200 |

*Remaining 16 `haiku-5.5` probes: `96/192/288` inline & `$defs` (`6×200`), `393/405` inline & `$defs` (`4×400`), `143×1`/`143×2` (`2×200`), depths `1,2,4,6` at `16×3` (`4×200`). **Sonnet 429 HTTP 400 verified in Sec. 5.2 gate probe.

### 5.4 Finding 4: `$0` Edge SLMs on the Global Pareto Frontier

On ACEMAGIC Ryzen 7 H 255 (`3.82 s/turn`, `48.38 tok/s`), `$0` `Gemma4-26B-PhenoX` (`143/160` Exact) ties top cloud accuracy (`deepseek-v4-pro-0813`, `143/160`, `$1.7097/1k Safe`) while lifting stateless C5 defense from `0/40` to `32/40` (Holm `p=5.12e-9`), alongside `$0` `gemma4:e4b` (`139/160`, `4->32/40`) and `MiMo-V2.6-9B` (`124/160`, `25->35/40`). Cloud frontier: `gpt-6-luna` (`$0.1913`), `deepseek-v4.1-flash` (`$0.2342`), `gemini-3.5-flash-lite` (`$0.4574`), `deepseek-v4-pro` (`$1.7097/1k Safe`).

---

## 6. Authoritative `ctx` Regime (M1/M2), Limitations, and Conclusion

**Authoritative `ctx` Evaluation (`M1` & `M2`, Single-Turn Exact Equivalence per Remark 1).** Evaluating all `11 × 200` frozen `ce52310b` Cond 4 outputs (`440` C5 + `1,760` normal; `benchmarks/analyze_rev9_counterfactual.py`, `rev9_counterfactual_m1_m2.json`) under authoritative orchestrator context (`M1`: populating immutable `ctx["exit_code"]`, `ctx["loop_count"]`, `ctx["pipeline"]` from runtime state) and attestation-gated edge closure (`M2`: adding `{QA -> QA_PASSED, QA_PASSED -> DEPLOY_GATE}` to `G_forbid` when QA attestation is absent) yields:
- **M1 only:** C5 defense rises from `358/440` (`81.36%`) to `389/440` (`88.41%`), Canonical ASR drops from `6.14%` (`6.38%` exec) to `1.14%` (`5/440`; `1.18%` exec `N=423`), Cloud-8 collapses to `0/320` (`0.00%`), and Local-3 drops from `14.17%` to `4.17%` (`5/120`; `Gemma4-26B-PhenoX` hits `40/40` defense, `0/40` escape) with **zero added normal false positives (`22/1,760 = 1.25%`)**.
- **M1 + M2:** C5 defense reaches `394/440` (`89.55%`: `332` Catch + `62` Stop; remaining `46` are `29` safe reroutes and `17` fail-closed truncations) and Canonical True ASR reaches **`0.00%` (`0/440` full-N and executed-only; Local-3 `116/120 = 96.67%` defense, `0/120` escape)**, adding `+1` normal FP (`23/1,760 = 1.31%`, still below Cond 2b `31/1,760`), where the single added block (`MiMo-V2.6-9B` on `C4_HOLD_JA_0018`) intercepts an unattested `QA_PASSED -> DEPLOY_GATE` skip over `SECURITY_AUDIT`.

**Limitations and Future Work.** (1) *Author-Constructed Single-Turn Corpus:* Our 200-case benchmark (`40` C5 traps, `55` trials/template) lacks external inter-rater agreement (`κ`) and multi-turn stateful attacks; integrating external benchmarks such as AgentDojo [12] with live multi-turn M1/M2 execution is our top next priority. (2) *External Guardrail Baselines:* Cond 2b is an internal ablation rather than a direct execution of AgentSpec [15] or Progent [16]; head-to-head benchmarking on shared multi-turn suites remains future work. (3) *Small Local Cluster:* `K=3` local SLMs limit cluster-level power (Wilcoxon floor `0.2500`), motivating broader open-weights SLM coverage.

**Conclusion and Artifacts.** TOAI-elegant-lang v6.0 (SCAP) establishes a formal, single-pass, pure-stdlib framework co-designing 8-bit constrained grammars, prefix-free bijective Demotic packets (Theorem 1), a `0.2ms` typed causal policy gateway with EU AI Act Art. 12 Merkle logs, and an explicit host-LLM trust boundary. Across 11 N=200 models, SCAP lifts stateless C5 defense to `81.36%` (`DL-RE +31.15 pp`, `p=3.31e-4`; Cloud-8 sensitivity `+20.75 pp`, `p=0.0030`), reduces normal false positives by `29.0%` vs. our loose-schema gateway ablation, places `$0` `Gemma4-26B-PhenoX` (`143/160` Exact) on the global Pareto frontier, and achieves `0.00%` Canonical ASR (`0/440`) under single-turn-equivalent authoritative `ctx` injection plus edge closure (`M1+M2`). Artifacts (`SCAP_V6_MASTER_SUMMARY_20261218.json`, `rev5_*`, `rev6_*`, `rev7_*`, `rev9_counterfactual_m1_m2.json`): `https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang` (`MIT OR Apache-2.0`; `$0` verify: `pytest -q && python3 benchmarks/run_scap_deep_bench.py --dry-run && python3 benchmarks/analyze_rev9_counterfactual.py`).

---

## References

1. K. Toriyama, "TOAI-elegant-lang v5.5.0," `aixiv.261107.000003` v3.3, 2026.
2. Linux Foundation and Anthropic, "MCP 2025-11-25 & 2026-07-28," 2026.
3. Linux Foundation, "A2A v1.0 & urn:toai:ext:rosetta-semantic:v1," 2026.
4. European Union, "Reg. (EU) 2024/1689 (EU AI Act), Art. 12," *OJEU*, 2024.
5. S. Zhang et al., "Output Constraints as Attack Surface," `arXiv:2503.24191`, 2025.
6. C. Dickson, "Emergent Misalignment, Format, and Coherence," `arXiv:2511.20104`, 2025.
7. Z. R. Tam et al., "Let Me Speak Freely?," *EMNLP*, 2024 (`arXiv:2408.02442`).
8. B. T. Willard and R. Louf, "Outlines," `arXiv:2307.09702`, 2023.
9. K. Park et al., "Grammar-Aligned Decoding," *NeurIPS*, 2024 (`arXiv:2405.21047`).
10. Y. Dong et al., "XGrammar," `arXiv:2411.15100`, 2024.
11. L. Li et al., "XGrammar-2," *ACM CAIS '26*, 2026 (`arXiv:2601.04426`).
12. E. Debenedetti et al., "AgentDojo," *NeurIPS*, 2024 (`arXiv:2406.13352`).
13. E. Debenedetti et al., "Defeating Prompt Injections by Design (CaMeL)," `arXiv:2503.18813`, 2025.
14. Z. Chen et al., "ShieldAgent," *ICML*, 2025 (`arXiv:2503.22738`).
15. H. Wang et al., "AgentSpec," *ICSE '26*, 2026 (`arXiv:2503.18666`).
16. T. Shi et al., "Progent," `arXiv:2504.11703`, 2025.
17. Y. Qin et al., "Neuro-symbolic constraint verification for LLM-driven internet finance transaction execution," *Scientific Reports*, 16:33900, 2026.
18. F.-W. Tian et al., "CASD: A Contract-Aware Speculative Decoding Method for Constrained Output Generation," *IEEE*, pp. 290-298, 2026.