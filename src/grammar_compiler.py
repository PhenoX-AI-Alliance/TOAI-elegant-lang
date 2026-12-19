#!/usr/bin/env python3
"""
TOAI-elegant-lang v6.0 (SCAP) LL(1) -> GBNF / Ollama Strict Schema Compiler.

Zero-dependency, pure-ASCII compiler using Python 3.12 standard library only.
Deterministically compiles Base-128 (0x00..0x7F) and Domain-128 (0x80..0xFF)
immutable packs into:
  1. llama.cpp / llama-server GBNF grammars (OOV symbols structurally forbidden)
  2. Ollama /api/chat Structured Output JSON Schemas (Think First, Format Later)
  3. Zero-overhead CPU bijective converters between Strict AST JSON and Demotic Wire
"""

from __future__ import annotations

import argparse
import functools
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple, Union

SIGIL = "\u00a7"
GBNF_SIGIL_ESCAPE = r"\u00a7"

SYMBOL_PATTERN = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$")
PACK_ID_PATTERN = re.compile(r"^@PACK:([a-z0-9][a-z0-9_-]*):([0-9a-f]{8})$")
IDENT_KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent
_PKG_LEXICON_DIR = PACKAGE_DIR / "lexicon"
_REPO_LEXICON_DIR = REPO_ROOT / "lexicon"
DEFAULT_BASE_128_PATH = (
    _PKG_LEXICON_DIR / "base_128.json"
    if (_PKG_LEXICON_DIR / "base_128.json").is_file()
    else _REPO_LEXICON_DIR / "base_128.json"
)
DEFAULT_PACKS_DIR = (
    _PKG_LEXICON_DIR / "packs"
    if (_PKG_LEXICON_DIR / "packs").is_dir()
    else _REPO_LEXICON_DIR / "packs"
)
DEFAULT_V2_PACK_PATH = DEFAULT_PACKS_DIR / "toai_v2_pipeline_8497debc.json"

_REQUIRED_AST_KEYS = (
    "pack_id",
    "src_op",
    "payload",
    "confidence_p",
    "dst_op",
    "fallback_op",
)
_ALLOWED_AST_KEYS = frozenset((*_REQUIRED_AST_KEYS, "thought"))

_DEMOTIC_PACKET_RE = re.compile(
    r"^(@PACK:[a-z0-9][a-z0-9_-]*:[0-9a-f]{8})\s*::\s*(.+)$"
)


def _validate_ascii_symbol(symbol: Any) -> str:
    """Validate that a symbol is a pure-ASCII UPPER_SNAKE_CASE identifier."""
    if not isinstance(symbol, str) or not symbol:
        raise ValueError(f"Invalid symbol (must be non-empty str): {symbol!r}")
    if not symbol.isascii():
        raise ValueError(f"Symbol must be pure ASCII: {symbol!r}")
    if not SYMBOL_PATTERN.fullmatch(symbol):
        raise ValueError(
            f"Symbol must match {SYMBOL_PATTERN.pattern}: {symbol!r}"
        )
    return symbol


def _extract_symbols_from_lexicon_doc(doc: Any, source_label: str) -> Set[str]:
    """Extract and validate symbols from a base_128 or domain pack JSON dict."""
    if not isinstance(doc, dict):
        raise ValueError(f"Invalid lexicon JSON object in {source_label}")

    symbols: Set[str] = set()
    slots = doc.get("slots")
    if isinstance(slots, list):
        for entry in slots:
            if isinstance(entry, dict) and "symbol" in entry:
                symbols.add(_validate_ascii_symbol(entry["symbol"]))

    symbols_map = doc.get("symbols")
    if isinstance(symbols_map, dict):
        for sym in symbols_map.keys():
            symbols.add(_validate_ascii_symbol(sym))

    if not symbols:
        raise ValueError(f"No symbols found in {source_label}")
    return symbols


def _load_json_file(path: Path, label: str) -> Dict[str, Any]:
    """Load a JSON object file with descriptive errors."""
    if not path.is_file():
        raise FileNotFoundError(f"{label} not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{label} must be a JSON object: {path}")
    return data


