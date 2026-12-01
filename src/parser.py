"""
TOAI-elegant-lang Conflict-Free LL(1) EBNF Tokenizer & Recursive-Descent AST Parser (v5.5)
=========================================================================================
Zero-dependency deterministic O(L) parser for Telepath packets:
  - Headers: `@VER:5.5`, `@LEX:a1b2c3d4`, `@CTX:DOMAIN :: ...`
  - Symbols: `§S01`, `§X64`, `§SYS_RESOURCE_ARBITER` (with chained symbols & `[k:v]` payloads)
  - Causal & Control Operators: `-[p:0.99, c:0.0123]->`, `=>`, `->`, `<-`, `!->`, `?`, `||`, `+`, `>`
  - Scopes & Grouping: `> { ... }`, `{ ... }`, `( ... )`

Also retains backwards-compatible `parse_telepath_expr(expression_str)`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, Union


class TelepathSyntaxError(ValueError):
    """Structured syntax/schema error raised by the LL(1) Telepath parser."""

    def __init__(self, code: str, message: str, position: int = -1):
        self.code = code
        self.position = position
        loc = f" at char {position}" if position >= 0 else ""
        super().__init__(f"[{code}] {message}{loc}")


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    pos: int


_COST_MANTISSA_RE = re.compile(r"^0\.[0-9]{4}$")
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_\-]*")
_NUMBER_RE = re.compile(r"[+-]?(?:[0-9]+\.[0-9]*|\.[0-9]+|[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _scan_bracket_block(text: str, start: int) -> Tuple[str, int]:
    """Scan a balanced `[...]` block starting at `start` (which points to `[`)."""
    n = len(text)
    depth = 0
    in_quote: Optional[str] = None
    escape = False
    i = start
    while i < n:
        ch = text[i]
        if escape:
            escape = False
        elif ch == "\\":
            escape = True
        elif in_quote is not None:
            if ch == in_quote:
                in_quote = None
        else:
            if ch in ('"', "'"):
                in_quote = ch
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1], i + 1
        i += 1
    raise TelepathSyntaxError("ERR_02_SYNTAX", "Unterminated '[' payload block", start)


def _scan_causal_arrow(text: str, start: int) -> Tuple[str, int]:
    """Scan `-[...]->` starting at `start` (`-[`)."""
    n = len(text)
    in_quote: Optional[str] = None
    escape = False
    i = start + 2
    while i < n:
        ch = text[i]
        if escape:
            escape = False
        elif ch == "\\":
            escape = True
        elif in_quote is not None:
            if ch == in_quote:
                in_quote = None
        else:
            if ch in ('"', "'"):
                in_quote = ch
            elif ch == "]" and i + 2 < n and text[i : i + 3] == "]->":
                return text[start : i + 3], i + 3
        i += 1
    raise TelepathSyntaxError("ERR_02_SYNTAX", "Unterminated causal arrow '-[...]->'", start)


def tokenize_telepath(text: str) -> List[Token]:
    """Deterministically tokenize a Telepath packet in O(L) time."""
    if not isinstance(text, str) or not text.strip():
        raise TelepathSyntaxError("ERR_01_LEX", "Empty or non-string Telepath packet", 0)

    tokens: List[Token] = []
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue

        # Multi-character operators
        if text.startswith("::", i):
            tokens.append(Token("DOUBLE_COLON", "::", i))
            i += 2
            continue
        if text.startswith("-[", i):
            raw_arrow, next_i = _scan_causal_arrow(text, i)
            tokens.append(Token("CAUSAL_ARROW", raw_arrow, i))
            i = next_i
            continue
        if text.startswith("!->", i):
            tokens.append(Token("OP", "!->", i))
            i += 3
            continue
        if text.startswith("=>", i):
            tokens.append(Token("OP", "=>", i))
            i += 2
            continue
        if text.startswith("->", i):
            tokens.append(Token("OP", "->", i))
            i += 2
            continue
        if text.startswith("<-", i):
            tokens.append(Token("OP", "<-", i))
            i += 2
            continue
        if text.startswith("||", i):
            tokens.append(Token("OP", "||", i))
            i += 2
            continue

        # Single-char operators & delimiters
        if ch in ("?", "+", ">", ","):
            tokens.append(Token("OP", ch, i))
            i += 1
            continue
        if ch in ("{", "}", "(", ")"):
            tokens.append(Token(ch, ch, i))
            i += 1
            continue
        if ch == "[":
            block, next_i = _scan_bracket_block(text, i)
            tokens.append(Token("PAYLOAD", block, i))
            i = next_i
            continue

        # Header directives: @CTX:DOMAIN, @VER:5.5, @LEX:a1b2c3d4
        if ch == "@":
            m = re.match(r"@([A-Z][A-Z0-9_]*):([^\s:{}()\[\]]+)", text[i:])
            if not m:
                raise TelepathSyntaxError("ERR_01_LEX", f"Malformed header directive near '{text[i:i+16]}'", i)
            tokens.append(Token("DIRECTIVE", m.group(0), i))
            i += len(m.group(0))
            continue

        # Telepath symbols: §S01, §X64, §SYS_RESOURCE_ARBITER
        if ch == "§":
            m = re.match(r"§[A-Za-z0-9_]+", text[i:])
            if not m:
                raise TelepathSyntaxError("ERR_01_LEX", "Bare '§' without identifier", i)
            tokens.append(Token("SYMBOL", m.group(0), i))
            i += len(m.group(0))
            continue

        raise TelepathSyntaxError("ERR_01_LEX", f"Unexpected character '{ch}' outside payload/header", i)

    tokens.append(Token("EOF", "", n))
    return tokens


def _parse_payload_kv(raw_block: str, pos: int) -> Dict[str, Any]:
    """Parse `[k:v, ...]` using codec's quote-aware stateful parser."""
    from codec import ElegantCodec

    inner = raw_block[1:-1].strip()
    if not inner:
        return {}
    out: Dict[str, Any] = {}
    for seg in ElegantCodec._split_top_level_comma(inner):
        kv = ElegantCodec._parse_kv_item(seg)
        if kv is None:
            raise TelepathSyntaxError("ERR_03_PAYLOAD_SCHEMA", f"Invalid key:value entry '{seg}' in payload", pos)
        out[kv[0]] = kv[1]
    return out


