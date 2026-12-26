"""
TOAI-elegant-lang Anthropic / Linux Foundation Model Context Protocol (MCP) Server (v5.5)
=========================================================================================
Fully compliant with MCP JSON-RPC 2.0 specification (2025-11-25 / 2025-06-18 / 2024-11-05):
  - `initialize` lifecycle handshake & silent handling for `notifications/*`
  - `ping`
  - `tools/list` and `tools/call` returning canonical `CallToolResult`
    (`content` + `structuredContent` + `isError`)
  - `resources/list` and `resources/read` (`telepath://lexicon/core`, `macros`, `spec`)
  - `prompts/list` and `prompts/get` (`telepath_worker_system_prompt`, `telepath_jit_decoder_prompt`)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SRC_DIR = Path(__file__).parent.absolute()
REPO_ROOT = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from codec import ElegantCodec
from parser import validate_telepath_packet

SUPPORTED_PROTOCOL_VERSIONS = [
    "2026-07-28",
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
]
STATELESS_PROTOCOL_VERSIONS = [
    "2026-07-28",
    "2025-11-25",
]
LATEST_PROTOCOL_VERSION = "2026-07-28"
DEFAULT_CACHE_TTL_MS = 86400000
DEFAULT_CACHE_SCOPE = "global"
SERVER_INFO = {
    "name": "toai-elegant-lang",
    "version": "7.0.0",
}

codec = ElegantCodec()


def get_cacheable_system_header(
    max_symbols: int = 256,
    include_active_macros: bool = True,
    max_macros: int = 256,
) -> str:
    """
    Prompt Caching対応の超軽量コアヘッダー出力
    256語の基本語彙＋アクティブマクロ枠（上位最大256個、LRU淘汰済み）を凝縮出力。
    """
    codec.load_lexicon()
    fp = codec.get_lexicon_fingerprint()
    lines = [
        f"// TOAI-ELEGANT-LANG PRIMITIVE WIRE HEADER v5.5 (LEX:{fp}, PROMPT CACHABLE)",
        "// Protocol: Compact Wire ID -> Primitive Semantics",
    ]
    count = 0
    for sym, item in codec.definitions.items():
        cid = item.get("compact_id")
        if not cid:
            continue
        ja_short = item.get("japanese", "").split("。")[0][:25]
        en_short = item.get("definition", "").split(".")[0][:35]
        lines.append(f"{cid}:{sym}|{en_short}|{ja_short}")
        count += 1
        if count >= max_symbols:
            break

    if include_active_macros and codec.macros:
        lines.append("// ACTIVE COMPOUND MACROS (TOP 256 LRU SLOTS)")
        m_count = 0
        for mid, m_item in codec.macros.items():
            m_name = str(m_item.get("name", ""))[:28]
            m_exp = str(m_item.get("expansion", ""))[:48]
            lines.append(f"{mid}:{m_name}=>{m_exp}")
            m_count += 1
            if m_count >= max_macros:
                break
    return "\n".join(lines)


def handle_list_tools() -> Dict[str, Any]:
    return {
        "tools": [
            {
                "name": "get_cacheable_system_header",
                "description": "Returns a compressed, prompt-cachable wire header mapping Compact IDs to definitions for System Instructions.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "max_symbols": {"type": "integer", "description": "Max symbols to include (default 256)"},
                        "include_active_macros": {"type": "boolean", "description": "Include active LRU macros (default true)"},
                    },
                },
            },
            {
                "name": "get_jit_micro_header",
                "description": "Generate a 30-60 token Just-In-Time Micro-Glossary containing only the symbols referenced in a given statement.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "statement": {"type": "string", "description": "Demotic Wire or Sacred Verbose statement"},
                        "lang": {"type": "string", "enum": ["en", "ja"], "description": "Glossary language (default: en)"},
                    },
                    "required": ["statement"],
                },
            },
            {
                "name": "lookup_symbol",
                "description": "Look up an Elegant-Lang symbol's definition, Japanese meaning, category, and Compact Wire ID.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "symbol": {"type": "string", "description": "Verbose symbol (e.g. §SYS_RESOURCE_ARBITER) or Compact ID (e.g. §S01)"}
                    },
                    "required": ["symbol"],
                },
            },
            {
                "name": "lookup_symbols",
                "description": "Progressive Disclosure batch lookup: resolve a list of unknown Compact IDs or compound macro IDs at once.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "symbols": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of symbols or Compact IDs to resolve",
                        }
                    },
                    "required": ["symbols"],
                },
            },
            {
                "name": "encode_to_compact",
                "description": "Compress a verbose Elegant-Lang statement into minimal BPE Compact Wire IDs preserving lossless typed payloads.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "statement": {"type": "string", "description": "Verbose Elegant-Lang text"},
                        "on_oov": {"type": "string", "enum": ["error", "keep", "nearest"], "description": "OOV handling policy (default: nearest)"},
                    },
                    "required": ["statement"],
                },
            },
            {
                "name": "decode_from_compact",
                "description": "Decompress Compact Wire IDs back into human-readable Sacred Verbose symbols.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "compact_statement": {"type": "string", "description": "Compact wire statement"},
                        "expand_macros": {"type": "boolean", "description": "Expand §X.. macros into base primitives"},
                    },
                    "required": ["compact_statement"],
                },
            },
            {
                "name": "parse_telepath_ast",
                "description": "Validate and compile a Telepath statement into a deterministic LL(1) AST.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "statement": {"type": "string", "description": "Telepath statement"},
                        "strict_cost_mantissa": {"type": "boolean", "description": "Require 4-digit c:0.xxxx mantissa"},
                    },
                    "required": ["statement"],
                },
            },
            {
                "name": "benchmark_compression",
                "description": "Measure character and token reduction metrics for an Elegant-Lang statement and verify lossless payload retention.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "statement": {"type": "string", "description": "Verbose statement"}
                    },
                    "required": ["statement"],
                },
            },
            {
                "name": "rosetta_inspect",
                "description": "Tri-Script Rosetta Layer decoder returning Sacred Verbose, Demotic Wire, Expanded AST, and Human EN/JA glossary.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "statement": {"type": "string", "description": "Elegant-Lang statement (Verbose or Compact Wire)"}
                    },
                    "required": ["statement"],
                },
            },
            {
                "name": "adapt_for_receiver",
                "description": "Asymmetric Adaptive Bridge: render an incoming Demotic Wire packet optimally for fast workers, deliberative reasoning models (Sacred + JIT Micro-Glossary), or deterministic AST execution.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "wire_packet": {"type": "string", "description": "Incoming Demotic Wire packet"},
                        "model_name": {"type": "string", "description": "Target receiver model ID (e.g. claude-sonnet-5.5, gemini-3.5-flash-lite)"},
                        "receiver_profile": {
                            "type": "string",
                            "enum": ["auto", "fast_cached_worker", "deliberative_reasoner", "deterministic_ast"],
                            "description": "Explicit delivery profile (default: auto)",
                        },
                        "lang": {"type": "string", "enum": ["en", "ja"], "description": "JIT glossary language (default: en)"},
                    },
                    "required": ["wire_packet"],
                },
            },
            {
                "name": "compile_mcp_tools",
                "description": "Compile an arbitrary MCP tools/list, OpenAI functions, or OpenAPI 3.x JSON schema into a 256-slot 3-BPE-token RISC lexicon and measure Tool-Bloat token savings.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "schema_json": {
                            "type": "string",
                            "description": "JSON string of MCP tools/list, OpenAI functions, or OpenAPI 3.x (omit to run built-in 36-tool enterprise benchmark)",
                        },
                        "namespace": {"type": "string", "description": "Symbol namespace prefix (default: MCP)"},
                    },
                },
            },
        ],
        "ttlMs": DEFAULT_CACHE_TTL_MS,
        "cacheScope": DEFAULT_CACHE_SCOPE,
    }


def handle_call_tool(name: str, args: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Execute an MCP tool and return its raw structured dict result."""
    args = args or {}
    codec.load_lexicon()

    if name == "get_cacheable_system_header":
        max_sym = int(args.get("max_symbols", 256))
        inc_mac = bool(args.get("include_active_macros", True))
        header = get_cacheable_system_header(max_sym, include_active_macros=inc_mac, max_macros=256)
        return {
            "header": header,
            "lexicon_fingerprint": codec.get_lexicon_fingerprint(),
            "length_chars": len(header),
            "approx_tokens": codec.estimate_bpe_tokens(header),
        }

    elif name == "get_jit_micro_header":
        stmt = args.get("statement", "")
        lang = args.get("lang", "en")
        header = codec.build_jit_micro_header(stmt, lang=lang)
        return {
            "micro_header": header,
            "lexicon_fingerprint": codec.get_lexicon_fingerprint(),
            "approx_tokens": codec.estimate_bpe_tokens(header),
        }

    elif name == "lookup_symbol":
        sym = str(args.get("symbol", "")).strip()
        if sym in codec.definitions:
            item = codec.definitions[sym]
            return {"symbol": sym, "compact_id": item.get("compact_id"), "data": item}
        if sym in codec.compact_to_verbose:
            verbose_sym = codec.compact_to_verbose[sym]
            item = codec.definitions.get(verbose_sym, {})
            return {"symbol": verbose_sym, "compact_id": sym, "data": item}
        if sym in codec.macros:
            return {"symbol": sym, "type": "COMPOUND_MACRO", "data": codec.macros[sym]}
        if sym in codec.archived_macros:
            return {"symbol": sym, "type": "ARCHIVED_MACRO", "data": codec.archived_macros[sym]}
        return {"error": f"Symbol '{sym}' not found in lexicon or macros."}

    elif name == "lookup_symbols":
        sym_list = args.get("symbols", [])
        results = {}
        for s in sym_list:
            s_clean = str(s).strip()
            if s_clean in codec.definitions:
                results[s_clean] = codec.definitions[s_clean]
            elif s_clean in codec.compact_to_verbose:
                v = codec.compact_to_verbose[s_clean]
                results[s_clean] = {"verbose": v, "details": codec.definitions.get(v, {})}
            elif s_clean in codec.macros:
                results[s_clean] = {"type": "COMPOUND_MACRO", "details": codec.macros[s_clean]}
            elif s_clean in codec.archived_macros:
                results[s_clean] = {"type": "ARCHIVED_MACRO", "details": codec.archived_macros[s_clean]}
            else:
                results[s_clean] = {"error": "not_found"}
        return {"resolved": results}

    elif name == "encode_to_compact":
        stmt = str(args.get("statement", ""))
        on_oov = str(args.get("on_oov", "nearest"))
        encoded = codec.encode(stmt, on_oov=on_oov)
        return {
            "compact": str(encoded),
            "lexicon_fingerprint": codec.get_lexicon_fingerprint(),
            "substitutions": encoded.substitutions,
        }

    elif name == "decode_from_compact":
        c_stmt = str(args.get("compact_statement", ""))
        expand = bool(args.get("expand_macros", False))
        return {"verbose": codec.decode(c_stmt, expand_macros=expand)}

    elif name == "parse_telepath_ast":
        stmt = str(args.get("statement", ""))
        strict_c = bool(args.get("strict_cost_mantissa", False))
        ok, payload = validate_telepath_packet(stmt, strict_cost_mantissa=strict_c)
        if ok:
            return {"valid": True, "ast": payload}
        return {"valid": False, "error": payload.get("message", "Parse error"), "details": payload}

    elif name == "benchmark_compression":
        stmt = str(args.get("statement", ""))
        return codec.benchmark_compression(stmt)

    elif name == "rosetta_inspect":
        stmt = str(args.get("statement", ""))
        demotic_wire = codec.encode(stmt, on_oov="nearest")
        sacred_verbose = codec.decode(demotic_wire, expand_macros=False)
        expanded_ast = codec.decode(demotic_wire, expand_macros=True)
        inscriptions = {}
        for tok in re.findall(r"§[A-Za-z0-9_]+", str(demotic_wire)):
            if tok in codec.compact_to_verbose:
                v_sym = codec.compact_to_verbose[tok]
                item = codec.definitions.get(v_sym, {})
                inscriptions[tok] = {
                    "sacred_symbol": v_sym,
                    "japanese": item.get("japanese", ""),
                    "english": item.get("definition", ""),
                }
            elif tok in codec.all_macros:
                m_item = codec.all_macros[tok]
                inscriptions[tok] = {
                    "macro_name": m_item.get("name", ""),
                    "expansion": codec.resolve_macro(tok),
                    "description": m_item.get("description", ""),
                }
        return {
            "rosettaTablet": {
                "sacredVerbose": sacred_verbose,
                "demoticWire": str(demotic_wire),
                "expandedAst": expanded_ast,
                "humanInscriptions": inscriptions,
                "extractedPayloads": codec.extract_payloads(stmt),
                "lexiconFingerprint": codec.get_lexicon_fingerprint(),
            }
        }

    elif name == "adapt_for_receiver":
        from adaptive_bridge import AsymmetricAdaptiveBridge

        bridge = AsymmetricAdaptiveBridge(codec=codec)
        return bridge.adapt_inbound(
            wire_packet=str(args.get("wire_packet", "")),
            receiver_profile=str(args.get("receiver_profile", "auto")),
            model_name=str(args.get("model_name", "")),
            lang=str(args.get("lang", "en")),
        )

    elif name == "compile_mcp_tools":
        from schema_compiler import (
            TelepathSchemaCompiler,
            build_reference_enterprise_mcp_suite,
            run_enterprise_mcp_bloat_benchmark,
        )

        raw_str = str(args.get("schema_json", "")).strip()
        ns = str(args.get("namespace", "MCP") or "MCP")
        doc = json.loads(raw_str) if raw_str else build_reference_enterprise_mcp_suite()
        comp = TelepathSchemaCompiler.compile(doc, namespace=ns)
        bench = run_enterprise_mcp_bloat_benchmark(doc, namespace=ns)
        return {
            "benchmark": bench,
            "routing_index_header": comp.build_routing_index_header(),
            "lexicon_fingerprint": comp.fingerprint,
        }

    return {"error": f"Unknown tool: {name}"}


