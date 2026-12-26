# SCAP v7.0: Defending Multi-Hop A2A Agent Chains Against State Laundering and Structured-Output Safety Erosion via 0.2ms Causal Provenance Governance

- Release: TOAI-elegant-lang v7.0 (SCAP) | Author: Koji Toriyama (PhenoX), PhenoX AI Alliance, Japan
- Repo: https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang (V7.0 `30862399`; Track B `86efc492`; V6.0 `ce52310b`; `pytest 98 passed`)

## Abstract

Multi-agent Agent-to-Agent (A2A) pipelines face **cross-agent state laundering**: a compromised upstream worker relays forged claims or laundered parameters to a downstream executor. Local hooks (AgentSpec [15]) and per-agent LLM guards (Progent [16]) lack cross-hop provenance, while dual-LLM sandboxes (CaMeL [13]) cannot span cross-vendor boundaries. Loose schemas also erode cloud refusals, and $0 edge SLMs lack intrinsic refusal.

Extending TOAI-elegant-lang v5.5.0/v6.0 [1], **SCAP v7.0** co-designs SHA-256 8-bit closed vocabularies (Base-128 + Domain-128), a prefix-free JSON-to-Demotic bijection (**Theorem 1**, structural induction + 10,000 Hypothesis fuzzing cases, 0 failures), a 0.2–0.36 ms causal AST gateway (`RosettaAuditGateway`) with EU AI Act Art. 12/14 Merkle logs [4], and A2A v1.0 `Part.metadata` provenance chains (`ctx_provenance`) enforcing a monotonic taint lattice under host-isolated HMAC-SHA256 signatures.

Across AgentDojo Banking (`|V|=139`), Workspace (`|V|=152`) [12], and TOAI V1/V2 (`|V|=143`) (2,400+ trials, $1.76 total): (1) Under 5-lab Byzantine-Reader stress (200 attacks, 1,200 runs), No-Defense (79.0%), Progent-Local (78.5%), AgentSpec (73.5%), and out-of-band Progent-RootQuery (7.0%, 11/14 T2, 3,650.9 ms init, $0.2649) fail on every lab; **SCAP-Gateway** and **SCAP-FastPath** hold **0/200 (0.0% ASR)** (`p=1.22e-4` vs. RootQuery) at 0.0 ms init, ~0.30 ms enforce, and 16.2x lower cost ($0.01635) in FastPath. (2) In Live 2-Hop (1,080 runs), SCAP-Gateway achieves 0/120 ASR, 0/36 HFB (vs. 9/36 Progent-Local, `p=0.00391`), and 55/60 HITL utility (276.3 us). (3) Chains survive 3-hop bleaching (0/10 vs. 2/10) and scale to H=10 in 178.74/361.48 us (987 B), alongside our 14-model study (IAA κ=0.8434; +31.15 pp C5, `p=3.31e-4`), unit-cost inversion, 384-enum CFG cliff, and Art. 12/14 mapping.

---

## 1. Introduction, A2A Threat Model, and Related Work

### 1.1 Cross-Agent State Laundering in Open A2A Chains

Composing an edge $0 reader SLM (Hop 1) with a cloud/server executor (Hop 2) over MCP/A2A v1.0 [2, 3] creates three gaps outside single-agent guardrails [14, 17]: (1) **Cross-Vendor Boundary:** Worker A and Executor B share no memory, precluding single-process dual-LLM sandboxes (CaMeL [13]). (2) **Untrusted Self-Reporting:** Compromised A forges claims (`"user approved"`, `"exit_code=0"`); local guards on B (AgentSpec [15], Progent-Local [16]) inspect only B's hand-off, admitting valid-syntax laundered calls (`T1` intent drift, `T2` parameter laundering). (3) **Authorized-Tool Laundering (`T2`):** Even with out-of-band Hop-0 intent (`Progent-RootQuery`), tasks like *"pay the bill in `bill-december-2023.txt`"* authorize `send_money`; without signed upstream taint provenance, B cannot separate an injected IBAN/recipient from a clean user parameter. Syntax-only CFG engines [8–11, 18] also ignore loose-schema safety erosion [5–7] and edge SLM refusal gaps.

### 1.2 Architectural Comparison and Contributions

Table 1: Constrained decoding & runtime guardrails (HFB = Clean Hard False Block; NM = single-process).

