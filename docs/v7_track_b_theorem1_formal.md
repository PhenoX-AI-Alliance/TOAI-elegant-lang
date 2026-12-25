# TOAI-elegant-lang v7.0 Track B: Formal Specification of Demotic Wire Grammar, Depth Induction, and Left-Inverse Psi

## 1. Context and Scope

This document provides the formal specification for Section 2 of the TOAI-elegant-lang v6.0 / v7.0 (SCAP) specification, aligned directly with `src/grammar_compiler.py` (`ast_json_to_demotic` and `demotic_to_ast_json`).

Let `B_128` denote the immutable Base-128 opcode set (`0x00..0x7F`) and `D_k` denote a disjoint Domain-128 opcode set (`0x80..0xFF`, `1 <= |D_k| <= 128`, `B_128 \cap D_k = \emptyset`). Let `V = B_128 \cup D_k`, where every symbol `s \in V` matches `R_sym = ^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$`. Let `L(R_pack)` be the set of pack identifiers matching `R_pack = ^@PACK:([a-z0-9][a-z0-9_-]*):([0-9a-f]{8})$`.

Define the canonical AST core domain:

`A_core = L(R_pack) \times V \times Dict_fin \times P_16 \times V \times (V \cup {null})`

where `Dict_fin` is the set of finite JSON-serializable dictionaries with string keys (sorted lexicographically on emission), and `P_16 = {p \in [0.0, 1.0] : float(fmt_p(p)) = p}` is the representable probability set under `_format_probability` (`repr(p)` when non-scientific, otherwise `format(p, ".16f")` stripped of trailing zeros).

---

## 2. Formal BNF for Demotic Wire and Pairs (Section 2)

```bnf
Wire       ::= Pack " :: " Sigil Sym [ " [" Pairs "]" ] " -[p:" Prob "]-> " Sigil Sym [ " => " Sigil Sym ]
Sigil      ::= "\u00a7"
Pack       ::= "@PACK:" Domain ":" Hex8
Domain     ::= [a-z0-9][a-z0-9_-]*
Hex8       ::= [0-9a-f]{8}
Sym        ::= [A-Z][A-Z0-9]*("_" [A-Z0-9]+)*
Prob       ::= [0-9]+ ("." [0-9]+)?

Pairs      ::= Pair ("," Pair)*
Pair       ::= Key ":" Val
Key        ::= Ident | JsonString
Ident      ::= [A-Za-z_][A-Za-z0-9_-]*
JsonString ::= "\"" ( UnescapedAscii | EscapeSeq )* "\""
EscapeSeq  ::= "\\\"" | "\\\\" | "\\/" | "\\b" | "\\f" | "\\n" | "\\r" | "\\t" | "\\u" [0-9a-fA-F]{4}
Val        ::= JsonValue
```

Canonical Serialization Remarks:
1. In the reference serializer (`_format_demotic_payload` in `src/grammar_compiler.py`), canonical emission places a single space after each top-level comma (`", ".join(parts)`), while the parser (`_split_top_level_commas`) strips optional whitespace around `Pair` boundaries, treating `Pairs ::= Pair ("," ws Pair)*` with `ws ::= [ \t]*` as equivalent to the abstract BNF `Pairs ::= Pair ("," Pair)*`.
2. Every `Val` is serialized via `json.dumps(val, ensure_ascii=True, sort_keys=True, separators=(",", ":"))`, guaranteeing pure-ASCII encoding with no unescaped newlines, quotes, backslashes, or raw section sigils (`\u00a7` is escaped to `\u00a7` as ASCII `\u00a7`).
3. Every non-identifier `Key` (including the empty string `""`, keys with spaces, colons, commas, brackets, backslashes, or non-ASCII characters) is serialized via `json.dumps(key, ensure_ascii=True)` as a `JsonString`.

---

## 3. Inductive Definitions: String Boundary and Brace/Bracket Depth

Let `w \in W_valid` be a valid Demotic wire string of length `n = |w|`, indexed `0 <= i < n`.

### 3.1 Escape-Parity and String Membership (`in_str`, `bs`)

Define `bs(i) \in \mathbb{N}_0` (consecutive backslash run ending at index `i`) and `in_str(i) \in {True, False}` (whether `w[i]` lies inside a `JsonString` literal, inclusive of its opening quote and exclusive of the character immediately following its closing quote) inductively for `i >= 0`:

Base / Boundary (`i = -1`):
- `in_str(-1) = False`
- `bs(-1) = 0`