def format_call_tool_result(raw_result: Dict[str, Any]) -> Dict[str, Any]:
    """Wrap raw tool dictionary into canonical MCP CallToolResult."""
    is_error = bool("error" in raw_result and raw_result.get("valid") is not True)
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(raw_result, ensure_ascii=False, indent=2),
            }
        ],
        "structuredContent": raw_result,
        "isError": is_error,
    }


def handle_list_resources() -> Dict[str, Any]:
    return {
        "resources": [
            {
                "uri": "telepath://lexicon/core",
                "name": "TOAI Core RISC Lexicon (256 Primitives)",
                "description": "Bijective 256-primitive core symbol dictionary.",
                "mimeType": "application/json",
            },
            {
                "uri": "telepath://lexicon/macros",
                "name": "TOAI Active Composite Macros (<=256 LRU)",
                "description": "Active and archived compound macros (§X..).",
                "mimeType": "application/json",
            },
            {
                "uri": "telepath://spec/canonical",
                "name": "TOAI-elegant-lang v5.5 Canonical Specification",
                "description": "EBNF grammar, Adaptive Bridge, and Cryptographic Attestation spec.",
                "mimeType": "text/markdown",
            },
        ],
        "ttlMs": DEFAULT_CACHE_TTL_MS,
        "cacheScope": DEFAULT_CACHE_SCOPE,
    }