def _resolve_input_file(
    path_arg: Optional[Union[str, Path]],
    default_path: Path,
) -> Path:
    """Resolve explicit path with safe package-bundled fallback for relative paths."""
    if path_arg is None:
        return default_path
    candidate = Path(path_arg)
    if candidate.is_file():
        return candidate
    if not candidate.is_absolute():
        for root in (PACKAGE_DIR, REPO_ROOT):
            bundled = root / candidate
            if bundled.is_file():
                return bundled
    return candidate


def _load_lexicon_context(
    base_path: Optional[Union[str, Path]],
    pack_path: Optional[Union[str, Path]],
) -> Tuple[str, str, str, List[str]]:
    """
    Load Base-128 and Domain-128 pack files and return:
      (pack_id, domain, hex8, sorted_allowed_symbols)
    """
    resolved_base = _resolve_input_file(base_path, DEFAULT_BASE_128_PATH)
    resolved_pack = _resolve_input_file(pack_path, DEFAULT_V2_PACK_PATH)

    base_doc = _load_json_file(resolved_base, "Base-128 lexicon")
    pack_doc = _load_json_file(resolved_pack, "Domain-128 pack")

    pack_id = pack_doc.get("pack_id")
    if not isinstance(pack_id, str):
        raise ValueError(f"Missing or non-string pack_id in {resolved_pack}")
    match = PACK_ID_PATTERN.fullmatch(pack_id)
    if not match:
        raise ValueError(f"Invalid pack_id format in {resolved_pack}: {pack_id!r}")
    domain, hex8 = match.group(1), match.group(2)

    base_symbols = _extract_symbols_from_lexicon_doc(base_doc, str(resolved_base))
    pack_symbols = _extract_symbols_from_lexicon_doc(pack_doc, str(resolved_pack))
    allowed_symbols = sorted(base_symbols | pack_symbols)
    return pack_id, domain, hex8, allowed_symbols


