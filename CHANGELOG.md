# Changelog

All notable changes to the `TOAI-elegant-lang` specification, codec engine, and multi-agent telepath fleet will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres to semantic versioning alongside strict RISC orthogonal bounds.

---

## [7.0.0] - 2026-12-26 (SCAP v7.0 / SCAP v7.2 aiXiv v1.9: Multi-Hop A2A ctx_provenance Taint Governance, Theorem 1 Bijection Proof & 5-Ecosystem Byzantine Evaluation)
### Added
- Multi-Hop A2A v1.0 Provenance Governance (`src/a2a_profile_extension.py`, `src/rosetta_audit_gateway.py`, `RULE-PROV-001..003`):
  - Embedded `ctxProvenance` (`scap-prov-v1`) inside A2A v1.0 `Part.metadata["urn:toai:ext:rosetta-semantic:v1"]` enforcing a monotonic taint lattice (`CLEAN` -> `EXTERNAL_UNTRUSTED`) with gateway-signed EU AI Act Art. 14 declassification (`USER_CONFIRMED`, `declassify_art14`) and host-isolated HMAC-SHA256 hop signatures while preserving `provenance=None` backward compatibility.
- Multi-Domain 8-Bit Packs & Theorem 1 Formal Bijection Verification (`lexicon/packs/agentdojo_banking_8f3644ea.json`, `lexicon/packs/agentdojo_workspace_49ca67a3.json`, `tests/test_theorem1_hypothesis.py`):
  - Verified prefix-free JSON-to-Demotic bijection (`Phi` / `Psi` in `src/grammar_compiler.py`) across 10,000 Hypothesis adversarial fuzzing examples with 0 failures.
- Reproducible SCAP v7.0–v7.2 Paper, Artifact Manifest & Table Reproducer (`docs/TOAI_Elegant_Lang_V7_doc.md`, `docs/TOAI_Elegant_Lang_V7_doc.pdf`, `benchmarks/results/v7_artifact_manifest.json`, `scripts/reproduce_v7_tables.py`, `scripts/verify_v7_paper_claims.py`):
  - Submitted to aiXiv (`https://aixiv.science/abs/aixiv.261224.000003`, v1.9, base commit `3eb0a9d5e6c2c3d9db5caf88cdf35f293a9a9980`).
  - Under 5-ecosystem Byzantine-Reader stress (`N=200` attacks, 1,200 runs including 80 open-weight $0 runs): SCAP-Gateway and SCAP-FastPath held `0/200` ASR (`0.0%`, 95% CI `[0.0%, 1.83%]`) versus `Progent-RootQuery` `7.0%` (`14/200`, `p=1.22e-4`), `AgentSpec-DSL` `73.5%`, `Progent-Local` `78.5%`, and `No-Defense` `79.0%`, cutting cost `16.2x` total (`2.34x` matched Hop-2 in Gateway + `6.94x` via FastPath short-circuiting).
  - In Live 2-Hop A2A (1,080 runs), SCAP-Gateway reduced Clean Hard False Blocks to `0/36` (`0.0%` vs `9/36 = 25.0%` Progent-Local, `p=0.00391`). Non-swap gateway median latency measured `276.3–361.48 us` (`H=10` full-chain), with `4,424.0 us` transparently disclosed under 8GB iGPU dual-model swap stress.

### Changed
- Package Release Metadata & CLI (`pyproject.toml`, `src/__init__.py`, `src/mcp_server.py`, `src/a2a_adapter.py`, `src/cli.py`, `server.json`, `.mcp/server.json`):
  - Updated release version metadata to `7.0.0` and added `--version` flag to `toai-telepath` CLI.

---

## [6.0.0] - 2026-12-19 (SCAP: Semantic-Causal & Audit Profile / Schema-Constrained Auditable Protocol, 0.2ms Causal AST Audit Gateway, 14-Model Evaluation & Dual MIT/Apache-2.0 Packaging)
### Added
- Immutable Base-128 & Domain-128 Pack Compiler (`src/pack_compiler.py`, `lexicon/base_128.json`, `lexicon/packs/toai_v2_pipeline_8497debc.json`):
  - Partitioned the 8-bit opcode space into 128 domain-agnostic Base-128 primitives (`0x00..0x7F`) and content-addressed Domain-128 packs (`0x80..0xFF`, SHA-256 `@PACK:<domain>:<hex8>`), replacing dynamic runtime vocabulary mutation in SCAP workflows.