def handle_read_resource(uri: str) -> Dict[str, Any]:
    codec.load_lexicon()
    if uri == "telepath://lexicon/core":
        payload = {
            "version": "7.0.0",
            "fingerprint": codec.get_lexicon_fingerprint(),
            "count": len(codec.definitions),
            "lexicon": codec.definitions,
        }
        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payload, ensure_ascii=False, indent=2),
                }
            ]
        }
    if uri == "telepath://lexicon/macros":
        payload = {
            "version": "7.0.0",
            "active_count": len(codec.macros),
            "archived_count": len(codec.archived_macros),
            "macros": codec.macros,
        }
        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payload, ensure_ascii=False, indent=2),
                }
            ]
        }
    if uri == "telepath://spec/canonical":
        spec_path = REPO_ROOT / "spec" / "SPEC_v5.5_CANONICAL.md"
        if not spec_path.is_file():
            spec_path = REPO_ROOT / "spec" / "SPEC_v0.1_DRAFT.md"
        text = spec_path.read_text(encoding="utf-8") if spec_path.is_file() else "# Specification unavailable"
        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "text/markdown",
                    "text": text,
                }
            ]
        }
    raise KeyError(f"Unknown resource URI: {uri}")


def handle_list_prompts() -> Dict[str, Any]:
    return {
        "prompts": [
            {
                "name": "telepath_worker_system_prompt",
                "description": "Prompt-cachable system instruction enabling Compact Demotic Wire RPC for worker agents.",
                "arguments": [
                    {"name": "max_macros", "description": "Max active macros to embed (default 64)", "required": False}
                ],
            },
            {
                "name": "telepath_jit_decoder_prompt",
                "description": "Zero-overhead JIT Micro-Glossary prompt for decoding a specific Telepath message.",
                "arguments": [
                    {"name": "statement", "description": "Demotic Wire statement to decode", "required": True}
                ],
            },
        ],
        "ttlMs": DEFAULT_CACHE_TTL_MS,
        "cacheScope": DEFAULT_CACHE_SCOPE,
    }