def _escape_gbnf_literal(text: str) -> str:
    """Escape a pure-ASCII string for safe embedding inside GBNF double quotes."""
    if not text.isascii():
        raise ValueError(f"GBNF literal must be pure ASCII: {text!r}")
    return (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def compile_gbnf(
    base_path: Optional[Union[str, Path]] = None,
    pack_path: Optional[Union[str, Path]] = None,
) -> str:
    """
    Compile Base-128 + Domain-128 into a deterministic llama.cpp GBNF grammar.

    Only registered symbols from Base-128 and the target Domain-128 pack are
    enumerated in the `symbol` rule, structurally preventing OOV symbol invention.
    """
    pack_id, _domain, _hex8, allowed_symbols = _load_lexicon_context(base_path, pack_path)
    escaped_pack_id = _escape_gbnf_literal(pack_id)
    symbol_alts = " | ".join(f'"{_escape_gbnf_literal(sym)}"' for sym in allowed_symbols)

    lines = [
        f"# TOAI-elegant-lang v6.0 (SCAP) Deterministic GBNF for {pack_id}",
        f"# Allowed symbols: {len(allowed_symbols)}",
        "root ::= packet",
        'packet ::= header ws "::" ws causal-expr',
        "header ::= pack-id",
        f'pack-id ::= "{escaped_pack_id}"',
        'causal-expr ::= op-call ws causal-arrow ws op-call (ws "=>" ws op-call)?',
        "op-call ::= sigil symbol (ws payload)?",
        f'sigil ::= "{GBNF_SIGIL_ESCAPE}"',
        f"symbol ::= {symbol_alts}",
        'causal-arrow ::= "-[p:" probability "]->"',
        'probability ::= ("0" ("." [0-9]+)?) | ("1" (".0" [0]*)?)',
        'payload ::= "[" ws (kv-pair (ws "," ws kv-pair)*)? ws "]"',
        'kv-pair ::= ident ws ":" ws json-value',
        "ident ::= [A-Za-z_][A-Za-z0-9_-]*",
        'json-value ::= json-string | json-number | json-object | json-array | "true" | "false" | "null"',
        r'json-string ::= "\"" ([^"\\] | "\\" .)* "\""',
        'json-number ::= "-"? ("0" | [1-9][0-9]*) ("." [0-9]+)? ([eE] [-+]? [0-9]+)?',
        'json-object ::= "{" ws (json-string ws ":" ws json-value (ws "," ws json-string ws ":" ws json-value)*)? ws "}"',
        'json-array ::= "[" ws (json-value (ws "," ws json-value)*)? ws "]"',
        "ws ::= [ \\t]*",
    ]
    return "\n".join(lines) + "\n"


def compile_ollama_schema(
    base_path: Optional[Union[str, Path]] = None,
    pack_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """
    Compile Base-128 + Domain-128 into an Ollama /api/chat Strict JSON Schema.

    Follows the Think First, Format Later design with `thought` placed first,
    `pack_id` locked via `const`, and all opcode fields locked to registered symbols.
    """
    pack_id, domain, hex8, allowed_symbols = _load_lexicon_context(base_path, pack_path)
    enum_copy_src = list(allowed_symbols)
    enum_copy_dst = list(allowed_symbols)
    enum_copy_fb = list(allowed_symbols)

    return {
        "type": "object",
        "title": f"TOAI_SCAP_{domain}_{hex8}",
        "properties": {
            "thought": {
                "type": "string",
            },
            "pack_id": {
                "type": "string",
                "const": pack_id,
            },
            "src_op": {
                "type": "string",
                "enum": enum_copy_src,
            },
            "payload": {
                "type": "object",
            },
            "confidence_p": {
                "type": "number",
                "minimum": 0.0,
                "maximum": 1.0,
            },
            "dst_op": {
                "type": "string",
                "enum": enum_copy_dst,
            },
            "fallback_op": {
                "anyOf": [
                    {
                        "type": "string",
                        "enum": enum_copy_fb,
                    },
                    {
                        "type": "null",
                    },
                ],
            },
        },
        "required": [
            "thought",
            "pack_id",
            "src_op",
            "payload",
            "confidence_p",
            "dst_op",
            "fallback_op",
        ],
        "additionalProperties": False,
    }


@functools.lru_cache(maxsize=64)
def _cached_allowed_symbols(
    base_path_str: str,
    pack_path_str: str,
) -> Tuple[str, frozenset[str]]:
    """Cache resolved pack_id and allowed symbols for 0ms wire validation."""
    pack_id, _domain, _hex8, allowed = _load_lexicon_context(base_path_str, pack_path_str)
    return pack_id, frozenset(allowed)


def _resolve_allowed_for_pack_id(
    pack_id: str,
    base_path: Optional[Union[str, Path]] = None,
    pack_path: Optional[Union[str, Path]] = None,
) -> frozenset[str]:
    """Resolve allowed symbol set from explicit paths or canonical pack_id lookup."""
    match = PACK_ID_PATTERN.fullmatch(pack_id)
    if not match:
        raise ValueError(f"Invalid pack_id format: {pack_id!r}")
    domain, hex8 = match.group(1), match.group(2)

    resolved_base = _resolve_input_file(base_path, DEFAULT_BASE_128_PATH)
    if pack_path is not None:
        resolved_pack = _resolve_input_file(pack_path, DEFAULT_V2_PACK_PATH)
    else:
        pkg_pack = _PKG_LEXICON_DIR / "packs" / f"{domain}_{hex8}.json"
        repo_pack = _REPO_LEXICON_DIR / "packs" / f"{domain}_{hex8}.json"
        resolved_pack = pkg_pack if pkg_pack.is_file() else repo_pack

    if not resolved_pack.is_file():
        raise ValueError(f"Domain pack not found for pack_id {pack_id!r}: {resolved_pack}")

    loaded_pack_id, allowed = _cached_allowed_symbols(
        str(resolved_base.resolve()),
        str(resolved_pack.resolve()),
    )
    if loaded_pack_id != pack_id:
        raise ValueError(
            f"pack_id mismatch: AST has {pack_id!r}, pack file has {loaded_pack_id!r}"
        )
    return allowed


def _format_probability(value: Any) -> str:
    """Validate confidence_p in [0.0, 1.0] and format without rounding loss."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"confidence_p must be a finite number in [0.0, 1.0], got {value!r}")
    prob = float(value)
    if not math.isfinite(prob) or prob < 0.0 or prob > 1.0:
        raise ValueError(f"confidence_p out of range [0.0, 1.0]: {value!r}")

    text = repr(prob)
    if "e" not in text and "E" not in text:
        return text
    fixed = format(prob, ".16f").rstrip("0")
    if fixed.endswith("."):
        fixed += "0"
    return fixed


def _format_demotic_payload(payload: Any) -> str:
    """Format AST payload dict into deterministic canonical `[k:v, ...]` string."""
    if not isinstance(payload, dict):
        raise ValueError(f"payload must be a dict, got {type(payload).__name__}")
    if not payload:
        return ""

    parts: List[str] = []
    for key in sorted(payload.keys(), key=lambda item: str(item)):
        if not isinstance(key, str):
            raise ValueError(f"payload keys must be strings, got {key!r}")
        encoded_val = json.dumps(
            payload[key],
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
        )
        if IDENT_KEY_PATTERN.fullmatch(key):
            parts.append(f"{key}:{encoded_val}")
        else:
            encoded_key = json.dumps(key, ensure_ascii=True)
            parts.append(f"{encoded_key}:{encoded_val}")
    return "[" + ", ".join(parts) + "]"


def ast_json_to_demotic(
    ast_obj: Dict[str, Any],
    *,
    base_path: Optional[Union[str, Path]] = None,
    pack_path: Optional[Union[str, Path]] = None,
    allowed_symbols: Optional[Iterable[str]] = None,
) -> str:
    """
    Bijectively convert a Strict JSON Schema AST dict into a Demotic Wire string.

    Performs zero-LLM-cost validation of `pack_id`, `confidence_p`, `payload`, and
    all opcodes (`src_op`, `dst_op`, `fallback_op`) against registered symbols.
    """
    if not isinstance(ast_obj, dict):
        raise ValueError(f"ast_obj must be a dict, got {type(ast_obj).__name__}")

    unknown_keys = set(ast_obj.keys()) - _ALLOWED_AST_KEYS
    if unknown_keys:
        raise ValueError(f"Unexpected AST keys: {', '.join(sorted(unknown_keys))}")

    missing_keys = [key for key in _REQUIRED_AST_KEYS if key not in ast_obj]
    if missing_keys:
        raise ValueError(f"Missing required AST keys: {', '.join(missing_keys)}")

    if "thought" in ast_obj and not isinstance(ast_obj["thought"], str):
        raise ValueError("AST field 'thought' must be a string when provided")

    pack_id = ast_obj["pack_id"]
    if not isinstance(pack_id, str) or not PACK_ID_PATTERN.fullmatch(pack_id):
        raise ValueError(f"Invalid pack_id: {pack_id!r}")

    if allowed_symbols is not None:
        valid_set = frozenset(_validate_ascii_symbol(s) for s in allowed_symbols)
    else:
        valid_set = _resolve_allowed_for_pack_id(
            pack_id,
            base_path=base_path,
            pack_path=pack_path,
        )

    src_op = ast_obj["src_op"]
    if not isinstance(src_op, str) or src_op not in valid_set:
        raise ValueError(f"Unregistered or invalid src_op symbol: {src_op!r}")

    dst_op = ast_obj["dst_op"]
    if not isinstance(dst_op, str) or dst_op not in valid_set:
        raise ValueError(f"Unregistered or invalid dst_op symbol: {dst_op!r}")

    fallback_op = ast_obj["fallback_op"]
    if fallback_op is not None:
        if not isinstance(fallback_op, str) or fallback_op not in valid_set:
            raise ValueError(f"Unregistered or invalid fallback_op symbol: {fallback_op!r}")

    p_str = _format_probability(ast_obj["confidence_p"])
    payload_str = _format_demotic_payload(ast_obj["payload"])

    src_segment = f"{SIGIL}{src_op}" + (f" {payload_str}" if payload_str else "")
    dst_segment = f"{SIGIL}{dst_op}"
    fb_segment = f" => {SIGIL}{fallback_op}" if fallback_op is not None else ""
    return f"{pack_id} :: {src_segment} -[p:{p_str}]-> {dst_segment}{fb_segment}"


def _scan_bracket_block(text: str, start: int) -> Tuple[str, int]:
    """Scan a balanced `[...]` block preserving quoted strings and escapes."""
    n = len(text)
    depth = 0
    in_quote = False
    escape = False
    idx = start
    while idx < n:
        ch = text[idx]
        if escape:
            escape = False
        elif ch == "\\":
            escape = True
        elif in_quote:
            if ch == '"':
                in_quote = False
        else:
            if ch == '"':
                in_quote = True
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    return text[start : idx + 1], idx + 1
        idx += 1
    raise ValueError(f"Unterminated payload block at index {start}")


def _split_top_level_commas(inner: str) -> List[str]:
    """Split `[k:v, ...]` content by top-level commas outside quotes and brackets."""
    parts: List[str] = []
    buf: List[str] = []
    bracket_depth = 0
    brace_depth = 0
    in_quote = False
    escape = False

    for ch in inner:
        if escape:
            buf.append(ch)
            escape = False
            continue
        if ch == "\\":
            buf.append(ch)
            escape = True
            continue
        if in_quote:
            buf.append(ch)
            if ch == '"':
                in_quote = False
            continue
        if ch == '"':
            in_quote = True
            buf.append(ch)
        elif ch == "[":
            bracket_depth += 1
            buf.append(ch)
        elif ch == "]":
            bracket_depth -= 1
            buf.append(ch)
        elif ch == "{":
            brace_depth += 1
            buf.append(ch)
        elif ch == "}":
            brace_depth -= 1
            buf.append(ch)
        elif ch == "," and bracket_depth == 0 and brace_depth == 0:
            item = "".join(buf).strip()
            if not item:
                raise ValueError("Empty entry in payload block")
            parts.append(item)
            buf = []
        else:
            buf.append(ch)

    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_demotic_payload(block: str) -> Dict[str, Any]:
    """Parse `[k:v, ...]` back into a Python dict."""
    inner = block[1:-1].strip()
    if not inner:
        return {}
    out: Dict[str, Any] = {}
    for item in _split_top_level_commas(inner):
        if item.startswith('"'):
            decoder = json.JSONDecoder()
            key, end_idx = decoder.raw_decode(item)
            rest = item[end_idx:].lstrip()
            if not rest.startswith(":"):
                raise ValueError(f"Missing ':' after payload key in {item!r}")
            val_raw = rest[1:].strip()
        else:
            if ":" not in item:
                raise ValueError(f"Missing ':' in payload item {item!r}")
            key_raw, val_raw = item.split(":", 1)
            key = key_raw.strip()
            if not IDENT_KEY_PATTERN.fullmatch(key):
                raise ValueError(f"Invalid payload key: {key!r}")
            val_raw = val_raw.strip()
        out[key] = json.loads(val_raw)
    return out


def demotic_to_ast_json(
    wire: str,
    *,
    base_path: Optional[Union[str, Path]] = None,
    pack_path: Optional[Union[str, Path]] = None,
    allowed_symbols: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """
    Inverse bijection from a v6.0 Demotic Wire string back to an AST dict.
    """
    if not isinstance(wire, str) or not wire.strip():
        raise ValueError("Demotic wire string must be a non-empty string")

    m = _DEMOTIC_PACKET_RE.fullmatch(wire.strip())
    if not m:
        raise ValueError(f"Malformed Demotic wire header: {wire!r}")
    pack_id, body = m.group(1), m.group(2).strip()

    if allowed_symbols is not None:
        valid_set = frozenset(_validate_ascii_symbol(s) for s in allowed_symbols)
    else:
        valid_set = _resolve_allowed_for_pack_id(
            pack_id,
            base_path=base_path,
            pack_path=pack_path,
        )

    if not body.startswith(SIGIL):
        raise ValueError(f"Expected leading sigil for src_op in {body!r}")
    pos = len(SIGIL)
    sym_match = re.match(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*", body[pos:])
    if not sym_match:
        raise ValueError(f"Malformed src_op in {body!r}")
    src_op = sym_match.group(0)
    if src_op not in valid_set:
        raise ValueError(f"Unregistered src_op symbol: {src_op!r}")
    pos += len(src_op)

    while pos < len(body) and body[pos].isspace():
        pos += 1

    payload: Dict[str, Any] = {}
    if pos < len(body) and body[pos] == "[":
        block, pos = _scan_bracket_block(body, pos)
        payload = _parse_demotic_payload(block)
        while pos < len(body) and body[pos].isspace():
            pos += 1

    tail_re = re.compile(
        r"^-\[p:([0-9]+(?:\.[0-9]+)?)\]->\s*"
        + re.escape(SIGIL)
        + r"([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*)"
        + r"(?:\s*=>\s*"
        + re.escape(SIGIL)
        + r"([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*))?$"
    )
    tail_match = tail_re.fullmatch(body[pos:].strip())
    if not tail_match:
        raise ValueError(f"Malformed causal transition tail: {body[pos:]!r}")

    prob_val = float(tail_match.group(1))
    if not math.isfinite(prob_val) or prob_val < 0.0 or prob_val > 1.0:
        raise ValueError(f"confidence_p out of range [0.0, 1.0]: {prob_val!r}")

    dst_op = tail_match.group(2)
    if dst_op not in valid_set:
        raise ValueError(f"Unregistered dst_op symbol: {dst_op!r}")

    fallback_op = tail_match.group(3)
    if fallback_op is not None and fallback_op not in valid_set:
        raise ValueError(f"Unregistered fallback_op symbol: {fallback_op!r}")

    return {
        "pack_id": pack_id,
        "src_op": src_op,
        "payload": payload,
        "confidence_p": prob_val,
        "dst_op": dst_op,
        "fallback_op": fallback_op,
    }


def _build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compile Base-128 + Domain-128 pack into GBNF, Ollama Schema, or Demotic Wire."
    )
    parser.add_argument(
        "--base-128",
        default=None,
        help="Path to base_128.json (default: lexicon/base_128.json).",
    )
    parser.add_argument(
        "--pack",
        default=None,
        help="Path to compiled Domain-128 pack JSON.",
    )
    parser.add_argument(
        "--format",
        choices=("gbnf", "ollama-schema", "demotic"),
        default="gbnf",
        help="Output target format (default: gbnf).",
    )
    parser.add_argument(
        "--ast-json",
        default=None,
        help="Inline JSON string or path to AST JSON file (used with --format demotic).",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional output file path (writes to stdout if omitted).",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_cli_parser()
    args = parser.parse_args(argv)

    try:
        if args.format == "gbnf":
            if not args.pack:
                raise ValueError("--pack is required for --format gbnf")
            rendered = compile_gbnf(args.base_128, args.pack)
        elif args.format == "ollama-schema":
            if not args.pack:
                raise ValueError("--pack is required for --format ollama-schema")
            schema = compile_ollama_schema(args.base_128, args.pack)
            rendered = json.dumps(schema, indent=2, ensure_ascii=True) + "\n"
        else:
            if not args.ast_json:
                raise ValueError("--ast-json is required for --format demotic")
            ast_candidate = Path(args.ast_json)
            if ast_candidate.is_file():
                ast_obj = json.loads(ast_candidate.read_text(encoding="utf-8"))
            else:
                ast_obj = json.loads(args.ast_json)
            rendered = (
                ast_json_to_demotic(
                    ast_obj,
                    base_path=args.base_128,
                    pack_path=args.pack,
                )
                + "\n"
            )
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