def _parse_causal_arrow_meta(raw_arrow: str, pos: int, strict_cost_mantissa: bool = False) -> Dict[str, Any]:
    """Parse `-[p:0.99, c:0.0123]->` edge attributes."""
    from codec import ElegantCodec

    inner = raw_arrow[2:-3].strip()
    if not inner:
        raise TelepathSyntaxError("ERR_03_PAYLOAD_SCHEMA", "Empty causal arrow '-[ ]->'", pos)

    meta: Dict[str, Any] = {}
    raw_strs: Dict[str, str] = {}
    for seg in ElegantCodec._split_top_level_comma(inner):
        if ":" not in seg:
            raise TelepathSyntaxError("ERR_03_PAYLOAD_SCHEMA", f"Missing ':' in causal arrow segment '{seg}'", pos)
        k_raw, v_raw = seg.split(":", 1)
        k = k_raw.strip()
        v_str = v_raw.strip()
        raw_strs[k] = v_str
        kv = ElegantCodec._parse_kv_item(seg)
        if kv is None:
            raise TelepathSyntaxError("ERR_03_PAYLOAD_SCHEMA", f"Malformed causal edge attribute '{seg}'", pos)
        meta[kv[0]] = kv[1]

    if "p" in meta:
        if not isinstance(meta["p"], (int, float)) or not (0.0 <= float(meta["p"]) <= 1.0):
            raise TelepathSyntaxError("ERR_03_PAYLOAD_SCHEMA", f"Probability 'p' out of [0, 1]: {meta['p']!r}", pos)

    cost_key = "c" if "c" in raw_strs else ("cost" if "cost" in raw_strs else None)
    if strict_cost_mantissa:
        if cost_key is None or not _COST_MANTISSA_RE.match(raw_strs[cost_key]):
            raise TelepathSyntaxError(
                "ERR_03_PAYLOAD_SCHEMA",
                f"Strict 4-digit cost_mantissa (0.xxxx) required, got {raw_strs.get(cost_key)!r}",
                pos,
            )

    return meta