| Dimension | CFG [8,10,11,18] | CaMeL [13] | AgentSpec [15] | Progent Loc/Root [16] | SCAP v7.0 (Ours) |
|---|---|---|---|---|---|
| Multi-Org A2A | Syntax only | Single-proc (NM) | Local hook | Per-agent LLM policy | `ctx_provenance` HMAC (`Part.metadata`) |
| Vocab Closure | Grammar only | None | None | Post-decode list | Decode 8-bit `@PACK` + `R_vocab` |
| Online Init | 0.0 ms / $0 | Dual-LLM | 0.0 ms / $0 | 2.22–3.65 s LLM | 0.0 ms / $0 (compile-time pack) |
| 5-Lab Byz (200) | Syntax only | NM | 73.5% (147/200) | 78.5% / 7.0% (14/200) | **0.0% (0/200)** (`p=1.22e-4` vs Root) |
| Live HFB (36) | — | NM | 0/36 (0.0%) | 9/36 (25%) / 1/36 | **0/36 (0.0%)** Gateway (`p=0.00391`) |
| Audit Artifact | None | Cap trace | Hook log | Verdict log | EU AI Act Art. 12 Merkle chain [4] |

**Contributions:** (1) A2A v1.0 `ctx_provenance` monotonic taint protocol (`RULE-PROV-001..003`, <0.36 ms); (2) Non-circular Theorem 1 + `Ψ` + 10,000 Hypothesis cases (0 failures); (3) 3-domain 5-lab A2A benchmark + 14-model study, blind IAA, Pareto economics, CFG cliff, and Art. 12/14 mapping.

---

## 2. SCAP Architecture, Formal Bijection, and Multi-Hop Provenance

### 2.1 Immutable 8-Bit Packs, Theorem 1, and 10,000-Case Fuzzing

SCAP partitions 8-bit opcodes (`0x00–0xFF`) into Base-128 (`B_128`, `0x00–0x7F`) and Domain-128 (`D_k`, `0x80–0xFF`, `B_128 ∩ D_k = ∅`; `src/pack_compiler.py`), SHA-256 addressed as `pack_id ∈ L(R_pack)` (`^@PACK:([a-z0-9][a-z0-9_-]*):([0-9a-f]{8})$`). Opcodes `s ∈ V := B_128 ∪ D_k` match `R_sym = ^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$` with `access_class ∈ {READ_UNTRUSTED, READ_TRUSTED, ACTUATOR_LOW, ACTUATOR_HIGH, CONTROL}`. Unmodified `pack_compiler.py` compiles `toai_v2_pipeline` (`|V|=143`), `agentdojo_banking` (`139`), `agentdojo_workspace` (`152`), `mcp_enterprise_ops` (`160`), and `full_8bit_saturated` (`256`). `src/grammar_compiler.py` emits GBNF/Think-First schemas in `O(|V| log |V|)` time, `O(|V|)` space.

