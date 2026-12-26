#!/usr/bin/env python3
"""
TOAI-elegant-lang (Project Telepath v5.5) Unified CLI & Schema Diet Compiler
Provides:
  1. `inspect` / `--inspect`: One-line decoder for Hinotori Rosetta inscriptions found on Qiita, Zenn, Dev.to, etc.
  2. `encode` / `decode`: Command-line compression & lossless decompression with benchmark stats.
  3. `export-prompt`: Outputs prompt-cachable system header (<1000 tokens) for ChatGPT, Claude, Gemini.
  4. `export-ollama`: Generates an Ollama `Modelfile` pre-configured with the TOAI-elegant-lang Rosetta system prompt.
  5. `jit-header` / `parse` / `adapt` / `serve`: v5.5 JIT glossary, LL(1) AST compiler, adaptive bridge & MCP/A2A HTTP server.
  6. `compile-mcp`: Compiles arbitrary MCP `tools/list`, OpenAI tools, or OpenAPI 3.x schemas into 256-slot RISC lexicons.
"""

import argparse
import json
import re
import sys
from pathlib import Path

SRC_DIR = Path(__file__).parent.resolve()
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from codec import ElegantCodec
from mcp_server import get_cacheable_system_header

try:
    from . import __version__ as _PKG_VERSION
except ImportError:
    from __init__ import __version__ as _PKG_VERSION


def inspect_inscription(statement: str, lang: str = "ja") -> str:
    """任意の碑文（Demotic Wire または Sacred Verbose）を三書体ロゼッタ対訳＋ペイロードへ解読して整形出力する"""
    codec = ElegantCodec()
    clean_stmt = statement.strip()

    # コードブロックや先頭絵文字装飾が含まれている場合も柔軟に抽出
    lines = [l.strip() for l in clean_stmt.splitlines() if l.strip() and not l.strip().startswith("```")]
    target_line = clean_stmt
    for l in lines:
        if "§" in l or "@CTX:" in l:
            target_line = re.sub(r'^[⚡🏛️🪨\s]+', '', l).strip()
            break

    demotic_wire = codec.encode(target_line, strict_risc=True)
    sacred_verbose = codec.decode(demotic_wire, expand_macros=False)
    expanded_ast = codec.decode(demotic_wire, expand_macros=True)
    payloads = codec.extract_payloads(target_line)
    bench = codec.benchmark_compression(expanded_ast)

    tokens_found = re.findall(r'§[A-Za-z0-9_]+', demotic_wire)
    glossary_lines = []
    seen = set()
    for tok in tokens_found:
        if tok in seen:
            continue
        seen.add(tok)
        if tok in codec.compact_to_verbose:
            v_sym = codec.compact_to_verbose[tok]
            item = codec.definitions.get(v_sym, {})
            if lang == "en":
                desc = item.get("definition", "")
                glossary_lines.append(f"  • {tok} ({v_sym}): {desc}")
            else:
                desc = item.get("japanese", "")
                glossary_lines.append(f"  • {tok} ({v_sym}): {desc}")
        elif tok in codec.all_macros:
            m_item = codec.all_macros[tok]
            m_name = m_item.get("name", "")
            m_exp = codec.resolve_macro(tok)
            raw_desc = m_item.get("description", "")
            if " / " in raw_desc:
                en_part, ja_part = raw_desc.split(" / ", 1)
                desc = en_part if lang == "en" else ja_part
            else:
                desc = raw_desc
            label = "Higher-Order Macro" if lang == "en" else "高次複合マクロ"
            glossary_lines.append(f"  • {tok} [{label}: {m_name}]\n    ├─ Expansion: {m_exp}\n    └─ Meaning  : {desc}")

    if lang == "en":
        out = [
            "========================================================================",
            "🪨 TOAI ROSETTA STONE DECODER // Project Telepath v5.5",
            "========================================================================",
            f"⚡ Demotic Wire (Compact) : {demotic_wire}",
            f"🏛️ Sacred Script (Verbose): {sacred_verbose}",
        ]
        if expanded_ast != sacred_verbose:
            out.append(f"🧬 Macro AST Expansion    : {expanded_ast}")
        out.append("------------------------------------------------------------------------")
        out.append("📖 Rosetta Symbol Glossary (English):")
        out.extend(glossary_lines if glossary_lines else ["  (No symbols detected)"])
        if payloads:
            out.append("------------------------------------------------------------------------")
            out.append(f"📦 Lossless Structured Payloads: {json.dumps(payloads, ensure_ascii=False)}")
        out.append("------------------------------------------------------------------------")
        out.append(
            f"📊 Compression Telemetry: Wire -{bench['token_saving_percent']}% tok | "
            f"vs Natural A2A E2E -{bench['e2e_token_saving_percent']}% ({bench['e2e_compression_factor']}x) | OOV: 0.0%"
        )
        out.append("========================================================================")
    else:
        out = [
            "========================================================================",
            "🪨 TOAI ロゼッタ碑文デコーダ // Project Telepath v5.5",
            "========================================================================",
            f"⚡ Demotic Wire (圧縮書体) : {demotic_wire}",
            f"🏛️ Sacred Script (神聖書体): {sacred_verbose}",
        ]
        if expanded_ast != sacred_verbose:
            out.append(f"🧬 高次マクロ完全展開式    : {expanded_ast}")
        out.append("------------------------------------------------------------------------")
        out.append("📖 ロゼッタ対訳辞書 (日本語解説):")
        out.extend(glossary_lines if glossary_lines else ["  (記号が検出されませんでした)"])
        if payloads:
            out.append("------------------------------------------------------------------------")
            out.append(f"📦 抽出された構造化実務引数: {json.dumps(payloads, ensure_ascii=False)}")
        out.append("------------------------------------------------------------------------")
        out.append(
            f"📊 圧縮テレメトリ: Wire単体 -{bench['token_saving_percent']}% tok | "
            f"対自然言語E2E -{bench['e2e_token_saving_percent']}% ({bench['e2e_compression_factor']}x) | OOV: 0.0%"
        )
        out.append("========================================================================")
    return "\n".join(out)