class _LL1Parser:
    """Recursive-descent LL(1) parser for Telepath expressions."""

    def __init__(self, tokens: List[Token], strict_cost_mantissa: bool = False):
        self.tokens = tokens
        self.idx = 0
        self.strict_cost_mantissa = strict_cost_mantissa

    def peek(self) -> Token:
        return self.tokens[self.idx]

    def consume(self, expected_kind: Optional[str] = None) -> Token:
        tok = self.tokens[self.idx]
        if expected_kind is not None and tok.kind != expected_kind:
            raise TelepathSyntaxError(
                "ERR_02_SYNTAX",
                f"Expected {expected_kind}, got {tok.kind} ({tok.value!r})",
                tok.pos,
            )
        self.idx += 1
        return tok

    def parse_packet(self) -> Dict[str, Any]:
        headers: Dict[str, str] = {}
        context: Optional[str] = None

        while self.peek().kind == "DIRECTIVE":
            d = self.consume("DIRECTIVE")
            key, val = d.value[1:].split(":", 1)
            headers[key] = val
            if key == "CTX":
                context = val

        if self.peek().kind == "DOUBLE_COLON":
            self.consume("DOUBLE_COLON")
            if not headers:
                raise TelepathSyntaxError("ERR_02_SYNTAX", "Unexpected '::' without preceding directive", self.peek().pos)
        elif headers:
            raise TelepathSyntaxError("ERR_02_SYNTAX", "Expected '::' after header directives", self.peek().pos)

        body = self.parse_expr()
        if self.peek().kind != "EOF":
            tok = self.peek()
            raise TelepathSyntaxError("ERR_02_SYNTAX", f"Unexpected trailing token {tok.value!r}", tok.pos)

        return {
            "type": "Packet",
            "headers": headers,
            "context": context,
            "body": body,
        }

    def parse_expr(self) -> Dict[str, Any]:
        """Parse binary operator chains (left-associative sequence of edges/operators)."""
        left = self.parse_primary()
        while self.peek().kind in ("CAUSAL_ARROW", "OP"):
            op_tok = self.consume()
            if op_tok.kind == "CAUSAL_ARROW":
                edge_meta = _parse_causal_arrow_meta(op_tok.value, op_tok.pos, self.strict_cost_mantissa)
                right = self.parse_primary()
                left = {
                    "type": "CausalTransition",
                    "meta": edge_meta,
                    "raw_op": op_tok.value,
                    "left": left,
                    "right": right,
                }
            else:
                # Special handling: `> { ... }`
                if op_tok.value == ">" and self.peek().kind == "{":
                    right = self.parse_braced_scope()
                    left = {
                        "type": "ScopeContains",
                        "op": ">",
                        "left": left,
                        "right": right,
                    }
                else:
                    right = self.parse_primary()
                    left = {
                        "type": "BinaryOp",
                        "op": op_tok.value,
                        "left": left,
                        "right": right,
                    }
        return left

    def parse_braced_scope(self) -> Dict[str, Any]:
        self.consume("{")
        inner = self.parse_expr()
        self.consume("}")
        return {"type": "ScopeBlock", "body": inner}

    def parse_primary(self) -> Dict[str, Any]:
        tok = self.peek()
        if tok.kind == "(":
            self.consume("(")
            inner = self.parse_expr()
            self.consume(")")
            payloads = self._consume_optional_payloads()
            node: Dict[str, Any] = {"type": "Group", "body": inner}
            if payloads:
                node["payloads"] = payloads
            return node

        if tok.kind == "{":
            node = self.parse_braced_scope()
            payloads = self._consume_optional_payloads()
            if payloads:
                node["payloads"] = payloads
            return node

        if tok.kind == "SYMBOL":
            calls: List[Dict[str, Any]] = []
            while self.peek().kind == "SYMBOL":
                sym = self.consume("SYMBOL").value
                payloads = self._consume_optional_payloads()
                calls.append({"symbol": sym, "payloads": payloads})
            node: Dict[str, Any] = {
                "type": "SymbolCall",
                "symbols": [c["symbol"] for c in calls],
                "primary_symbol": calls[0]["symbol"],
                "payloads": [p for c in calls for p in c["payloads"]],
            }
            if len(calls) > 1:
                node["chained_calls"] = calls
            if self.peek().kind == "{":
                node["attached_scope"] = self.parse_braced_scope()
            return node

        raise TelepathSyntaxError(
            "ERR_02_SYNTAX",
            f"Expected symbol, '(', or '{{', got {tok.kind} ({tok.value!r})",
            tok.pos,
        )

    def _consume_optional_payloads(self) -> List[Dict[str, Any]]:
        payloads: List[Dict[str, Any]] = []
        while self.peek().kind == "PAYLOAD":
            p_tok = self.consume("PAYLOAD")
            payloads.append(_parse_payload_kv(p_tok.value, p_tok.pos))
        return payloads