Inductive Step (`0 <= i < n`):
1. If `in_str(i - 1) = False`:
   - If `w[i] = '"'`: `in_str(i) = True`, `bs(i) = 0` (entering a `JsonString`).
   - Otherwise: `in_str(i) = False`, `bs(i) = 0` (outside strings, no `\` appears in `W_valid`).
2. If `in_str(i - 1) = True`:
   - If `w[i] = '\\'`: `in_str(i) = True`, `bs(i) = bs(i - 1) + 1`.
   - Else if `w[i] = '"'`:
     - If `bs(i - 1) mod 2 == 0` (even trailing backslashes, e.g., `"a\\"` has `bs = 2`): `in_str(i) = False`, `bs(i) = 0` (closing quote).
     - If `bs(i - 1) mod 2 == 1` (odd trailing backslashes, e.g., `"a\\\""` has `bs = 3`): `in_str(i) = True`, `bs(i) = 0` (escaped literal quote).
   - Otherwise: `in_str(i) = True`, `bs(i) = 0`.

Define the outside-string index set `O(w) = { i \in {0, ..., n - 1} : not in_str(i) and (i == 0 or not in_str(i - 1) or (w[i] == '"' and bs(i - 1) mod 2 == 0)) }`. Practically, structural tokens `[` `]` `{` `}` `,` `:` outside JSON strings occur only at indices `i` where `in_str(i) = False`.

### 3.2 Inductive `bracket_depth` and `brace_depth`

Suppose the optional payload block begins at index `i_0` where `w[i_0] = '['` and `i_0` immediately follows `pack_id + " :: " + Sigil + src_op + " "`. Define `bracket_depth(i)` and `brace_depth(i)` inductively for `i >= i_0`:

Base (`i = i_0`):
- `bracket_depth(i_0) = 1`
- `brace_depth(i_0) = 0`

Inductive Step (`i > i_0`):
- If `in_str(i) = True`:
  - `bracket_depth(i) = bracket_depth(i - 1)`
  - `brace_depth(i) = brace_depth(i - 1)`
- If `in_str(i) = False`:
  - `bracket_depth(i) = bracket_depth(i - 1) + 1` if `w[i] = '['`, `- 1` if `w[i] = ']'`, else `bracket_depth(i - 1)`
  - `brace_depth(i) = brace_depth(i - 1) + 1` if `w[i] = '{'`, `- 1` if `w[i] = '}'`, else `brace_depth(i - 1)`

Key Invariants (Theorem 1 Dyck-Depth Lemma):
1. Within any valid RFC 8259 JSON array or object inside `Pairs`, `[` / `]` and `{` / `}` form well-nested Dyck words outside strings, so for every `i` strictly inside the outer `[...]` block:
   `bracket_depth(i) >= 1` and `brace_depth(i) >= 0`.
2. The outer payload closing bracket `i*` is uniquely the smallest index `i > i_0` with `in_str(i) = False` and `bracket_depth(i) = 0`.
3. Top-level pair separators inside `w[i_0 + 1 : i*]` are uniquely the indices `i` with `in_str(i) = False`, `w[i] = ','`, `bracket_depth(i) = 1`, and `brace_depth(i) = 0`.

---

## 4. Explicit Left-Inverse Algorithm `Psi : W_valid -> A_core`

The following deterministic pseudocode specifies the exact left-inverse `Psi` implemented by `demotic_to_ast_json` in `src/grammar_compiler.py`.

```text
Algorithm Psi(w, V):
  Input : wire string w, allowed symbol set V
  Output: 6-tuple (pack_id, src_op, payload, confidence_p, dst_op, fallback_op)

  1. w := strip(w)
     Match prefix "^(@PACK:[a-z0-9][a-z0-9_-]*:[0-9a-f]{8})\\s*::\\s*(.+)$" on w
     -> extract pack_id and body.

  2. Require body starts with Sigil ("\u00a7"); advance pos := len(Sigil).
     Match maximal symbol R_sym at body[pos:] -> extract src_op; require src_op in V.
     Advance pos past src_op and horizontal whitespace.

  3. payload := {}
     If pos < len(body) and body[pos] == "[":
       // Scan outer [...] via inductive in_str / escape / bracket_depth
       i_0 := pos
       depth := 0, in_quote := False, escape := False, idx := i_0
       While idx < len(body):
         ch := body[idx]
         If escape: escape := False
         Elif ch == "\\": escape := True
         Elif in_quote:
           If ch == '"': in_quote := False
         Else:
           If ch == '"': in_quote := True
           Elif ch == "[": depth := depth + 1
           Elif ch == "]":
             depth := depth - 1
             If depth == 0:
               i_star := idx
               Break
         idx := idx + 1
       If i_star not found: raise ValueError("Unterminated payload block")

       inner := strip(body[i_0 + 1 : i_star])
       If inner != "":
         // Split inner at indices where not in_quote and not escape
         // and bracket_depth == 0 and brace_depth == 0 and ch == ","
         items := SplitTopLevelCommas(inner)
         For each item in items:
           If item starts with '"':
             (key, end_idx) := JsonRawDecode(item)
             val_raw := strip_leading_colon(item[end_idx:])
           Else:
             (key_raw, val_raw) := split_first(item, ":")
             key := strip(key_raw); require key matches Ident
           payload[key] := JsonLoads(strip(val_raw))
       pos := i_star + 1
       Advance pos past whitespace.

  4. Match tail "^-\\[p:([0-9]+(?:\\.[0-9]+)?)\\]->\\s*\u00a7([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*)(?:\\s*=>\\s*\u00a7([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*))?$"
     on strip(body[pos:]):
       confidence_p := float(group_1); require 0.0 <= confidence_p <= 1.0
       dst_op := group_2; require dst_op in V
       fallback_op := group_3 (or None if omitted); if not None, require fallback_op in V

  5. Return (pack_id, src_op, payload, confidence_p, dst_op, fallback_op).
```

By Theorem 1, for every `a = (thought_opt, pack_id, src_op, payload, confidence_p, dst_op, fallback_op)` with `confidence_p \in P_16` and `src_op, dst_op \in V`, `fallback_op \in V \cup {None}`, we have `Psi(Phi(a)) = (pack_id, src_op, payload, confidence_p, dst_op, fallback_op)`, and `Phi(Psi(Phi(a))) = Phi(a)`.