def handle_get_prompt(name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    args = arguments or {}
    if name == "telepath_worker_system_prompt":
        max_m = int(args.get("max_macros", 64))
        hdr = get_cacheable_system_header(max_symbols=256, include_active_macros=True, max_macros=max_m)
        return {
            "description": "Prompt-cachable Telepath v5.5 worker system instruction.",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": (
                            "Communicate using TOAI-elegant-lang Demotic Wire (@CTX:DOMAIN :: §ID [k:v] -[p:..., c:...]-> §ID). "
                            "Do not invent unregistered § symbols.\n\n" + hdr
                        ),
                    },
                }
            ],
        }
    if name == "telepath_jit_decoder_prompt":
        stmt = str(args.get("statement", ""))
        jit = codec.build_jit_micro_header(stmt)
        sacred = codec.decode(stmt)
        return {
            "description": "JIT Micro-Glossary prompt for accurate interpretation without full codebook tax.",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": f"{jit}\n\nSacred Form: {sacred}\nWire Form: {stmt}",
                    },
                }
            ],
        }
    raise KeyError(f"Unknown prompt name: {name}")


def handle_server_discover() -> Dict[str, Any]:
    """Return MCP 2026-07-28 stateless server/discover metadata with global caching hints."""
    return {
        "resultType": "server/discover",
        "supportedProtocolVersions": list(STATELESS_PROTOCOL_VERSIONS),
        "serverInfo": SERVER_INFO,
        "capabilities": {
            "tools": {"listChanged": False},
            "resources": {"subscribe": False, "listChanged": False},
            "prompts": {"listChanged": False},
        },
        "stateless": True,
        "ttlMs": DEFAULT_CACHE_TTL_MS,
        "cacheScope": DEFAULT_CACHE_SCOPE,
    }