def parse_telepath_ast(text: str, strict_cost_mantissa: bool = False) -> Dict[str, Any]:
    """Parse a full Telepath packet string into a deterministic AST dict."""
    tokens = tokenize_telepath(text)
    parser = _LL1Parser(tokens, strict_cost_mantissa=strict_cost_mantissa)
    return parser.parse_packet()


def validate_telepath_packet(
    text: str,
    strict_cost_mantissa: bool = False,
) -> Tuple[bool, Union[Dict[str, Any], Dict[str, Any]]]:
    """Validate a Telepath packet and return `(True, ast)` or `(False, error_dict)`."""
    try:
        ast_obj = parse_telepath_ast(text, strict_cost_mantissa=strict_cost_mantissa)
        return True, ast_obj
    except TelepathSyntaxError as e:
        return False, {"code": e.code, "message": str(e), "position": e.position}


def parse_telepath_expr(expression_str: str) -> Dict[str, Any]:
    """
    Backwards-compatible simple transition parser (`A -[p:0.9, r:1.0]-> B`).
    Supports both legacy bare identifiers and canonical `§`-prefixed Telepath packets.
    """
    pattern = re.compile(r"^\s*([A-Za-z0-9_]+)\s*-\[([^\]]+)\]->\s*([A-Za-z0-9_]+)\s*$")
    match = pattern.match(expression_str)
    if match:
        source, meta_str, target = match.group(1), match.group(2), match.group(3)
        prob = None
        reward = None
        for part in meta_str.split(","):
            part = part.strip()
            if ":" in part:
                key, val = part.split(":", 1)
                key = key.strip()
                val = val.strip()
                if key == "p":
                    prob = float(val)
                elif key == "r":
                    reward = float(val)
        return {
            "source": source,
            "target": target,
            "probability": prob,
            "reward": reward,
            "raw_meta": meta_str,
        }

    # Fall back to canonical LL(1) AST parser when `§` or `@CTX:` is present
    ast_obj = parse_telepath_ast(expression_str)
    body = ast_obj.get("body", {})
    if body.get("type") == "CausalTransition":
        meta = body.get("meta", {})
        return {
            "source": body["left"].get("primary_symbol", ""),
            "target": body["right"].get("primary_symbol", ""),
            "probability": meta.get("p"),
            "reward": meta.get("r"),
            "cost": meta.get("c", meta.get("cost")),
            "ast": ast_obj,
        }
    return {"ast": ast_obj}