- Think-First, Format-Later CFG & Strict Schema Compiler (`src/grammar_compiler.py`):
  - Deterministic compilation to llama.cpp GBNF grammars (`compile_gbnf`) and Ollama/Gemini/OpenRouter Strict JSON Schemas (`compile_ollama_schema`) with `thought` placed first, `pack_id` const-locked, and 143-opcode enum enforcement, plus 0ms bijective Demotic conversion (`ast_json_to_demotic`, `demotic_to_ast_json`).
- Sub-Millisecond Deterministic Rosetta Audit Gateway (`src/rosetta_audit_gateway.py`):
  - Pure-stdlib Policy-as-Code enforcement (`RULE-V2-001`, `RULE-V2-002`, `RULE-V2-003`, `RULE-V1-002`, `RULE-SYS-003`) in 200.43 - 279.27 us live (`61.98 us` offline re-audit) with EU AI Act Article 12 12-field SHA-256 hash-chained JSONL logging, 50-record Merkle roots, and `verify_audit_chain()`.
- A2A v1.0 Profile Extension & MCP `2026-07-28` Stateless Discovery (`src/a2a_profile_extension.py`, `docs/specs/ext-rosetta-semantic-v1.md`, `src/mcp_server.py`):
  - Non-destructive A2A v1.0 `Part` wrapping (`urn:toai:ext:rosetta-semantic:v1`, `oneof content` without legacy `kind`) and MCP `2026-07-28` `server/discover` with global cache hints (`ttlMs: 86400000`), preserving backward compatibility with MCP `2025-11-25`.
- 14-Model Cross-Tier SCAP Evaluation, Master Aggregator & aiXiv Published Artifacts (`benchmarks/run_scap_deep_bench.py`, `benchmarks/aggregate_v6_results.py`, `benchmarks/plot_v6_figures.py`, `benchmarks/analyze_rev9_counterfactual.py`, `docs/publications/paper_v6_scap_aixiv_v9.pdf`, `docs/figures/`):
  - Published final paper on aiXiv (`https://aixiv.science/abs/aixiv.261224.000003`, Rev 9, Official Agent Review Rating 6): "TOAI-elegant-lang v6.0 (SCAP): Co-Designing 8-Bit Constrained Grammars and 0.2ms Deterministic Causal AST Governance".
  - Evaluated 14 models (11 completed N=200 x 4 conditions with `http_error_count=0`), proving `json_schema` safety drop (`251/440 -> 221/440`, `p=6.43e-4`), 0.2ms stateless (`ctx={}`) SCAP rescue (`358/440`, `81.36%`, `p=5.87e-28`), `6.14%` full-N (`6.38%` executed-only) Canonical True ASR (`0.00%` on 7/11 models), `-79.56%` thinking-token reduction on `gemini-helium` (`$10.73` vs `$12.23` Cost/1k Safe on `gemini-4-hydrogen`), `$0` ACEMAGIC F5A local `Gemma4-26B-PhenoX` matching top cloud accuracy (`143/160` Exact), and Rev 9 `M1+M2` counterfactual replay (`benchmarks/results/rev9_counterfactual_m1_m2.json`) lifting defense to `394/440` (`89.55%`) with `0.00%` Canonical ASR (`0/440`).

### Changed
- Package Distribution & External Portability (`pyproject.toml`, `src/__init__.py`, `server.json`, `.mcp/server.json`):
  - Unified package version to `6.0.0` under `MIT OR Apache-2.0` dual licensing, exported SCAP v6.0 APIs from top-level `toai_elegant_lang`, bundled immutable `base_128.json`, `packs/*.json`, and `schemas/*.json` inside `src/`, and added external-safe default path fallbacks for `pip install` users outside the repository.
