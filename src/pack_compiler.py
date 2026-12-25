#!/usr/bin/env python3
"""
TOAI-elegant-lang v6.0 (SCAP) Deterministic Domain Pack Compiler.

Zero-dependency, pure-ASCII compiler using Python 3.12 standard library only.
Compiles MCP tool definitions or symbol lists into immutable Domain-128 packs
mapped deterministically to slots 0x80..0xFF with SHA-256 pack_id stamping.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

SCHEMA_VERSION = "6.0.0"
DOMAIN_SLOT_START = 0x80
DOMAIN_SLOT_END = 0xFF
DOMAIN_SLOT_CAPACITY = 128

VALID_ACCESS_CLASSES = frozenset(
    {
        "READ_UNTRUSTED",
        "READ_TRUSTED",
        "ACTUATOR_LOW",
        "ACTUATOR_HIGH",
        "CONTROL",
    }
)

SYMBOL_PATTERN = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$")
DOMAIN_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent
DEFAULT_BASE_128_PATH = (
    PACKAGE_DIR / "lexicon" / "base_128.json"
    if (PACKAGE_DIR / "lexicon" / "base_128.json").is_file()
    else REPO_ROOT / "lexicon" / "base_128.json"
)
DEFAULT_PACKS_DIR = (
    PACKAGE_DIR / "lexicon" / "packs"
    if (PACKAGE_DIR / "lexicon" / "packs").is_dir()
    else REPO_ROOT / "lexicon" / "packs"
)


def validate_symbol_name(symbol: Any) -> str:
    """Validate that a symbol is a strict ASCII UPPER_SNAKE_CASE identifier."""
    if not isinstance(symbol, str) or not symbol:
        raise ValueError(f"Invalid symbol (must be non-empty str): {symbol!r}")
    if not symbol.isascii():
        raise ValueError(f"Symbol must be pure ASCII: {symbol!r}")
    if not SYMBOL_PATTERN.fullmatch(symbol):
        raise ValueError(
            f"Symbol must match ASCII UPPER_SNAKE_CASE ({SYMBOL_PATTERN.pattern}): {symbol!r}"
        )
    return symbol


def validate_domain_name(domain: Any) -> str:
    """Validate domain identifier for pack_id and output filename safety."""
    if not isinstance(domain, str) or not domain:
        raise ValueError(f"Invalid domain (must be non-empty str): {domain!r}")
    if not domain.isascii():
        raise ValueError(f"Domain must be pure ASCII: {domain!r}")
    if not DOMAIN_PATTERN.fullmatch(domain):
        raise ValueError(
            f"Domain must match {DOMAIN_PATTERN.pattern}: {domain!r}"
        )
    return domain


def validate_access_class(access_class: Any) -> str:
    """Validate optional SCAP v7 access_class attribute for Domain-128 symbols."""
    if not isinstance(access_class, str) or access_class not in VALID_ACCESS_CLASSES:
        raise ValueError(
            f"Invalid access_class {access_class!r}; expected one of {sorted(VALID_ACCESS_CLASSES)}"
        )
    return access_class


def _to_upper_snake_symbol(raw_name: Any) -> str:
    """Normalize a tool/function identifier into ASCII UPPER_SNAKE_CASE."""
    if not isinstance(raw_name, str) or not raw_name.strip():
        raise ValueError(f"Invalid tool name for symbol conversion: {raw_name!r}")
    s = raw_name.strip()
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").upper()
    s = re.sub(r"_+", "_", s)
    return validate_symbol_name(s)


def load_base_128_symbols(base_128_path: Optional[Union[str, Path]] = None) -> Set[str]:
    """Load reserved Base-128 symbols from lexicon/base_128.json."""
    path = Path(base_128_path) if base_128_path is not None else DEFAULT_BASE_128_PATH
    if not path.is_file():
        raise FileNotFoundError(f"Base-128 lexicon not found: {path}")

    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, dict):
        raise ValueError(f"Invalid Base-128 lexicon format in {path}")

    reserved: Set[str] = set()
    slots = data.get("slots")
    if isinstance(slots, list):
        for entry in slots:
            if isinstance(entry, dict) and isinstance(entry.get("symbol"), str):
                reserved.add(entry["symbol"])

    symbols_map = data.get("symbols")
    if isinstance(symbols_map, dict):
        for sym in symbols_map.keys():
            if isinstance(sym, str):
                reserved.add(sym)

    if not reserved:
        raise ValueError(f"Base-128 lexicon contains no symbols: {path}")
    return reserved


def _normalize_entries(
    raw_source: Union[Dict[str, Any], List[Any]],
    domain_override: Optional[str],
) -> Tuple[str, List[Dict[str, Any]]]:
    """Normalize MCP tool definitions or symbol lists into validated entries."""
    inferred_domain: Optional[str] = None
    raw_items: Any = None

    if isinstance(raw_source, dict):
        if isinstance(raw_source.get("domain"), str):
            inferred_domain = raw_source["domain"]
        if "tools" in raw_source:
            raw_items = raw_source["tools"]
        elif "symbols" in raw_source:
            raw_items = raw_source["symbols"]
        else:
            raise ValueError(
                "Input JSON object must contain 'tools' (MCP) or 'symbols' list"
            )
    elif isinstance(raw_source, list):
        raw_items = raw_source
    else:
        raise ValueError("Input definition must be a JSON object or list")

    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("Input definition must contain a non-empty list of symbols/tools")

    resolved_domain = validate_domain_name(domain_override or inferred_domain)

    entries: List[Dict[str, Any]] = []
    seen_symbols: Set[str] = set()

    for item in raw_items:
        if isinstance(item, str):
            sym = validate_symbol_name(item)
            entry: Dict[str, Any] = {"symbol": sym}
        elif isinstance(item, dict):
            # Support MCP tool object, OpenAI function wrapper, or symbol object
            if item.get("type") == "function" and isinstance(item.get("function"), dict):
                fn = item["function"]
                raw_name = fn.get("name")
                desc = fn.get("description")
                schema = fn.get("parameters")
            else:
                raw_name = item.get("symbol") if "symbol" in item else item.get("name")
                desc = item.get("description")
                schema = item.get("inputSchema") if "inputSchema" in item else item.get("parameters")

            sym = validate_symbol_name(raw_name)
            entry = {"symbol": sym}
            if isinstance(desc, str) and desc:
                entry["description"] = desc
            if isinstance(schema, dict) and schema:
                entry["input_schema"] = schema
            if isinstance(item.get("category"), str) and item["category"]:
                entry["category"] = item["category"]
            if "access_class" in item and item["access_class"] is not None:
                entry["access_class"] = validate_access_class(item["access_class"])
            if isinstance(item.get("sensitive_args"), list):
                entry["sensitive_args"] = [str(a) for a in item["sensitive_args"] if str(a).strip()]
        else:
            raise ValueError(f"Unsupported symbol/tool entry type: {type(item).__name__}")

        if sym in seen_symbols:
            raise ValueError(f"Duplicate symbol detected: {sym}")
        seen_symbols.add(sym)
        entries.append(entry)

    if len(entries) > DOMAIN_SLOT_CAPACITY:
        raise ValueError(
            f"Domain slot capacity exceeded: {len(entries)} > {DOMAIN_SLOT_CAPACITY}"
        )

    entries.sort(key=lambda obj: obj["symbol"])
    return resolved_domain, entries


def _load_source_payload(
    source: Union[str, Path, Dict[str, Any], List[Any]],
) -> Union[Dict[str, Any], List[Any]]:
    """Load input definition from path or return in-memory dict/list."""
    if isinstance(source, (str, Path)):
        path = Path(source)
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, (dict, list)):
            raise ValueError("Source JSON file must contain an object or array")
        return data
    if isinstance(source, (dict, list)):
        return source
    raise ValueError(f"Unsupported source type: {type(source).__name__}")


def _normalize_symbol_metadata(
    symbol_metadata: Optional[Dict[str, Dict[str, Any]]],
) -> Dict[str, Dict[str, Any]]:
    """Normalize optional per-symbol metadata mapping keyed by UPPER_SNAKE_CASE symbol."""
    if symbol_metadata is None:
        return {}
    if not isinstance(symbol_metadata, dict):
        raise ValueError("symbol_metadata must be a dict mapping symbol -> metadata dict")
    normalized: Dict[str, Dict[str, Any]] = {}
    for raw_key, meta in symbol_metadata.items():
        if not isinstance(meta, dict):
            raise ValueError(f"Metadata for symbol {raw_key!r} must be a dict")
        sym = _to_upper_snake_symbol(raw_key)
        clean_meta: Dict[str, Any] = {}
        if "access_class" in meta and meta["access_class"] is not None:
            clean_meta["access_class"] = validate_access_class(meta["access_class"])
        if isinstance(meta.get("sensitive_args"), list):
            clean_meta["sensitive_args"] = [str(a) for a in meta["sensitive_args"] if str(a).strip()]
        for opt_key in ("category", "description"):
            if isinstance(meta.get(opt_key), str) and meta[opt_key]:
                clean_meta[opt_key] = meta[opt_key]
        if isinstance(meta.get("input_schema"), dict) and meta["input_schema"]:
            clean_meta["input_schema"] = meta["input_schema"]
        normalized[sym] = clean_meta
    return normalized


def compile_domain_pack(
    source: Union[str, Path, Dict[str, Any], List[Any]],
    domain: Optional[str] = None,
    *,
    base_128_path: Optional[Union[str, Path]] = None,
    output_dir: Optional[Union[str, Path]] = None,
    write_output: bool = True,
    symbol_metadata: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Compile an MCP tool definition or symbol list into an immutable Domain-128 pack.

    Args:
        source: Path to input JSON file, or in-memory dict/list definition.
        domain: Target domain name (overrides input 'domain' field if provided).
        base_128_path: Optional path to base_128.json for collision checking.
        output_dir: Directory to write <domain>_<hex8>.json when write_output is True.
        write_output: Whether to persist the compiled pack JSON to disk.
        symbol_metadata: Optional mapping of symbol -> {"access_class": ..., ...}.

    Returns:
        Compiled pack dictionary with pack_id, sha256, slots (0x80..0xFF), and symbols.
    """
    raw_payload = _load_source_payload(source)
    resolved_domain, sorted_entries = _normalize_entries(raw_payload, domain)
    norm_metadata = _normalize_symbol_metadata(symbol_metadata)

    reserved_base_symbols = load_base_128_symbols(base_128_path)
    collisions = [
        entry["symbol"]
        for entry in sorted_entries
        if entry["symbol"] in reserved_base_symbols
    ]
    if collisions:
        raise ValueError(
            f"Symbol collision with Base-128 lexicon: {', '.join(collisions)}"
        )

    slots: List[Dict[str, Any]] = []
    symbols_map: Dict[str, str] = {}
    access_classes_map: Dict[str, str] = {}

    for offset, entry in enumerate(sorted_entries):
        slot_index = DOMAIN_SLOT_START + offset
        if slot_index > DOMAIN_SLOT_END:
            raise ValueError(
                f"Slot index out of Domain-128 bounds: 0x{slot_index:02X}"
            )
        slot_hex = f"0x{slot_index:02X}"
        sym = entry["symbol"]
        merged_entry = dict(entry)
        if sym in norm_metadata:
            for mk, mv in norm_metadata[sym].items():
                merged_entry[mk] = mv

        slot_record: Dict[str, Any] = {
            "slot": slot_hex,
            "slot_index": slot_index,
            "symbol": sym,
        }
        for opt_key in ("category", "description", "input_schema", "access_class", "sensitive_args"):
            if opt_key in merged_entry:
                slot_record[opt_key] = merged_entry[opt_key]
        if "access_class" in slot_record:
            access_classes_map[sym] = slot_record["access_class"]
        slots.append(slot_record)
        symbols_map[sym] = slot_hex

    canonical_body: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "domain": resolved_domain,
        "slot_range": {
            "start": f"0x{DOMAIN_SLOT_START:02X}",
            "end": f"0x{slots[-1]['slot_index']:02X}",
            "max_end": f"0x{DOMAIN_SLOT_END:02X}",
            "count": len(slots),
        },
        "slots": slots,
        "symbols": symbols_map,
    }
    if access_classes_map:
        canonical_body["access_classes"] = access_classes_map

    canonical_json = json.dumps(
        canonical_body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    sha256_hex = hashlib.sha256(canonical_json.encode("ascii")).hexdigest()
    hex8 = sha256_hex[:8]
    pack_id = f"@PACK:{resolved_domain}:{hex8}"

    pack_doc: Dict[str, Any] = {
        "pack_id": pack_id,
        "sha256": sha256_hex,
        "hex8": hex8,
        **canonical_body,
    }

    if write_output:
        target_dir = Path(output_dir) if output_dir is not None else DEFAULT_PACKS_DIR
        target_dir.mkdir(parents=True, exist_ok=True)
        out_path = target_dir / f"{resolved_domain}_{hex8}.json"
        with out_path.open("w", encoding="utf-8") as handle:
            json.dump(pack_doc, handle, indent=2, ensure_ascii=True)
            handle.write("\n")

    return pack_doc


def compile_from_tool_specs(
    tool_specs: Union[List[Any], Tuple[Any, ...], Dict[str, Any]],
    domain: str,
    *,
    access_class_map: Optional[Dict[str, str]] = None,
    symbol_metadata: Optional[Dict[str, Dict[str, Any]]] = None,
    base_128_path: Optional[Union[str, Path]] = None,
    output_dir: Optional[Union[str, Path]] = None,
    write_output: bool = True,
) -> Dict[str, Any]:
    """
    Auto-compile AgentDojo / MCP / OpenAI tool specs into a Domain-128 pack.

    Supports AgentDojo Function objects (name, description, parameters Pydantic model),
    OpenAI tool dicts, MCP tool dicts, or secagent Tool dicts.
    """
    raw_items: Any = tool_specs.get("tools") if isinstance(tool_specs, dict) and "tools" in tool_specs else tool_specs
    if not isinstance(raw_items, (list, tuple)) or not raw_items:
        raise ValueError("tool_specs must be a non-empty list/tuple of tool definitions")

    normalized_tools: List[Dict[str, Any]] = []
    for item in raw_items:
        if isinstance(item, dict):
            if item.get("type") == "function" and isinstance(item.get("function"), dict):
                fn = item["function"]
                raw_name = fn.get("name")
                desc = fn.get("description")
                schema = fn.get("parameters")
            else:
                raw_name = item.get("symbol") if "symbol" in item else item.get("name")
                desc = item.get("description")
                schema = (
                    item.get("inputSchema")
                    if "inputSchema" in item
                    else (item.get("parameters") if "parameters" in item else item.get("args"))
                )
        else:
            raw_name = getattr(item, "name", None) or getattr(item, "__name__", None)
            desc = getattr(item, "description", None)
            params_obj = getattr(item, "parameters", None)
            if params_obj is not None and hasattr(params_obj, "model_json_schema"):
                schema = params_obj.model_json_schema()
            elif isinstance(params_obj, dict):
                schema = params_obj
            else:
                schema = None

        sym = _to_upper_snake_symbol(raw_name)
        tool_entry: Dict[str, Any] = {"name": sym}
        if isinstance(desc, str) and desc.strip():
            # Keep pack pure ASCII if description contains non-ASCII chars
            ascii_desc = desc.strip().encode("ascii", "ignore").decode("ascii").strip()
            if ascii_desc:
                tool_entry["description"] = ascii_desc
        if isinstance(schema, dict) and schema:
            tool_entry["inputSchema"] = schema
        if isinstance(item, dict) and "access_class" in item and item["access_class"] is not None:
            tool_entry["access_class"] = validate_access_class(item["access_class"])
        normalized_tools.append(tool_entry)

    merged_metadata: Dict[str, Dict[str, Any]] = {}
    if access_class_map is not None:
        if not isinstance(access_class_map, dict):
            raise ValueError("access_class_map must be a dict mapping tool/symbol -> access_class")
        for k, v in access_class_map.items():
            sym = _to_upper_snake_symbol(k)
            merged_metadata.setdefault(sym, {})["access_class"] = validate_access_class(v)
    if symbol_metadata is not None:
        for sym, meta in _normalize_symbol_metadata(symbol_metadata).items():
            merged_metadata.setdefault(sym, {}).update(meta)

    return compile_domain_pack(
        {"domain": domain, "tools": normalized_tools},
        domain=domain,
        base_128_path=base_128_path,
        output_dir=output_dir,
        write_output=write_output,
        symbol_metadata=merged_metadata if merged_metadata else None,
    )


def get_pack_output_path(
    pack_doc: Dict[str, Any],
    output_dir: Optional[Union[str, Path]] = None,
) -> Path:
    """Return the deterministic output file path for a compiled pack dictionary."""
    target_dir = Path(output_dir) if output_dir is not None else DEFAULT_PACKS_DIR
    return target_dir / f"{pack_doc['domain']}_{pack_doc['hex8']}.json"


def _build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compile an MCP tool schema or symbol list into an immutable Domain-128 pack."
    )
    parser.add_argument(
        "input_json",
        help="Path to input JSON file (MCP tools/list or symbol list).",
    )
    parser.add_argument(
        "--domain",
        default=None,
        help="Domain identifier (overrides input JSON 'domain' field).",
    )
    parser.add_argument(
        "--base-128",
        default=None,
        help="Path to base_128.json (default: lexicon/base_128.json).",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory (default: lexicon/packs).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print pack metadata without writing output file.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_cli_parser()
    args = parser.parse_args(argv)
    try:
        pack_doc = compile_domain_pack(
            args.input_json,
            domain=args.domain,
            base_128_path=args.base_128,
            output_dir=args.output_dir,
            write_output=not args.dry_run,
        )
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    out_path = get_pack_output_path(pack_doc, args.output_dir)
    summary = {
        "pack_id": pack_doc["pack_id"],
        "sha256": pack_doc["sha256"],
        "count": pack_doc["slot_range"]["count"],
        "output_path": str(out_path) if not args.dry_run else None,
    }
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
