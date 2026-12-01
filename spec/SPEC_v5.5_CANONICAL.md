# TOAI-elegant-lang Wire Protocol Specification (v5.5.0)

- **Document Category:** Standards Track / Wire Protocol Specification
- **Protocol Version:** `5.5.0`
- **Ontology Identifier:** `v5.5-RISC256-Adaptive`
- **Media Type:** `application/vnd.toai.telepath+text; charset=utf-8`
- **A2A Extension URI:** `urn:toai:telepath:v5.5`
- **MCP Protocol Compatibility:** `2025-11-25`, `2025-06-18`, `2025-03-26`, `2024-11-05`

---

## 1. Conventions and Terminology (RFC 2119 / RFC 8174)

The key words **"MUST"**, **"MUST NOT"**, **"REQUIRED"**, **"SHALL"**, **"SHALL NOT"**, **"SHOULD"**, **"SHOULD NOT"**, **"RECOMMENDED"**, **"NOT RECOMMENDED"**, **"MAY"**, and **"OPTIONAL"** in this document are to be interpreted as described in BCP 14 ([RFC 2119](https://datatracker.ietf.org/doc/html/rfc2119)) ([RFC 8174](https://datatracker.ietf.org/doc/html/rfc8174)) when, and only when, they appear in all capitals, as shown here.

- **Demotic Wire:** Compact machine wire representation utilizing 3-BPE-token `§`-prefixed opcodes (`§S01`, `§X64`).
- **Sacred Script:** Canonical human- and LLM-auditable expanded representation (`§SYS_RESOURCE_ARBITER`).
- **Rosetta Layer:** Natural-language semantic specification mapping each opcode to deterministic invariants.
- **JIT Micro-Glossary:** Minimal per-message or per-batch symbol subset header (`~30–60` BPE tokens) eliminating full-codebook cold-start overhead.

---

## 2. Lexicon Architecture and Invariants

1. **Core RISC Codebook (`core_lexicon.json`):**
   - Compliant implementations **MUST** load an immutable base codebook of at most `256` core primitives.
   - Every canonical Sacred identifier **MUST** match `^§[A-Z][A-Z0-9_]*$` and map bijectively (`1:1`) to a unique Compact Wire ID matching `^§[LSCDHG][0-9]{2,3}$`.
2. **Active LRU Macro Codebook (`macro_lexicon.json`):**
   - Active composite macros (`§X[0-9]{2,4}`) **MUST NOT** exceed `256` active slots at any time.
   - Evicted macros **MUST** be retained in `archived_macros` so historical transcripts and asynchronous in-flight packets remain `100%` decodable.
   - Macro IDs **MUST** be monotonically assigned and **MUST NOT** be reused for different expansions.
3. **Lexicon Fingerprinting (`@LEX`):**
   - Implementations **SHOULD** compute an 8-hex-character SHA-256 fingerprint over sorted `(symbol, compact_id)` and `(macro_id, expansion)` pairs (`ElegantCodec.get_lexicon_fingerprint()`).
   - Distributed senders **SHOULD** prepend `@VER:5.5 @LEX:<hex8>` when crossing organizational or process boundaries.

---

## 3. Conflict-Free LL(1) Formal Grammar (`v5.5`)

Compliant parsers (`src/parser.py`) **MUST** tokenize and parse packets in deterministic $\mathcal{O}(L)$ time without regular-expression catastrophic backtracking:

```ebnf
TelepathPacket   ::= ( HeaderList "::" )? Expression
HeaderList       ::= Directive ( " " Directive )*
Directive        ::= "@" [A-Z][A-Z0-9_]* ":" [^\s:{}()\[\]]+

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
KeyValue         ::= Key ":" Value
Key              ::= QuotedString | Identifier
Value            ::= QuotedString | "true" | "false" | "null"
                   | NumberLiteral | ArrayLiteral | ObjectLiteral | Symbol
ArrayLiteral     ::= "[" ( Value ( "," Value )* )? "]"
ObjectLiteral    ::= "{" ( KeyValue ( "," KeyValue )* )? "}"
```

### 3.1. Typed Payload Bijection Rules
1. Explicitly quoted strings (`"007"`, `"true"`, `"a, b"`, `"x]y"`) **MUST** be preserved as `string` values and **MUST NOT** be coerced to numbers or booleans, nor mutated by symbol encoders/decoders.
2. Unquoted `true` / `false` **MUST** deserialize to boolean values; unquoted `null` **MUST** deserialize to `null` / `None`.
3. Unquoted integer and IEEE-754 floating-point literals **MUST** deserialize to exact numeric types; nested `[...]` and `{...}` **MUST** deserialize recursively.
4. Under `on_oov="error"` (the normative default for `encode()`), unregistered `§` symbols outside quotes **MUST** raise `UnknownSymbolError`.

### 3.2. Normative Error Codes

| Error Code | Condition | Required Receiver Behavior |
| :--- | :--- | :--- |
| `ERR_01_LEX` | Invalid lexical token, bare `§`, or parenthesis argument `§ID(...)` | Reject packet deterministically before LLM invocation |
| `ERR_02_SYNTAX` | Unbalanced `[...]`, `{...}`, `(...)`, missing `::`, or trailing tokens | Reject packet deterministically |
| `ERR_03_PAYLOAD_SCHEMA` | Malformed `key:value`, $p \notin [0,1]$, or non-4-digit `cost_mantissa` | Reject before cryptographic MAC check |
| `ERR_04_ATTESTATION` | Non-monotonic timestamp/sequence or HMAC tag mismatch | Drop packet and log security event |
| `ERR_05_LEXICON_DRIFT` | `@LEX` mismatch or unknown `§X..` macro ID | Issue MCP `lookup_symbols` sync or request `sacred_jit` fallback |

---

## 4. Asymmetric Adaptive Bridge Requirements

To prevent both the `~1,084`-token full-codebook cold-start penalty and the **Flagship Reasoning Paradox** (deliberative models overthinking bare wire codes):

1. **Outbound Compression:** Senders **SHOULD** emit `Demotic Wire` to minimize output token generation cost and transport bytes.
2. **Inbound Adaptation (`src/adaptive_bridge.py`):**
   - When targeting a prompt-cached worker (`fast_cached_worker`), the bridge **MAY** pass `Demotic Wire` directly.
   - When targeting a deliberative reasoning model (`deliberative_reasoner`, e.g., Claude Sonnet/Opus, DeepSeek Pro/R1, o-series) or an uncached cold-start session, the bridge **MUST** expand opcodes to `Sacred Script` in CPU `0ms` and **SHOULD** prepend a **JIT Micro-Glossary** covering only the referenced symbols.
   - When targeting deterministic code runtimes (`deterministic_ast`), the bridge **MUST** parse directly to the validated AST (`schemas/telepath_ast.schema.json`).

---

## 5. Cryptographic Origin Attestation (`src/attestation.py`)

When origin attestation is enabled over untrusted multi-agent transports:
1. Sender and verifier **MUST** share a 256-bit session secret $S_0$ and initialize $H_0 = \text{SHA256}(\texttt{"TOAI\_TELEPATH\_GENESIS\_V541"} \;[\|\; \text{SHA256}(\text{core}) \;\|\; \text{SHA256}(\text{macro})])$.
2. Verifiers **MUST** enforce strict monotonicity on turn timestamp or logical sequence counter ($t_n > t_{n-1}$).
3. For quantized confidence $P_n = \lfloor p_n \times 10^4 \rfloor \in \{0,\dots,9999\}$, both parties **MUST** evaluate $\text{dom}(t_n, 0) = t_n$ and $\text{dom}(t_n, r) = t_n \,\|\, \text{uint16\_be}(r)$ ($r \ge 1$), selecting the minimum $r_n \ge 0$ such that:
   $$Y_n^{(r_n)} = P_n \oplus \text{trunc}_{16,\text{be}}\!\bigl(\text{HMAC-SHA256}(S_0,\, H_{n-1} \,\|\, \texttt{0x00} \,\|\, \text{dom}(t_n, r_n))\bigr) < 60{,}000$$
4. The wire causal arrow **MUST** carry exact 4-digit mantissa `c:0.xxxx` where $C_n = Y_n^{(r_n)} \bmod 10{,}000$, and both endpoints **MUST** advance $H_n = \text{SHA256}(H_{n-1} \,\|\, \texttt{0x00} \,\|\, \text{wire}_n)$.

---

## 6. Standard Transport Bindings

### 6.1. Model Context Protocol (MCP `2025-11-25`)
- Servers **MUST** support `initialize`, return no payload (`None` on stdio; HTTP `202 Accepted` with empty body on Streamable HTTP `POST /mcp`) for JSON-RPC notifications (`notifications/*`), and wrap `tools/call` responses in `CallToolResult` (`content`, `structuredContent`, `isError`).

### 6.2. Linux Foundation Agent2Agent (A2A `v1.0`)
- Servers **MUST** publish `/.well-known/agent-card.json` advertising `urn:toai:telepath:v5.5` under `capabilities.extensions` and `application/vnd.toai.telepath+text` in `defaultInputModes` / `defaultOutputModes`.
- In `mode="wire"`, senders **MUST NOT** duplicate expanded prose or redundant `rosettaLayer` copies inside the same wire packet.