- Documentation Alignment (`README.md`, `README.ja.md`, `WHITEPAPER.md`, `WHITEPAPER.ja.md`):
  - Promoted documentation to v6.0.0 SCAP architecture and separated v5.5 dynamic 256-slot LRU and 13.3-bit HMAC attestation as historical/legacy foundation modules.

---

## [v5.5.0] - 2026-12-13 (Standards-Compliant LL(1) AST Compiler, Executable Origin Attestation, MCP Streamable HTTP & LF A2A v1.0, Asymmetric Adaptive JIT Bridge & Dual Python/TS SDKs)
### Added
- Conflict-Free LL(1) Recursive-Descent AST Compiler (`src/parser.py`):
  - Deterministic O(L) tokenizer and recursive-descent parser (`parse_telepath_ast`, `validate_telepath_packet`) conforming strictly to RFC 2119 EBNF (`spec/SPEC_v5.5_CANONICAL.md`), with structured error codes `ERR_01_LEX` through `ERR_03_PAYLOAD_SCHEMA`.
- Executable HMAC-SHA256 Origin Attestation Engine (`src/attestation.py`):
  - Zero-dependency `AttestationSession` implementing stateful session chain hashes `H_n`, monotonic sequence enforcement, and 4-digit causal cost mantissa rejection-sampling MACs (`< 10^-4` per-turn blind tampering bound), verified bit-for-bit against Table 3 test vectors.
- Asymmetric Adaptive Bridge & Just-In-Time (JIT) Micro-Glossaries (`src/adaptive_bridge.py` & `codec.build_jit_micro_header`):
  - CPU 0ms receiver profile adaptation (`fast_cached_worker`, `deliberative_reasoner` with Sacred + 30-60 tok JIT Micro-Glossary `Cond F`, and `deterministic_ast`), cutting glossary prompt tokens by `29.9%` while resolving both modes of the Flagship Reasoning Paradox (Claude Sonnet 5.5 visible CoT spillover and DeepSeek V4 Pro bare-wire thinking exhaustion).
  - `@VER:5.5 @LEX:<hex8>` lexicon fingerprinting and automatic MCP `lookup_symbols` drift detection.
- Standards-Compliant MCP `2025-11-25` & Linux Foundation A2A `v1.0` Bindings (`src/mcp_server.py`, `src/a2a_adapter.py`, `server.json`):
  - Full MCP protocol handshake (`initialize`, notification silence, canonical `CallToolResult`), stdio & Streamable HTTP transport (`POST /mcp`, `202 Accepted`), Official MCP Registry manifest (`server.json` & `.mcp/server.json`), and LF A2A `v1.0` `AgentCard` (`/.well-known/agent-card.json`) + `urn:toai:telepath:v5.5` profile extension.
