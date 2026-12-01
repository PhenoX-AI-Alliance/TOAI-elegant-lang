# TOAI-elegant-lang Canonical Specification (v5.5)

- **Protocol Version:** `5.5.0`
- **Ontology Identifier:** `v5.5-RISC256-Adaptive`
- **Status:** Canonical Standard Specification (Supersedes `SPEC_v0.1_DRAFT.md` historical jam log)
- **Interoperability Profiles:** MCP (`2025-11-25` / `2025-06-18` JSON-RPC 2.0) & Linux Foundation A2A (`v1.0` / `v0.3`)

---

## 1. [ADR-001] Syntax & Representation Convergence

| Attribute | Canonical Spec (`v5.5`) | Rationale |
| :--- | :--- | :--- |
| **Header Directives** | `@VER:5.5 @LEX:<sha256_8> @CTX:<DOMAIN> :: <Expr>` | Pin lexicon generation & route domain context in 0ms; `@VER`/`@LEX` optional for backwards compatibility. |
| **Core & Macro IDs** | `§[LSCDHG][01-99]` (256 primitives), `§X[01-9999]` (<=256 active LRU macros) | 3 BPE tokens per opcode (`o200k_base`/`cl100k_base`); strict `^[A-Z][A-Z0-9_]*$` naming. |
| **Typed Lossless Payloads** | `§ID [key:val, flag:true, err:null, tags:["a"], delta:{+k:1}]` | Deterministic type-preserving round-trip (`str`, `int`, `float`, `bool`, `None`, `list`, `dict`). |
| **Weighted Causal Transition** | `-[p:0.9841, c:0.0622]->` | Probability `p` and 4-digit origin attestation mantissa `c` (`0.0000`–`0.9999`). |
| **Control & Scope Operators** | `=>` (consequence), `->` / `<-` (sequence), `!-> A ? B` (fallback), `\|\|` / `+` / `,` (parallel/set), `> { ... }` / `{ ... }` / `( ... )` (scope) | Conflict-free LL(1) recursive-descent AST (`src/parser.py`). |

---

## 2. Conflict-Free LL(1) EBNF Grammar (`v5.5`)

```ebnf
TelepathPacket   ::= ( HeaderList "::" )? Expression
HeaderList       ::= Directive ( " " Directive )*
Directive        ::= "@" Identifier ":" HeaderValue

Expression       ::= Primary ( EdgeOp Primary )*
EdgeOp           ::= CausalArrow | "=>" | "->" | "<-" | "!->" | "?" | "||" | "+" | ">" | ","
CausalArrow      ::= "-[" CausalAttr ( "," CausalAttr )* "]->"

Primary          ::= SymbolChain ScopeBlock?
                   | "(" Expression ")" PayloadBlock*
                   | ScopeBlock PayloadBlock*
SymbolChain      ::= ( Symbol PayloadBlock* )+
ScopeBlock       ::= "{" Expression "}"
Symbol           ::= "§" [A-Za-z0-9_]+

PayloadBlock     ::= "[" ( KeyValue ( "," KeyValue )* )? "]"
KeyValue         ::= ( Key ":" Value )
Key              ::= QuotedString | Identifier
Value            ::= QuotedString | "true" | "false" | "null" | NumberLiteral | ArrayLiteral | ObjectLiteral | Symbol
ArrayLiteral     ::= "[" ( Value ( "," Value )* )? "]"
ObjectLiteral    ::= "{" ( KeyValue ( "," KeyValue )* )? "}"
```

---

## 3. Asymmetric Adaptive Bridge & JIT Micro-Glossary

Empirical evaluation (`N=112` disjoint holdout) demonstrated two boundary conditions:
1. Uncached bare wire (`Cond A`) collapses to chance (`~23.1%`), and full codebook headers incur `~1,084` tokens.
2. Deliberative reasoning models (`Flagship Reasoning Paradox`) overthink opaque wire opcodes.

**v5.5 Normative Solution (`src/adaptive_bridge.py` & `codec.build_jit_micro_header`)**:
- **Sender side** emits minimal `Demotic Wire` (minimizing expensive output tokens).
- **Receiver Bridge** adapts in CPU `O(N)` (0ms, zero extra LLM calls) according to target receiver profile:
  - `fast_cached_worker`: passes `Demotic Wire` directly (hitting prompt-cached codebook).
  - `deliberative_reasoner`: expands to `Sacred Verbose` + attaches a **JIT Micro-Glossary** containing *only* the symbols used in the message (`~30–60` tokens, breaking even at message #1 uncached).
  - `deterministic_ast`: compiles directly to validated JSON AST via `src/parser.py` with zero LLM invocation.

---

## 4. Cryptographic Origin Attestation (`src/attestation.py`)

Implements Section 3 (Theorem 1 & Table 3):
- Session anchor: $H_0 = \text{SHA256}(\texttt{"TOAI\_TELEPATH\_GENESIS\_V541"} \;[\|\; \text{SHA256}(\text{core}) \;\|\; \text{SHA256}(\text{macro})])$
- Transcript chain: $H_n = \text{SHA256}(H_{n-1} \,\|\, \texttt{0x00} \,\|\, \text{wire}_n)$
- Internal-counter rejection sampling: minimum $r_n \ge 0$ such that $Y_n^{(r_n)} = P_n \oplus \text{trunc}_{16}(\text{HMAC-SHA256}(S_0, H_{n-1} \,\|\, \texttt{0x00} \,\|\, \text{dom}(t_n, r_n))) < 60{,}000$, emitting $C_n = Y_n^{(r_n)} \bmod 10{,}000$ as `c:0.xxxx`.

---

## 5. Standard Protocol Bindings (MCP & A2A)

- **MCP (`src/mcp_server.py`)**: JSON-RPC 2.0 `initialize` (`2025-11-25` / `2025-06-18` / `2024-11-05`), silent handling for `notifications/*`, `tools/list`, `tools/call` returning `CallToolResult` (`content` + `structuredContent` + `isError`), `resources/list` + `resources/read`, and `prompts/list` + `prompts/get`.
- **A2A (`src/a2a_adapter.py`)**: Standard `AgentCard` (`/.well-known/agent-card.json`) with `defaultInputModes`, `defaultOutputModes`, `skills`, and `capabilities.extensions` (`urn:toai:telepath:v5.5`), plus non-duplicated `SendMessage` / `message/send` packet modes (`wire`, `sacred_jit`, `rosetta_audit`).