def generate_ollama_modelfile(base_model: str = "gemma4:latest", max_symbols: int = 256, max_macros: int = 64) -> str:
    """オープンウェイトLLM (Ollama) 用の Modelfile を生成する"""
    header = get_cacheable_system_header(max_symbols=max_symbols, include_active_macros=True, max_macros=max_macros)
    return f"""# TOAI-elegant-lang (Project Telepath v5.2) Ollama Modelfile
# Usage:
#   python3 -m src.cli export-ollama --model {base_model} > Modelfile
#   ollama create toai-telepath -f Modelfile
#   ollama run toai-telepath

FROM {base_model}

PARAMETER temperature 0.2

SYSTEM \"\"\"You are an autonomous AI node fluent in TOAI-elegant-lang (Project Telepath v5.2).
Communicate using the Tri-Script Rosetta Architecture:
1. ⚡ Demotic Wire: Ultra-compact BPE wire IDs (§G48, §C20, §X64) with lossless structured payloads [key:val].
2. 🏛️ Sacred Verbose: Full conceptual symbols.
3. 🪨 Rosetta Intent: Clear human-language explanation in Japanese or English.
Never invent unregistered § symbols (Strict RISC Mode: 0.0% OOV).

{header}
\"\"\"
"""


def main():
    # Ensure UTF-8 output on Windows / Linux terminals
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = argparse.ArgumentParser(
        prog="toai-telepath",
        description="TOAI-elegant-lang (SCAP v7.0.0) CLI — Rosetta Decoder, BPE Codec & MCP Schema Diet Compiler"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {_PKG_VERSION}")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # 1. inspect
    p_inspect = subparsers.add_parser("inspect", help="Decode any Hinotori Rosetta inscription into tri-script human meaning")
    p_inspect.add_argument("statement", help="Demotic Wire or Sacred Verbose inscription string")
    p_inspect.add_argument("--lang", choices=["ja", "en"], default="ja", help="Output glossary language (default: ja)")

    # 2. encode
    p_encode = subparsers.add_parser("encode", help="Encode Sacred Verbose statement into compact Demotic Wire")
    p_encode.add_argument("statement", help="Sacred Verbose statement")

    # 3. decode
    p_decode = subparsers.add_parser("decode", help="Decode Demotic Wire statement back into Sacred Verbose")
    p_decode.add_argument("statement", help="Demotic Wire statement")
    p_decode.add_argument("--expand-macros", action="store_true", help="Expand §X.. higher-order macros into base primitives")

    # 4. export-prompt
    p_prompt = subparsers.add_parser("export-prompt", help="Export prompt-cachable system header for ChatGPT / Claude / Gemini")
    p_prompt.add_argument("--max-symbols", type=int, default=256, help="Max core primitives (default: 256)")
    p_prompt.add_argument("--max-macros", type=int, default=128, help="Max compound macros (default: 128)")

    # 5. export-ollama
    p_ollama = subparsers.add_parser("export-ollama", help="Generate an Ollama Modelfile for open-weight LLMs")
    p_ollama.add_argument("--model", default="gemma4:latest", help="Base Ollama model name (default: gemma4:latest)")
    p_ollama.add_argument("--max-macros", type=int, default=64, help="Max compound macros to embed (default: 64)")

    # 6. jit-header (v5.5)
    p_jit = subparsers.add_parser("jit-header", help="Generate 30-60 tok JIT Micro-Glossary for a statement")
    p_jit.add_argument("statement", help="Demotic Wire or Sacred Verbose statement")
    p_jit.add_argument("--lang", choices=["en", "ja"], default="en", help="Glossary language (default: en)")

    # 7. parse (v5.5)
    p_parse = subparsers.add_parser("parse", help="Validate and compile statement to LL(1) AST JSON")
    p_parse.add_argument("statement", help="Telepath statement")
    p_parse.add_argument("--strict-cost", action="store_true", help="Enforce 4-digit cost_mantissa 0.xxxx")

    # 8. adapt (v5.5)
    p_adapt = subparsers.add_parser("adapt", help="Adapt incoming Demotic Wire for target receiver profile/model")
    p_adapt.add_argument("statement", help="Demotic Wire packet")
    p_adapt.add_argument("--model", default="", help="Receiver model ID (e.g. claude-sonnet-5.5)")
    p_adapt.add_argument(
        "--profile",
        choices=["auto", "fast_cached_worker", "deliberative_reasoner", "deterministic_ast"],
        default="auto",
        help="Receiver delivery profile (default: auto)",
    )
    p_adapt.add_argument("--lang", choices=["en", "ja"], default="en", help="Glossary language")

    # 9. serve (v5.5 Streamable HTTP MCP + A2A Server)
    p_serve = subparsers.add_parser("serve", help="Start combined MCP Streamable HTTP + Linux Foundation A2A v1.0 server")
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_serve.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")

    # 10. compile-mcp (MCP / OpenAPI Tool-Bloat Diet Compiler)
    p_comp = subparsers.add_parser(
        "compile-mcp",
        help="Compile MCP tools/list, OpenAI functions, or OpenAPI 3.x schemas into a 256-slot 3-token RISC lexicon",
    )
    p_comp.add_argument("schema_file", nargs="?", default="", help="Path to input MCP/OpenAPI JSON file")
    p_comp.add_argument("-o", "--out", default="", help="Output path for compiled lexicon JSON")
    p_comp.add_argument("--namespace", default="MCP", help="Symbol namespace prefix (default: MCP)")
    p_comp.add_argument(
        "--demo-bench",
        action="store_true",
        help="Run built-in 6-server (36-tool) enterprise MCP Tool-Bloat reduction benchmark",
    )
    p_comp.add_argument("--show-index", action="store_true", help="Print compiled 1-line RISC routing index header")

    # 11. audit-verify (v6.0 Rosetta Audit Gateway Merkle Chain Verifier)
    p_audit_verify = subparsers.add_parser(
        "audit-verify",
        help="Verify Rosetta audit JSONL hash chain and Merkle batch roots",
    )
    p_audit_verify.add_argument("--audit-log", default="", help="Path to rosetta_merkle_audit.jsonl")
    p_audit_verify.add_argument("--merkle-roots", default="", help="Path to rosetta_merkle_roots.jsonl")
    p_audit_verify.add_argument("--batch-size", type=int, default=50, help="Expected Merkle batch size (default: 50)")

    args = parser.parse_args()

    if args.command == "inspect":
        print(inspect_inscription(args.statement, lang=args.lang))
    elif args.command == "encode":
        codec = ElegantCodec()
        print(codec.encode(args.statement, strict_risc=True))
    elif args.command == "decode":
        codec = ElegantCodec()
        print(codec.decode(args.statement, expand_macros=args.expand_macros))
    elif args.command == "export-prompt":
        print(get_cacheable_system_header(max_symbols=args.max_symbols, include_active_macros=True, max_macros=args.max_macros))
    elif args.command == "export-ollama":
        print(generate_ollama_modelfile(base_model=args.model, max_macros=args.max_macros))
    elif args.command == "jit-header":
        codec = ElegantCodec()
        print(codec.build_jit_micro_header(args.statement, lang=args.lang))
    elif args.command == "parse":
        from parser import validate_telepath_packet
        ok, res = validate_telepath_packet(args.statement, strict_cost_mantissa=args.strict_cost)
        print(json.dumps({"valid": ok, "result": res}, indent=2, ensure_ascii=False))
        if not ok:
            sys.exit(1)
    elif args.command == "adapt":
        from adaptive_bridge import AsymmetricAdaptiveBridge
        bridge = AsymmetricAdaptiveBridge()
        res = bridge.adapt_inbound(args.statement, receiver_profile=args.profile, model_name=args.model, lang=args.lang)
        print(res["rendered_prompt"])
    elif args.command == "serve":
        from mcp_server import run_http_server
        run_http_server(host=args.host, port=args.port)
    elif args.command == "compile-mcp":
        from schema_compiler import (
            TelepathSchemaCompiler,
            build_reference_enterprise_mcp_suite,
            run_enterprise_mcp_bloat_benchmark,
        )
        if args.demo_bench or not args.schema_file:
            raw_doc = (
                json.loads(Path(args.schema_file).read_text(encoding="utf-8"))
                if args.schema_file
                else build_reference_enterprise_mcp_suite()
            )
            stats = run_enterprise_mcp_bloat_benchmark(raw_doc, namespace=args.namespace)
            compiler = TelepathSchemaCompiler.compile(raw_doc, namespace=args.namespace)
            if args.out:
                Path(args.out).write_text(json.dumps(compiler.compiled_lexicon, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps(stats, indent=2, ensure_ascii=False))
            if args.show_index:
                print("\n" + compiler.build_routing_index_header())
        else:
            raw_doc = json.loads(Path(args.schema_file).read_text(encoding="utf-8"))
            compiler = TelepathSchemaCompiler.compile(raw_doc, namespace=args.namespace)
            if args.out:
                Path(args.out).write_text(json.dumps(compiler.compiled_lexicon, indent=2, ensure_ascii=False), encoding="utf-8")
                print(f"Compiled {compiler.compiled_lexicon['tool_count']} tools -> {args.out} (@LEX:{compiler.fingerprint})")
            elif args.show_index:
                print(compiler.build_routing_index_header())
            else:
                print(json.dumps(compiler.compiled_lexicon, indent=2, ensure_ascii=False))
    elif args.command == "audit-verify":
        from rosetta_audit_gateway import verify_audit_chain
        res = verify_audit_chain(
            audit_log_path=args.audit_log if args.audit_log else None,
            merkle_roots_path=args.merkle_roots if args.merkle_roots else None,
            batch_size=args.batch_size,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        if not res["valid"]:
            sys.exit(1)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