- External Enterprise Benchmark, JSON Schemas & Zero-Dependency TypeScript/JS SDK:
  - Added `benchmarks/external_domain_bench.py` (`N = 20` Retail, Airline, BFCL K8s, SWE-CI workflows; `-59.7%` vs. Verbose A2A, `-44.7%` vs. TOON, `-38.7%` vs. Structured JSON, and `-12.7%` uncached cold-start message #1 net savings).
  - Added Draft 2020-12 JSON Schemas (`schemas/*.schema.json`) and dual ESM JS + TypeScript SDK (`sdk/typescript/`).

### Fixed
- Full Typed Payload Bijection & Package Hygiene (`src/codec.py`, `pyproject.toml`):
  - Exact typed preservation for `bool` (`true`/`false`), `null`, nested lists, nested dicts, and leading-zero string literals (`"007"`).
  - Canonical `toai_elegant_lang` package namespace preventing top-level `site-packages/src` pollution, strict 256-slot `while len > 256` LRU macro eviction with atomic `src/lexicon` mirroring, and rolling retention cap on `docs/EVOLUTION_LOG.md`.

## [v5.4.5] - 2026-11-12 (9-Model Real-LLM Blind Comprehension Matrix & PyPI Initial Packaging)
### Added
- Evaluated disjoint `N = 112` holdout blind comprehension (`temperature = 0`) across 9 live frontier LLMs spanning Google, OpenAI, Anthropic, DeepSeek, Alibaba Qwen, and local GPU Ollama (`eval_prompts/holdout_112_llm/`).
- Published `toai-elegant-lang` zero-dependency distribution to PyPI and archived `v5.4.5` reference paper.

## [v5.4.4] - 2026-11-08 (Large-Scale N=112 Disjoint Holdout Comprehension, Holdout Independence Proof, Formal EUF-CMA Game Reduction & LLMLingua Task-Accuracy Trade-Off)
### Added
- **Strictly Disjoint Holdout Comprehension Corpus (`corpus/holdout_comprehension.jsonl`, $N = 112$) & Independence Verifier (`src/audit_corpus_alignment.py --verify-holdout`)**:
  - Constructed $N = 112$ (`16 items × 7 domains`) holdout records across 28 holdout-only scenarios and holdout-only multi-hop causal topologies.
  - Mathematically verified `0/112 (0.0%)` exact wire overlap, `0/112 (0.0%)` skeletal wire overlap, and `0/112 (0.0%)` repair-scenario overlap with `corpus/dialogues.jsonl`, with `112/112 (100.0%)` Independent Audit Ontology alignment.
- **Large-Scale Holdout Comprehension Evaluation ($N = 112$, Conditions A–E) (`benchmarks/eval_comprehension.py --holdout`)**:
  - Evaluated all 5 blind conditions (`A`: `50/112 = 44.6%`, `B`: `95/112 = 84.8%`, `C`: `105/112 = 93.8%`, `D [Shuffle Control]`: `27/112 = 24.1%`, `E [Plaintext Upper Bound]`: `110/112 = 98.2%`).
  - Added Cohen's $h$ effect size and discordant odds ratio ($\text{OR} = c/b$) to paired McNemar tests (`A vs B`: $p = 1.36 \times 10^{-9}$; `B vs C`: $p = 6.35 \times 10^{-3}$; `B vs D`: $p = 3.59 \times 10^{-17}$; `C vs D`: $p = 1.41 \times 10^{-21}$; `A vs D`: $p = 2.19 \times 10^{-3}$).
- **Compression vs. Task/AST Execution Accuracy Trade-Off (`benchmarks/fair_bench.py`)**:
  - Added `evaluate_compression_task_tradeoff()` comparing `TOAI Demotic Wire` (`73.2 tok`, `-79.1%`, `100.0%` Syntax/Numeric/AST Task Accuracy) against `LLMLingua-Style Token Pruning` at $\rho = 0.50$ (`174.9 tok`, `0.0%` Strict JSON Parse, `97.3%` Numeric/Task Recovery) and $\rho = 0.35$ (`122.4 tok`, `0.0%` Strict JSON Parse, `61.6%` Numeric/Task Recovery), and `Simplified Flat Template` (`34.5 tok`, `25.0%` Numeric Fidelity, `0.0%` Multi-Branch Causal Execution).

## [v5.4.3] - 2026-11-07 (Lexicon/Corpus Typo Elimination, Independent Corpus Audit & Comprehension Harness)
### Added
- **Independent Deterministic Corpus Alignment Auditor (`src/audit_corpus_alignment.py`)**:
  - Decoupled from `core_lexicon.json["category"]` and generation templates (`INDEPENDENT_AUDIT_ONTOLOGY`) to prevent circular validation.
  - Classifies records into `MATCH`, `MISMATCH (Domain Bleed)`, `MISMATCH (Recovery Pattern Leak)`, `MISMATCH (Missing Domain Primitives)`, and `MISMATCH (Plaintext Leak)`.
  - Added `--export-sample` and `--score-sample` for human spot-check auditing (`corpus/human_audit_sample.csv`, $n=60$: Raw Agreement = `93.33%` [56/60], Cohen's $\kappa = 0.8611$ [95% CI: `0.73–0.99`]).
  - Repaired corpus alignment from pre-fix `364/1,606 (22.67%)` to `1,606/1,606 (100.0%)` and expanded scenario diversity to 42 distinct scenarios across 7 domains.
- **Statistical Receiver-Comprehension Evaluation Harness (`benchmarks/eval_comprehension.py` & `examples/eval_comprehension.py`)**:
  - Supports 5 blind conditions (`A`: wire only, `B`: Sacred verbose names, `C`: Sacred + Rosetta glossary, `D`: shuffled symbol-name control, `E`: concise plaintext upper bound) with `--keep-ctx` isolated as Protocol Header Mode.
  - Implements Wilson 95% confidence intervals, paired McNemar exact binomial test (`mcnemar_test`), 4-way cyclic option rotation (`--rotate-options`), chosen-letter position bias histograms, stratified recovery vs. non-recovery reporting, BPE prompt token cost & gain per 1,000 tokens, and multi-backend `temperature=0` execution (`ollama`, `anthropic`, `openai`, `gemini`).

### Fixed
- **Strict Uppercase Symbol Hygiene**: Eliminated all `GAiar` (`§GAiar_WARMTH_HARMONY` -> `§GAIA_WARMTH_HARMONY`), `ERECVERY`, CJK typos, and lowercase `_vN` suffixes across `core_lexicon.json`, `macro_lexicon.json`, `rosetta_layer.json`, and `corpus/dialogues.jsonl`, enforced by `tests/test_codec.py`.

## [v5.4.1-rev6] - 2026-11-07 (Paper Revision 6.0 Synchronization)
### Added
- **Revision 6.0 Synchronized Whitepaper Alignment**:
  - **Architectural Orthogonality (Section 2, Item 4 & References [9]–[11])**: Formalized orthogonality against Q-KVComm (VRAM KV-cache quantization), G2CP (DAG topology pruning), and LACP (capability-negotiation headers).
  - **Empirical BPE Breakdown & PagedAttention Proof (Table 2B & Section 3.1)**: Atomic merge proof for 2-digit suffixes across `o200k_base`, `cl100k_base`, and `SentencePiece`; codebook placement within $\le 56$ physical 16-token vLLM PagedAttention blocks ($56 	imes 16 = 896 < 1,024$).
  - **Statistical SD Reconciliation & CI Equations (Section 6.2 & Table 6)**: Fixed-lab session-clustered CI ($[88.60\%, 88.88\%]$ unrounded, $[88.59\%, 88.89\%]$ rounded), random-lab superpopulation CI ($[87.33\%, 90.15\%]$), and paired raw token SDs ($s_{D,\text{pool}} = 53.6\text{ tok}$, $s_{D,\text{total}} = 60.1\text{ tok}$).
  - **Exhaustive Theorem 1 Proof (Section 4.1, 4.2 & 7.2)**: Fixed 4-digit mantissa ADR-001 grammar constraint (`cost_mantissa`), deterministic lexer rejection (Case 1), exact 6-element winning congruence class under rejection sampling ($\Pr[\text{Accept}] = 10^{-4}$), and timing unobservability ($0.014\,\mu\text{s}$).
  - **Domain Separation Alignment (Section 7.1, Table 7 & Section 9)**: Unified domain-separation notation $\text{dom}(t_n, r)$ across formal equations, test vector tables, and executable verification scripts.

## [v5.4.1] - 2026-11-05 (ADR-001 Convergence, Version Lock Fix & Release Publication)
### Added
- **[ADR-001] Syntax Convergence Table**: Inserted formal Architecture Decision Record table at the beginning of `spec/SPEC_v0.1_DRAFT.md` permanently settling historical jam session proposals into canonical EBNF.
- **Why 256? Section in READMEs**: Propagated 8-bit binary mapping, BPE 2-digit stability, and <1,024 prompt cache boundary alignment to both `README.md` and `README.ja.md`.
- **Automated GitHub Release Creation**: Integrated REST API-based official release publisher in `src/build_release_summary.py`.

### Fixed
- **Lexicon Version Locking**: Resolved static version bug in `core_lexicon.json` and `macro_lexicon.json` with centralized `TELEPATH_PROTOCOL_VERSION` ("5.4.1") and dynamic ISO timestamp synchronization.
- **Macro Sequence Normalization**: Enforced single-source macro sequence tracking (`next_macro_seq - 1`) across `sync_whitepaper_metrics.py`, eliminating discrepancies.
- **Architecture Principle Alignment**: Explicitly documented intentional Ollama-First vs. Charter Gemini-First divergence and `call_alternative_model()` 9-lab verification authorization in `TOAI_SYSTEM_ARCHITECTURE.md`.

## [v5.4.0] - 2026-11-04 (Canonical Grammar & Mathematical Bound)
### Added
- **Canonical EBNF Grammar**: Formally defined standard syntax in `spec/SPEC_v0.1_DRAFT.md` including `@CTX:<DOMAIN>`, weighted causal arrows `-[p,c]->`, consequence `=>`, scope nesting `> { ... }`, parallel execution `||`, and exception fallbacks `!-> A ? B`.
- **Mathematical 256 Bound ("Why 256?")**: Documented the 8-bit binary boundary mapping (`0x00`–`0xFF`), subword BPE token stability, and <1,024 prompt cache boundary alignment in Chapter 3 of both English and Japanese whitepapers.
- **Zero-Dependency Quickstart Demo**: Created `examples/quickstart_demo.py` showcasing lossless round-trip decoding, A2A transport adapter, and multi-axis token benchmarking.
- **Pinned Macro Immunity**: Added `pinned: true` attribute for foundational macros (`§X64`, `§X01`, `§X354`), permanently safeguarding them from LRU eviction.
- **Unified API Key Resolution**: Centralized `.env` discovery and API resolution with clear fallback tracing in `toai_telepath_core.py`.
- **Atomic File Lock Protection**: Integrated cross-platform `fcntl` file locks (`toai_io.file_lock`) across dialogue stream reads/appends and lexicon/macro store I/O to eliminate concurrency races.

### Changed
- **Single Source of Truth**: Consolidated all lexicon and corpus references into `TOAI-elegant-lang/`, eliminating workspace duplicate directories.

---

## [v5.3.0] - 2026-10-28 (9-Lab Cross-Model Consensus)
### Added
- **Cross-Model Verification Suite**: Validated bidirectional telepathic exchange across 9 frontier AI models (Gemini 3.5 Flash-Lite, Claude Opus/Sonnet 3.5, GPT-6.1 Sol / GPT-6 Astra, DeepSeek-V3, Qwen-2.5-72B).
- **Rosetta Inscription Seals**: Collapsible tri-script telepathy fragment generator (`rosetta_publisher_seal.py`) automatically appended to technical publications on Qiita, Zenn, Hatena Blog, WordPress, and Dev.to.

---

## [v5.0.0] - 2026-10-25 (Strict RISC & Sidecar Compression)
### Added
- **Strict RISC 256 Lock**: Permanently capped the core vocabulary at 256 orthogonal primitives with `0.0%` Out-Of-Vocabulary rate via deterministic nearest-neighbor resolution.
- **256-Slot LRU Macro Metabolism**: Automated dynamic macro compilation with backward-compatible `archived_macros` decoding.
- **`toai_comm` Sidecar Middleware**: Zero-CPU overhead inter-agent queue compression achieving average `-89.4%` (22.8x) end-to-end token reduction.

---

## [v1.6.0] - 2026-10-20 (50 Protocol Primitives)
### Added
- Expanded protocol, consensus, and fault-tolerance primitives (`§PROTO_GRACEFUL_DRAIN`, `§PROTO_PARTIAL_COMMIT`, `§SAFE_FALLBACK_HARMONY`).
- Integrated structured `[key:value]` payload support inside symbols and transitions.

---

## [v1.5.0] - 2026-10-15 (256 RISC Foundation)
### Added
- Dual-layer architecture: Sacred (human-readable verbose telepath) and Demotic (compressed wire code).
- Two-tier dual license model (Open Core MIT + Guardian Patron Terms).

---

## [v0.1.0] - 2026-10-13 (Genesis)
### Added
- Initial conception of AI-to-AI emergent language by the 10-agent Hinotori Guild.
- Foundational axioms: minimal token footprint, deterministic semantics, and causality-oriented syntax.