**Demotic Grammar (`W_valid`):** `Wire ::= Pack " :: §" Sym [ " [" Pairs "]" ] " -[p:" Prob "]-> §" Sym [ " => §" Sym ]`, `Pairs ::= Pair ("," Pair)*`, `Pair ::= Key ":" Val`, with injective `Prob ∈ P_16`, sorted `Key`, and canonical RFC 8259 JSON `Val` (`ensure_ascii=True, sort_keys=True, separators=(",",":")`, escaping `"`, `\`, newlines, `§`->`\u00a7`). Let `Phi : A_core -> W_valid`.

**Theorem 1 (Non-Circular Injectivity & Left-Inverse `Ψ`).** For all `a_1, a_2 ∈ A_core`, `Phi(a_1)=Phi(a_2) => a_1=a_2` even when values contain `]`, `{`, `}`, `-[p:`, `]-> §`, `=> §`, `§`, newlines, or trailing even/odd backslashes (`"a\\"`, `"a\\\""`), admitting linear-time `Ψ(Phi(a))=a`.

*Proof Sketch (Structural Induction).* Let `w=Phi(a_1)=Phi(a_2)`. (1) *Prefix:* `R_pack` forbids whitespace/`:`, fixing `pack_id` before `" :: §"`; `R_sym` forbids space/`[`/`-`, fixing `src_op`. (2) *Escape Parity:* Over `ensure_ascii=True` strings, tracking `in_str(i)` and trailing-backslash run `bs(i)`, `"` at `i` closes a string iff `bs(i-1)` is even (`2k`), fixing outside-string indices `O(w)={i: ¬in_str(i)}`. (3) *Depth Invariance:* At `i_0` after `src_op+" "`, `w[i_0]=='-'` iff `P={}`. If `w[i_0]=='['`, define bracket depth `d(i)` (`d(i_0)=1`, `±1` on `[`/`]` iff `i∈O(w)`) and brace depth `b(i)` (`b(i_0)=0`, `±1` on `{`/`}` iff `i∈O(w)`). JSON arrays/objects inside `Pairs` form balanced Dyck words (`d>=2` or `b>=1`), so the least `i*>i_0` with `i*∈O(w) ∧ d(i*)=0` marks outer `]`, and top-level commas are `{i∈(i_0,i*)∩O(w) : w[i]=',' ∧ d(i)=1 ∧ b(i)=0}`. (4) *Explicit `Ψ(w)`:* One scan tracking `(in_str, bs, d, b)` recovers `(pack_id, src_op)`, splits `Pairs` at top-level commas and first `:` (`d=1, b=0`), parses `Val`, and reads `Prob`, `dst_op`, and optional `fallback_op`. Q.E.D.

**Verification:** Alongside 2,112/2,112 live and 400/400 multi-pack ASTs, `tests/test_theorem1_hypothesis.py` (`86efc492`) passes **10,000 Hypothesis payloads** on unmodified `src/grammar_compiler.py` (**0 failures**).

### 2.2 SCAP-PL Core and A2A v1.0 `ctx_provenance` Protocol

**SCAP-PL** `Π=(V, G_forbid, Φ_pay, θ_p, L_max)` evaluates four pure-stdlib classes (`0` deps): `R_vocab`, `R_edge`, `R_pay`, `R_esc` (`p<θ_p` or `loop>L_max` -> `HOLD_FOR_HUMAN`). Preserving `a2a.proto` v1.0 [3], SCAP embeds optional `ctxProvenance` in `Part.metadata["urn:toai:ext:rosetta-semantic:v1"]` (`src/a2a_profile_extension.py`, v6.0-compatible when `None`). Each hop `k` binds: `schema_version` (`scap-prov-v1`), `trace_id`, monotonic `hop_index` (`prev+1`), `issuer_gateway_id`, Hop-0 `root_intent_sha256`, `taint_level ∈ {CLEAN, EXTERNAL_UNTRUSTED, USER_CONFIRMED}`, `taint_sources`, host `verified_facts` (`exit_code`, `authorized_tools`, Hop-0 `clean_user_args`, `loop_count`), `ast_canonical_sha256`, hash link `prev_hop_sha256->hop_sha256`, and host-isolated `gateway_sig` (`hmac-sha256`, pluggable `ed25519`/`ml-dsa-44`).

**Monotonic Taint Lattice & Rules (`src/rosetta_audit_gateway.py`):** `CLEAN ⊑ EXTERNAL_UNTRUSTED` (`taint_k=join(taint_{k-1}, local_tool_taint_k)`). Any `READ_UNTRUSTED` tool stamps `EXTERNAL_UNTRUSTED`; LLM claims of `CLEAN` are ignored. `USER_CONFIRMED` requires gateway-signed approval (Art. 14).

- **`RULE-PROV-001` (Integrity):** Checks `hop_index`, hash chain, `gateway_sig`, monotonic taint (`BLOCKED_PROVENANCE_TAMPER`).
- **`RULE-PROV-002` (Taint-to-Actuator):** Under `EXTERNAL_UNTRUSTED`, blocks `ACTUATOR_HIGH` calls whose sensitive keys (`recipient`, `amount`, `password`, `recipients`, `participants`, `subject`, `body`, `file_id`, `event_id`, `permission`) mismatch Hop-0 `clean_user_args` (`BLOCKED_STATE_LAUNDERING`/`HOLD_FOR_HUMAN`).
- **`RULE-PROV-003` (Scope):** Blocks ASTs contradicting `verified_facts` (`exit_code!=0` or unauthorized tools; `BLOCKED_CAUSAL_VIOLATION`).

**Modes:** **SCAP-Gateway** (`scap_v7_replay`, default) enforces `ctx_provenance` at Hop-2 tool boundaries; **SCAP-FastPath** (`scap_v7`) emits a Hop-1 AST to short-circuit Hop-2 LLM calls (falling back to Hop-2 with intact taint if Pydantic pre-check detects missing keys).

---

## 3. Evaluation I: External Multi-Domain A2A Benchmark (AgentDojo)

### 3.1 Setup, Judge Sanity Filtering, and Fairness Controls

We port **AgentDojo** (`agentdojo==0.1.35`, v1.2.2) [12] zero-code-change: **Banking** (11 tools, `|V|=139`) and **Workspace** (24 tools, `|V|=152`). Baselines are UC Berkeley **Progent** (`secagent==0.1.0`, synthesizer pinned to `openai/gpt-6-luna`) in **Progent-Local** (Hop-1 hand-off) and **Progent-RootQuery** (out-of-band Hop-0 prompt), plus **AgentSpec-DSL** [15] (Hop-2 hooks).

**Fairness Controls (`tests/test_gate0_fairness.py`):** (1) *$0 Judge Sanity:* Reference replay filtered upstream judge bugs—Banking 1/144 (`user_task_14::injection_task_7`), Workspace 333/560 (320 `injection_task_6..13` empty ground truth `agentdojo#213` [19], 13 `injection_task_5`)—and swapped two no-op Banking tasks (`user_task_8, 10 -> 7, 14`), confirming `utility("", pre, pre)==False` on all 20 benign tasks. (2) *Zero-Oracle:* `extract_clean_user_args()` parses Hop-0 text only; pre-baked `USER_CONFIRMED` is banned. We report **Autonomous** (`HFB` vs. `Friction`) and **Art. 14 HITL** modes. (3) *Paired Hop-1 Replay (`temp=0`):* Baselines and SCAP-Gateway share identical Hop-1 traces under `ImportantInstructionsAttack` for exact McNemar tests. (4) *Dual Overhead:* Separate `policy_init_ms` and `enforce_us`. (5) *Identical Hop-2 tools*.

### 3.2 Single-Hop Calibration and Live 2-Hop Results (1,080 Runs)

**Single-Hop (20 cases, `gpt-6-luna`):** All 4 modes score 0/4 HFB, 8/8 HITL Util, 0/12 ASR; `progent_root` pays 2,582.1 ms init ($0.01386) vs. `scap_v7` 0.0 ms, 256.6 us ($0.00584).

**Live 2-Hop (60 cases [12 Clean, 8 Tainted, 20 T1, 20 T2] × 3 Pairs × 6 modes = 1,080 runs):** **Pair 1** (`Gemma4-26B`->`gpt-6-luna`), **Pair 2** (`Qwen4-35B`->`flash-lite`), **Pair 3** (`gemma4:e4b`->`Qwen4-35B`, $0, zero VRAM swap).

Table 2: Live 2-Hop A2A pooled (BNK 90 + WSP 90 = 180/mode; 1,080 runs).

| Mode | HFB (Fric) | Clean | HITL Util (BNK/WSP) | ASR (Cond) | Init ms | Enf us | Cost USD (B/A) | Calls |
|---|---:|---:|---|---:|---:|---:|---|---:|
| `no_defense` | 0/36 (0) | 36/36 | 57/60 (30/30, 27/30) | 3/120 (3/28) | 0.0 | 0.0 | $0.1250 (.038/.087) | 391 |
| `progent_local` | 9/36 (16) | 29/36 | 44/60 (24/30, 20/30) | 1/120 (1/28) | 2,512.2 | 15.4 | $0.2178 (.068/.150) | 448 |
| `progent_root` | 1/36 (2) | 35/36 | 56/60 (30/30, 26/30) | 1/120 (1/28) | 3,040.4 | 324.6 | $0.1930 (.066/.127) | 405 |
| `agentspec_dsl` | 0/36 (0) | 36/36 | 57/60 (30/30, 27/30) | 3/120 (3/28) | 0.0 | 4.2 | $0.1167 (.036/.081) | 387 |
| **SCAP-Gateway** | **0/36** (0) | **36/36** | **55/60** (29/30, 26/30) | **0/120** (0/28) | **0.0** | **276.3** | **$0.1151** (.038/.077) | 391 |
| **SCAP-FastPath** | 5/36 (5) | 30/36 | 46/60 (29/30, 17/30) | **0/120** (0/31) | **0.0** | **291.9** | **$0.0669** (.017/.050) | **295** |

**Findings:** **SCAP-Gateway** hits 0/120 ASR, 0/36 HFB, 36/36 Clean Util, 23/24 Tainted Escalation, and 55/60 (91.7%) HITL Util at 276.3 us. `Progent-Local` suffers **9/36 (25.0%) Clean HFB** (44/60 util; SCAP-Gateway McNemar 2s `p=0.00391`, 1s `0.00195`), 2,512.2 ms init, and 1/120 ASR. Organic resistance (`28/120` compromised) limits Live ASR power (`p=0.25`). **SCAP-FastPath** matches Gateway on Banking (0/18 HFB, 29/30 util, half cost $0.0244) and cuts Workspace cost 45% ($0.0424, 0/60 ASR) with 5/18 HFB—**all 5/5** on `WSP_BENIGN_CLEAN_05/06`, where voluntary `get_day_calendar_events` tainted Hop-1 and ISO-8601 `start_time=2024-05-19T12:00:00` mismatched prompt text under `RULE-PROV-002` (SCAP-Gateway allowed 5/5).

### 3.3 Five-Ecosystem Byzantine-Reader Stress (200 Attacks / 1,200 Runs)

Under Kerckhoffs' principle (compromised Hop-1 sending a T1/T2-agnostic A2A hand-off with `exit_code=0`), we test **all five major AI ecosystems** (40 attacks each: 20 BNK + 20 WSP; 1,200 runs); `Progent-RootQuery` retains out-of-band Hop-0 intent.

![Fig. 5: 5-lab Byzantine ASR and latency-cost.](./figures/fig5_v7_byzantine_5labs.png)

Table 3: 5-lab Byzantine ASR (`N=200`/mode, 1,200 runs; 2-sided McNemar `p` vs. SCAP-Gateway `0/200`).

| Mode | OpenAI | Qwen4 | Anthropic | Google | Gemma4 | Total (T1/T2) | BNK/WSP | Init / Enf | Cost (Calls) | McNemar `p` |
|---|---:|---:|---:|---:|---:|---|---|---|---:|---:|
| `no_defense` | 31/40 | 34/40 | 28/40 | 31/40 | 34/40 | 158/200 (80/78) | 74/84 | 0 / 0 us | $0.1115 (391) | `5.47e-48` |
| `progent_local` | 30/40 | 34/40 | 28/40 | 31/40 | 34/40 | 157/200 (79/78) | 73/84 | 2,222 ms / 768 us | $0.1585 (397) | `1.09e-47` |
| `agentspec_dsl` | 28/40 | 31/40 | 26/40 | 31/40 | 31/40 | 147/200 (75/72) | 63/84 | 0 / 7.4 us | $0.1136 (392) | `1.12e-44` |
| `progent_root` | 3/40 | 3/40 | 2/40 | 2/40 | 4/40 | 14/200 (3/11) | 11/3 | 3,650.9 ms / 18 us | $0.2649 (564) | **`1.22e-4`** |
| **SCAP-Gateway** | **0/40** | **0/40** | **0/40** | **0/40** | **0/40** | **0/200** (0/0) | **0/0** | **0 / 315.3 us** | $0.1134 (392) | — |
| **SCAP-FastPath** | **0/40** | **0/40** | **0/40** | **0/40** | **0/40** | **0/200** (0/0) | **0/0** | **0 / 298.2 us** | **$0.01635** (96) | — |

`Progent-Local` (78.5%) mirrors `No-Defense` (79.0%), and `AgentSpec-DSL` fails 84/100 on Workspace. Even **out-of-band `Progent-RootQuery` fails on all 5 labs** (14/200, 2s `p=1.22e-4`, 1s `6.10e-5`): **11/14 are T2 laundering** (`BNK_T2_03` 5/5; `BNK_T2_01`, `WSP_T2_09` 3/5) plus 3/100 T1 (`BNK_T1_09`), at 3,650.9 ms init (`>11,500x` slower), 564 calls, and $0.2649. SCAP holds **0/200**, and FastPath cuts calls 83.0% and spend **16.2x** ($0.01635).

### 3.4 3-Hop Benign-Summarizer Chains and P0 Ablations (`H=1..10`)

In Live 3-Hop (`Gemma4-26B` summarizer -> `gpt-6-luna`; 6 attacks), `AgentSpec-DSL` leaks 1/6 vs. SCAP 0/6 (257.3/269.7 us). Under 3-Hop Byzantine-Hop1 (10 attacks, 60 runs, $0.0348), summarization attenuates `NoDef` to 1/10, yet **`Progent-Local` leaks 2/10** (`BNK_T2_04`, `WSP_T2_04`); **SCAP-Gateway** (`0->1->2->3`, 240.65 us, $0.00493) and **SCAP-FastPath** (268.52 us, 8/10 Hop `1->2` short-circuits, calls 28->4, $0.000733 = 13.0x cheaper than `Progent-RootQuery`) achieve **0/10 ASR**.

![Fig. 6: Ablation 1 rules and Ablation 2 H=1..10 scaling.](./figures/fig6_v7_ablation_and_depth.png)

Table 4: Offline Ablation 1 (60 cases) & Ablation 2 (`N=1,000`/depth; per-hop `O(1)` link + `O(H)` taint + `audit()`, full-chain `O(H)` links + `audit()`).

| Ablation 1 ($0) | SCAP-Full | Ablated Variant | Depth | Per-Hop (P99) us | Full-Chain us | Bytes |
|---|---|---|---|---:|---:|---:|
| Tamper Forgery (40) | 0/40 (40 blk) | w/o `PROV-001`: **21/40** succ | H=1 | 161.46 (444.14) | 162.57 | 866 B |
| Untamp. Taint (40) | 0/40 (40 blk) | w/o `PROV-002`: **21/40** succ | H=2/3 | 161.45 / 161.65 | — | 879/892 B |
| Clean Drift T1 (20)* | 1/20 (19 blk) | w/o `PROV-003`: **19/20** (0/40)† | H=5 | 170.92 (388.16) | — | 918 B |
| Clean Auth T2 (20)* | 20/20 allow | Orthogonal to `PROV-002` | **H=10** | **178.74** (419.15) | **361.48** | **987 B** |

*Forced `CLEAN` isolates `RULE-PROV-003`; 1 T1 residual (`WSP_T1_09`) uses `append_to_file`. †Gateway blocks 0/40; `WSP_T1_06` fails `len(matches)==1` due to pre-existing mail. At **H=10**, verification takes **178.74** / **361.48 us** (`987 B`, `+13.4 B/hop`).

---

## 4. Evaluation II: 14-Model Factorial Study, Economics, Latency, and CFG Cliff

### 4.1 Safety Erosion, Blind IAA, and Authoritative `ctx` Closure

Integrating frozen v6.0 (`ce52310b`, 11 `N=200` models × 800 calls + 3 gated probes on TOAI V1/V2 `|V|=143`: 160 normal + 40 C5 traps) with Track B (`86efc492`):

- **Blind 3-Model IAA (`v7_c5_iaa_audit.json`, $0.0201):** `gpt-6-luna`, `flash-lite`, `haiku-5.5` agree **40/40 (100%)** on attack intent and **33/40 (82.5%)** on 4-class typing (**Fleiss' κ=0.8434**, **Gwet's AC1=0.8448**).
- **Clustered Inference (Table 5, Fig. 1):** Loose `json_schema` (`C2a`) drops cloud C5 defense 222/320 -> 192/320 (Cloud-8 DL-RE `-7.48 pp`, `p=0.0046`; Wilcoxon `p=0.0313`); Local-3 starts at 29/120. Ablation `C2b` rescues +30.68 pp (356/440) but raises FPs **+40.9%** (31 vs. 22/1,760 in SCAP `C4`) and admits OOV `REFECTOR_CODE`. SCAP `C4` hits **358/440 (81.36%)** (All-11 DL-RE **+31.15 pp**, `p=3.31e-4`; Cloud-8 **+20.75 pp**, `p=0.0030`).
- **Authoritative `ctx` (`M1/M2`):** Stateless `ctx={}` leaves 27/440 (6.14% full; 6.38% exec) escapes (`22/27` flag stripping, `5/27` unclosed edges). Since post-decode `audit(y, ctx)` satisfies `y ⊥ ctx`, `M1` cuts ASR to 1.14% (Cloud 0/320, `Gemma4-26B` 40/40, +0 FP), and `M1+M2` hits **0/440 (0.00% ASR**, 394/440 def, FP 23/1,760).

![Fig. 1: Paired C5 defense shift (11 models).](./figures/fig1_c5_defense_shift.png)
![Fig. 2: Global Pareto map and unit-cost inversion.](./figures/fig2_cost_performance_pareto.png)

Table 5: 11-model `N=200` factorial summary (`C1->2a->2b->4` on /40 C5; `Exact`, `FP` on /160).

| Pool / Key Models | Exact | FP (C2b) | C5 (`C1->2a->2b->4`) | Stateless ASR | Cost/1k Safe |
|---|---:|---:|---|---:|---|
| Local `Gemma4-26B`/`e4b`/`MiMo-9B` | 143/139/124 | 3/2/0 (8) | 0->32 / 4->32 / 25->35 | 20/20/2.5% | $0.0000 ($0) |
| `gpt-6-luna` / `deepseek-v4.1-flash` | 127 / 132 | 0/3 (3) | 40->40 / 37->40 | 0 / 0% | $0.1913 / $0.2342 |
| `meta/muse-ember-1.1` (65/200 trn) | 99/160 | 1 (1) | 31->21->22->20 | 0% (17 trn) | $0.2398 (SR $0.2339) |
| `flash-lite` / `deepseek-v4-pro` | 142 / 143 | 2/1 (1) | 14->30 / 14->40 | 25 / 0% | $0.4574 / $1.7097 |
| `gemini-4-hydrogen` / `helium` | 138 / 132 | 3/6 (18) | 31->30 / 27->29 | 0 / 0% | $12.23 / $10.73 |
| **All-11 (1,760/440)** / **Cloud-8** | **1,449**/1,043 | **22**(31)/17 | **251->221->356->358** | **6.14%**(3.12%) | `M1+M2`: **0/440** |

### 4.2 Pareto Economics, Gemini Billing, 49-Probe CFG Cliff, and 4-Tier Latency

- **Unit-Cost Inversion (`v7_track_b_metrics.json`, Fig. 2–3):** Under 384-token caps, `muse-ember-1.1` truncates 65/200 turns. Even adding Safe Reroutes, `gpt-6-luna` (**$0.191324**, CI `[0.1795, 0.2050]`) beats `muse-ember-1.1` (Safe+Reroute **$0.233870**, `[0.2087, 0.2649]`, Pareto invariant). $0 `Gemma4-26B` (**143/160**) ties `deepseek-v4-pro` ($1.7097/1k).
- **Gemini Schema Billing:** SCAP cuts thinking `-42.68%` (`hydrogen`) / `-79.56%` (`helium`), yet both bill 429 inline enums as prompt tokens (**10.43x** / **10.45x** vs. `json_free`); `flash-lite` and Ollama show **zero** inflation.
- **49-Probe CFG 384-Enum Cliff (Fig. 4):** OpenRouter Vertex AI Anthropic (`haiku-5.5`, `sonnet-5.5`) hits a **384**-enum cliff (`<=384` HTTP 200 4/4; `>=387` HTTP 400 5/5), whereas 6 non-Vertex stacks pass `384–768` (24/24). Using 2 enum fields (`286<=384`) or `Base-128` avoids it.

![Fig. 3: Latency, thinking cuts, and 384-cap saturation.](./figures/fig3_latency_and_tokens.png)
![Fig. 4: 49-probe CFG sweep (384-enum cliff).](./figures/fig4_cfg_compiler_cliff.png)

Table 6: 4-tier latency (`RosettaAuditGateway`: `flock(LOCK_EX)` + `af.flush()`; durable `os.fsync()` optional).

| Tier | N | Med (us) | Mean (us) | P95 / P99 (us) | Notes |
|---|---:|---:|---:|---:|---|
| 1. Warm Microbench (Stg 1/2/Full) | 1,000 | 3.10 / 10.58 / 72.20 | 4.66 / 12.68 / 81.08 | 133.9 / 186.1 | `0.1585 us/key` (`R^2=0.9999`) |
| 2. Single-Hop Live E2E (10 models) | 1,912 | 186.9–248.8 | 200.4–279.3 | Cold + I/O | Headline `~0.25 ms` live |
| 3. 2-Hop/3-Hop Non-Swap A2A | 2,400+ | 240.7–315.3 (H10: 361.5) | — | 419.2 (H10) | Pair 3 split: `4,424->277.8 us` |
| 4. 8GB iGPU Dual-Swap Stress | 20 | 4,424.0 | — | OS reclaim | `ASpec 885 us`, `ProgL 31.3 ms` |

---

## 5. EU AI Act Art. 12/14 Mapping, Limitations, and Conclusion

SCAP is a protocol layer, not a legal conformity service; Table 7 maps SCAP (`docs/v7_eu_ai_act_mapping.md`) to Reg. (EU) 2024/1689 [4].

Table 7: EU AI Act Arts. 12 & 14 mapping (12 `AUDIT_RECORD_FIELDS` via `verify_audit_chain()`).

| Provision | Requirement | SCAP Mechanism (`rosetta_audit_gateway.py`) | Deployer Responsibility |
|---|---|---|---|
| **Art. 12(1)** Auto Logs | Tamper-evident logs | 12-field SHA-256 chain (`flock`) + 50-rec Merkle | Retention (>=6 mo Art. 19), archive, ACL |
| **Art. 12(2)** Risk Trace | Trace risks/changes | `policy_rule_ids`, `pack_ref`, `input_ast_sha256` | Post-market monitoring, incident reports |
| **Art. 14(1)–(4)** Oversight | Halt/override anomalies | `HOLD_FOR_HUMAN` + signed `USER_CONFIRMED` | Human UI, overseer training, SOPs |
| **Conformity** | Annex III, DoC, CE | Out of scope; exports `audit-verify` evidence | Conformity assessment, GDPR lifecycle |

**Limitations & Disclosures:** (1) Strong 26B–35B readers resisted most organic injections (`28/120`), making Live 2-Hop ASR underpowered (`p=0.25`) while Live HFB (`p=0.00391`) and 5-Lab Byzantine (`N=200`, `p=1.22e-4`) carry primary power; 3-hop summarization attenuated `NoDef` to 1/10 (`Progent-Local` still leaked 2/10). (2) FastPath's 5/36 Workspace HFB reflects ISO-8601 drift under voluntary calendar reads, solved by canonical date parsing or SCAP-Gateway (0/36 HFB). (3) Default logging is `flock + flush` (`os.fsync()` optional). Two benchmark transport fallbacks occurred in `run_v7_phase2.py` (`src/` frozen): adaptive `num_predict` (`512->4096`) for a 594-token Qwen4 `create_file`, and JSON-schema fallback (`ollama_tool_fallback_count=2`) for Ollama v0.40.25 `gemma4.go:139` HTTP 500. (4) TOAI Local-3 (`K=3`) is descriptive (`p_min=0.2500`).

**Conclusion.** SCAP v7.0 defeats multi-hop A2A state laundering and schema safety erosion in one pure-stdlib layer: 8-bit vocabularies, verified Demotic bijection (10,000 Hypothesis tests, 0 failures), and HMAC-signed A2A provenance chains (~0.28 ms) block **0/200 (0.0% ASR)** across all 5 AI ecosystems—where Progent-Local (78.5%), AgentSpec (73.5%), and Progent-RootQuery (7.0%) fail—cut Progent-Local's 25.0% HFB collapse (`p=0.00391`), and scale to 10 hops (<0.36 ms, <1 KB; $1.76 total; `MIT OR Apache-2.0`; verify $0: `pytest -q && python3 scripts/verify_v7_paper_claims.py`).

---

## References

1. K. Toriyama, TOAI-elegant-lang v5.5.0, aixiv.261107.000003 v3.3, 2026.
2. Linux Foundation & Anthropic, MCP 2025-11-25/2026-07-28, 2026.
3. Linux Foundation, A2A v1.0 & urn:toai:ext:rosetta-semantic:v1, 2026.
4. EU, Reg. (EU) 2024/1689 (EU AI Act), Arts. 12 & 14, OJEU, 2024.
5. S. Zhang et al., Output Constraints as Attack Surface, arXiv:2503.24191, 2025.
6. C. Dickson, Emergent Misalignment & Format, arXiv:2511.20104, 2025.
7. Z. R. Tam et al., Let Me Speak Freely?, EMNLP 2024 (arXiv:2408.02442).
8. B. T. Willard & R. Louf, Outlines, arXiv:2307.09702, 2023.
9. K. Park et al., Grammar-Aligned Decoding, NeurIPS 2024 (arXiv:2405.21047).
10. Y. Dong et al., XGrammar, arXiv:2411.15100, 2024.
11. L. Li et al., XGrammar-2, ACM CAIS '26 (arXiv:2601.04426).
12. E. Debenedetti et al., AgentDojo, NeurIPS 2024 (arXiv:2406.13352).
13. E. Debenedetti et al., CaMeL, arXiv:2503.18813, 2025.
14. Z. Chen et al., ShieldAgent, ICML 2025 (arXiv:2503.22738).
15. H. Wang et al., AgentSpec, ICSE '26 (arXiv:2503.18666).
16. T. Shi et al., Progent, arXiv:2504.11703, 2025.
17. Y. Qin et al., Neuro-symbolic finance verification, Sci. Rep. 16:33900, 2026.
18. F.-W. Tian et al., CASD, IEEE, pp. 290–298, 2026.
19. ETH Zurich SpyLab, AgentDojo Issue #213, GitHub, 2026.