def validate_stateless_meta(
    headers: Optional[Dict[str, str]],
    params_meta: Optional[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """
    Validate MCP-Protocol-Version header and params._meta.protocolVersion.
    Returns a JSON-RPC error object (-32020 on mismatch, -32022 on unsupported), or None if valid.
    """
    norm_headers = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    header_ver = norm_headers.get("mcp-protocol-version", "").strip()
    meta_ver = ""
    if isinstance(params_meta, dict) and params_meta.get("protocolVersion") is not None:
        meta_ver = str(params_meta.get("protocolVersion", "")).strip()

    if header_ver and meta_ver and header_ver != meta_ver:
        return {
            "code": -32020,
            "message": f"MCP-Protocol-Version mismatch: header '{header_ver}' != params._meta.protocolVersion '{meta_ver}'",
        }
    if header_ver and header_ver not in SUPPORTED_PROTOCOL_VERSIONS:
        return {
            "code": -32022,
            "message": f"Unsupported MCP-Protocol-Version header: {header_ver}",
        }
    if meta_ver and meta_ver not in SUPPORTED_PROTOCOL_VERSIONS:
        return {
            "code": -32022,
            "message": f"Unsupported protocolVersion in params._meta: {meta_ver}",
        }
    return None


def handle_jsonrpc_request(
    req: Dict[str, Any],
    headers: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Process a single JSON-RPC 2.0 request or notification.
    Returns `None` for notifications (no response permitted by JSON-RPC 2.0 / MCP).
    """
    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or "method" not in req:
        return {
            "jsonrpc": "2.0",
            "id": req.get("id") if isinstance(req, dict) else None,
            "error": {"code": -32600, "message": "Invalid Request"},
        }

    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}
    is_notification = ("id" not in req) or (isinstance(method, str) and method.startswith("notifications/"))

    if is_notification:
        # Notifications must not receive a JSON-RPC response
        return None

    try:
        params_meta = params.get("_meta") if isinstance(params, dict) else None
        meta_err = validate_stateless_meta(headers, params_meta)
        if meta_err is not None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": meta_err,
            }

        if method == "initialize":
            client_ver = str(params.get("protocolVersion", "")).strip()
            negotiated = client_ver if client_ver in SUPPORTED_PROTOCOL_VERSIONS else LATEST_PROTOCOL_VERSION
            result = {
                "protocolVersion": negotiated,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "prompts": {"listChanged": False},
                },
                "serverInfo": SERVER_INFO,
            }
        elif method == "server/discover":
            result = handle_server_discover()
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = handle_list_tools()
        elif method == "tools/call":
            t_name = params.get("name")
            if not t_name:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Missing tool 'name' in params"},
                }
            raw_res = handle_call_tool(t_name, params.get("arguments", {}))
            result = format_call_tool_result(raw_res)
        elif method == "resources/list":
            result = handle_list_resources()
        elif method == "resources/read":
            uri = params.get("uri", "")
            if not uri:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Missing 'uri' in resources/read"},
                }
            try:
                result = handle_read_resource(uri)
            except KeyError as ke:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32002, "message": str(ke)},
                }
        elif method == "prompts/list":
            result = handle_list_prompts()
        elif method == "prompts/get":
            p_name = params.get("name", "")
            if not p_name:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Missing 'name' in prompts/get"},
                }
            try:
                result = handle_get_prompt(p_name, params.get("arguments"))
            except KeyError as ke:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": str(ke)},
                }
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }

        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    except Exception as e:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32603, "message": f"Internal error: {e}"},
        }


def run_stdio_server() -> None:
    """Standard I/O JSON-RPC 2.0 MCP server."""
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as je:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {je}"},
            }
            sys.stdout.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_jsonrpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


def create_streamable_http_server(host: str = "127.0.0.1", port: int = 8765):
    """
    Create a zero-dependency ThreadingHTTPServer implementing:
      1. MCP Streamable HTTP Transport (`POST /mcp`, `DELETE /mcp`) per MCP 2025-03-26 / 2025-11-25:
         - Returns `202 Accepted` with empty body for JSON-RPC notifications.
         - Supports both `application/json` and `text/event-stream` (SSE) responses, plus `Mcp-Session-Id`.
      2. Linux Foundation A2A v1.0 Discovery & Messaging:
         - `GET /.well-known/agent-card.json` (and `/.well-known/agent.json`)
         - `POST /a2a` (`SendMessage` / `message/send` JSON-RPC 2.0)
      3. `GET /health` telemetry endpoint.
    """
    import uuid
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from a2a_adapter import A2ATransportAdapter
    from adaptive_bridge import AsymmetricAdaptiveBridge

    base_url = f"http://{host}:{port}/a2a"
    a2a = A2ATransportAdapter(agent_id="toai-telepath-http-node", base_url=base_url)
    bridge = AsymmetricAdaptiveBridge(codec=codec)

    class TelepathProtocolHTTPHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            # Keep test/daemon output quiet unless stderr debug is desired
            return

        def _send_cors_headers(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            self.send_header(
                "Access-Control-Allow-Headers",
                "Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version, A2A-Extensions",
            )
            self.send_header("Access-Control-Expose-Headers", "Mcp-Session-Id")

        def _send_json(self, status: int, payload: Any, extra_headers: Optional[Dict[str, str]] = None) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            if extra_headers:
                for hk, hv in extra_headers.items():
                    self.send_header(hk, hv)
            self.end_headers()
            self.wfile.write(body)

        def _send_sse(self, events: List[Dict[str, Any]], session_id: str) -> None:
            chunks = []
            for ev in events:
                chunks.append(f"event: message\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n")
            body = "".join(chunks).encode("utf-8")
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Mcp-Session-Id", session_id)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._send_cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_DELETE(self) -> None:
            if self.path.split("?", 1)[0] == "/mcp":
                self.send_response(200)
                self._send_cors_headers()
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                self._send_json(404, {"error": "Not found"})

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/.well-known/agent-card.json", "/.well-known/agent.json"):
                self._send_json(200, a2a.build_agent_card())
                return
            if path == "/health":
                codec.load_lexicon()
                self._send_json(
                    200,
                    {
                        "status": "ok",
                        "version": SERVER_INFO["version"],
                        "mcpProtocolVersion": LATEST_PROTOCOL_VERSION,
                        "a2aProtocolVersion": "1.0.0",
                        "lexiconFingerprint": codec.get_lexicon_fingerprint(),
                        "corePrimitives": len(codec.definitions),
                        "activeMacros": len(codec.macros),
                    },
                )
                return
            if path == "/mcp":
                # Streamable HTTP allows GET /mcp for server-initiated SSE stream or 405 if stateless
                session_id = self.headers.get("Mcp-Session-Id") or uuid.uuid4().hex
                body = b": telepath-mcp-stream-ready\n\n"
                self.send_response(200)
                self._send_cors_headers()
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Mcp-Session-Id", session_id)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self._send_json(404, {"error": f"Unknown path: {path}"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw_bytes = self.rfile.read(length) if length > 0 else b""

            try:
                payload = json.loads(raw_bytes.decode("utf-8"))
            except Exception as je:
                self._send_json(
                    400,
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {je}"}},
                )
                return

            if path == "/mcp":
                session_id = self.headers.get("Mcp-Session-Id") or uuid.uuid4().hex
                req_headers = {k: v for k, v in self.headers.items()}
                accept = (self.headers.get("Accept") or "").lower()
                wants_sse = "text/event-stream" in accept and "application/json" not in accept

                if isinstance(payload, list):
                    responses = []
                    for item in payload:
                        r = handle_jsonrpc_request(item, headers=req_headers)
                        if r is not None:
                            responses.append(r)
                    if not responses:
                        self.send_response(202)
                        self._send_cors_headers()
                        self.send_header("Mcp-Session-Id", session_id)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    if wants_sse:
                        self._send_sse(responses, session_id)
                    else:
                        self._send_json(200, responses, {"Mcp-Session-Id": session_id})
                    return

                resp = handle_jsonrpc_request(payload, headers=req_headers)
                if resp is None:
                    # MCP Streamable HTTP: notifications receive 202 Accepted with empty body
                    self.send_response(202)
                    self._send_cors_headers()
                    self.send_header("Mcp-Session-Id", session_id)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return

                if wants_sse:
                    self._send_sse([resp], session_id)
                else:
                    self._send_json(200, resp, {"Mcp-Session-Id": session_id})
                return

            if path == "/a2a":
                req_id = payload.get("id") if isinstance(payload, dict) else None
                method = payload.get("method") if isinstance(payload, dict) else ""
                if method in ("SendMessage", "message/send"):
                    parsed = a2a.from_a2a_jsonrpc_message(payload)
                    target_model = str(parsed.get("metadata", {}).get("receiverModel", ""))
                    adapted = bridge.adapt_inbound(parsed["wire"], model_name=target_model)
                    task_result = {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "id": f"task-{uuid.uuid4().hex[:8]}",
                            "status": {"state": "completed"},
                            "artifacts": [
                                {
                                    "artifactId": f"art-{uuid.uuid4().hex[:8]}",
                                    "parts": [
                                        {"kind": "text", "text": adapted["rendered_prompt"]},
                                        {
                                            "kind": "data",
                                            "data": {
                                                "profile": adapted["profile"],
                                                "sacred": adapted["sacred"],
                                                "parameters": adapted["parameters"],
                                                "lexiconSync": adapted["lexicon_sync"],
                                            },
                                        },
                                    ],
                                }
                            ],
                        },
                    }
                    self._send_json(200, task_result)
                    return
                self._send_json(
                    200,
                    {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unsupported A2A method: {method}"}},
                )
                return

            self._send_json(404, {"error": f"Unknown endpoint: {path}"})

    return ThreadingHTTPServer((host, port), TelepathProtocolHTTPHandler)


def run_http_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Run the combined MCP Streamable HTTP + LF A2A v1.0 server."""
    srv = create_streamable_http_server(host=host, port=port)
    actual_host, actual_port = srv.server_address[:2]
    print(f"TOAI-elegant-lang v5.5 Protocol Server listening on http://{actual_host}:{actual_port}")
    print(f"  - MCP Streamable HTTP : http://{actual_host}:{actual_port}/mcp")
    print(f"  - A2A AgentCard       : http://{actual_host}:{actual_port}/.well-known/agent-card.json")
    print(f"  - A2A JSON-RPC        : http://{actual_host}:{actual_port}/a2a")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    if "--test" in sys.argv:
        print("MCP initialize:")
        print(json.dumps(handle_jsonrpc_request({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "test", "version": "1.0"}},
        }), indent=2))
        print("\nMCP tools/call CallToolResult:")
        print(json.dumps(handle_jsonrpc_request({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "lookup_symbols", "arguments": {"symbols": ["§S01", "§L01"]}},
        }), indent=2, ensure_ascii=False))
    elif "--http" in sys.argv:
        import argparse as _ap

        p = _ap.ArgumentParser()
        p.add_argument("--http", action="store_true")
        p.add_argument("--host", default="127.0.0.1")
        p.add_argument("--port", type=int, default=8765)
        ns = p.parse_args()
        run_http_server(host=ns.host, port=ns.port)
    else:
        run_stdio_server()
