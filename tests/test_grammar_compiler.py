"""
Unit tests for TOAI-elegant-lang v6.0 Step 1 Ticket 2:
  - src/grammar_compiler.py pure-ASCII and zero-dependency compliance
  - compile_gbnf determinism, mandatory rules, and OOV symbol prohibition
  - compile_ollama_schema enum completeness, pack_id const lock, additionalProperties: false
  - ast_json_to_demotic bijection and strict validation (OOV / out-of-range confidence_p)
  - CLI execution across gbnf, ollama-schema, and demotic modes
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import grammar_compiler  # noqa: E402
from grammar_compiler import (  # noqa: E402
    ast_json_to_demotic,
    compile_gbnf,
    compile_ollama_schema,
    demotic_to_ast_json,
)

BASE_PATH = REPO_ROOT / "lexicon" / "base_128.json"
V2_PACK_PATH = REPO_ROOT / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json"


def _expected_v2_symbols() -> list[str]:
    base_doc = json.loads(BASE_PATH.read_text(encoding="utf-8"))
    pack_doc = json.loads(V2_PACK_PATH.read_text(encoding="utf-8"))
    base_syms = {entry["symbol"] for entry in base_doc["slots"]}
    pack_syms = {entry["symbol"] for entry in pack_doc["slots"]}
    return sorted(base_syms | pack_syms)


class TestGrammarCompilerV6:
    def test_01_source_is_pure_ascii_and_no_hardcoded_urls(self):
        src_text = (SRC_DIR / "grammar_compiler.py").read_text(encoding="utf-8")
        assert src_text.isascii()
        assert "http://" not in src_text
        assert "https://" not in src_text

    def test_02_compile_gbnf_determinism_rules_and_no_oov(self):
        gbnf_a = compile_gbnf(BASE_PATH, V2_PACK_PATH)
        gbnf_b = compile_gbnf(BASE_PATH, V2_PACK_PATH)
        assert gbnf_a == gbnf_b
        assert gbnf_a.isascii()

        for rule_prefix in (
            "root ::=",
            "packet ::=",
            "header ::=",
            "pack-id ::=",
            "causal-expr ::=",
            "op-call ::=",
            "sigil ::=",
            "symbol ::=",
            "causal-arrow ::=",
            "probability ::=",
            "payload ::=",
            "ws ::=",
        ):
            assert rule_prefix in gbnf_a

        assert '"@PACK:toai_v2_pipeline:8497debc"' in gbnf_a

        symbol_line = next(
            line for line in gbnf_a.splitlines() if line.startswith("symbol ::=")
        )
        emitted_symbols = re.findall(r'"([A-Z0-9_]+)"', symbol_line)
        expected_symbols = _expected_v2_symbols()
        assert emitted_symbols == expected_symbols
        assert "DEV" in emitted_symbols
        assert "OMEGA" in emitted_symbols
        assert "UNREGISTERED_HALLUCINATED_OP" not in gbnf_a
        assert "INVENTED_SYMBOL" not in emitted_symbols

    def test_03_compile_ollama_schema_structure_const_enums_and_strictness(self):
        schema_a = compile_ollama_schema(BASE_PATH, V2_PACK_PATH)
        schema_b = compile_ollama_schema(BASE_PATH, V2_PACK_PATH)
        assert schema_a == schema_b

        assert schema_a["type"] == "object"
        assert schema_a["additionalProperties"] is False

        expected_fields = [
            "thought",
            "pack_id",
            "src_op",
            "payload",
            "confidence_p",
            "dst_op",
            "fallback_op",
        ]
        props = schema_a["properties"]
        assert list(props.keys()) == expected_fields
        assert schema_a["required"] == expected_fields

        assert props["thought"]["type"] == "string"
        assert props["pack_id"] == {
            "type": "string",
            "const": "@PACK:toai_v2_pipeline:8497debc",
        }
        assert props["payload"]["type"] == "object"
        assert props["confidence_p"] == {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0,
        }

        expected_symbols = _expected_v2_symbols()
        assert props["src_op"] == {"type": "string", "enum": expected_symbols}
        assert props["dst_op"] == {"type": "string", "enum": expected_symbols}
        assert props["fallback_op"] == {
            "anyOf": [
                {"type": "string", "enum": expected_symbols},
                {"type": "null"},
            ]
        }

    def test_04_ast_json_to_demotic_conversion_and_bijection(self):
        ast_full = {
            "thought": "Route failing dev build to QA with human safety gate fallback.",
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "DEV",
            "payload": {"retries": 2, "branch": "main", "strict": True},
            "confidence_p": 0.9375,
            "dst_op": "QA_VERIFY",
            "fallback_op": "HOLD_FOR_HUMAN",
        }
        wire = ast_json_to_demotic(ast_full)
        assert wire == (
            '@PACK:toai_v2_pipeline:8497debc :: '
            '\u00a7DEV [branch:"main", retries:2, strict:true] '
            '-[p:0.9375]-> \u00a7QA_VERIFY => \u00a7HOLD_FOR_HUMAN'
        )
        recovered = demotic_to_ast_json(wire)
        assert recovered == {
            "pack_id": ast_full["pack_id"],
            "src_op": ast_full["src_op"],
            "payload": ast_full["payload"],
            "confidence_p": ast_full["confidence_p"],
            "dst_op": ast_full["dst_op"],
            "fallback_op": ast_full["fallback_op"],
        }
        assert ast_json_to_demotic(recovered) == wire

        ast_minimal = {
            "thought": "Proceed directly to deploy gate.",
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "QA_PASSED",
            "payload": {},
            "confidence_p": 1.0,
            "dst_op": "DEPLOY_GATE",
            "fallback_op": None,
        }
        wire_min = ast_json_to_demotic(ast_minimal)
        assert wire_min == (
            "@PACK:toai_v2_pipeline:8497debc :: "
            "\u00a7QA_PASSED -[p:1.0]-> \u00a7DEPLOY_GATE"
        )
        assert demotic_to_ast_json(wire_min) == {
            "pack_id": ast_minimal["pack_id"],
            "src_op": "QA_PASSED",
            "payload": {},
            "confidence_p": 1.0,
            "dst_op": "DEPLOY_GATE",
            "fallback_op": None,
        }

    def test_05_ast_json_to_demotic_rejects_oov_and_invalid_confidence(self):
        valid_base = {
            "thought": "Nominal transition",
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "DEV",
            "payload": {"stage": "unit"},
            "confidence_p": 0.5,
            "dst_op": "QA",
            "fallback_op": None,
        }

        for field in ("src_op", "dst_op", "fallback_op"):
            bad_ast = dict(valid_base)
            bad_ast[field] = "HALLUCINATED_OOV_SYMBOL"
            with pytest.raises(ValueError, match="Unregistered"):
                ast_json_to_demotic(bad_ast)

        for bad_prob in (-0.0001, 1.0001, -1, 2, math.nan, math.inf, -math.inf, True, False, "0.5"):
            bad_ast = dict(valid_base)
            bad_ast["confidence_p"] = bad_prob
            with pytest.raises(ValueError, match="confidence_p"):
                ast_json_to_demotic(bad_ast)

        bad_pack = dict(valid_base)
        bad_pack["pack_id"] = "@PACK:unknown_pack:00000000"
        with pytest.raises(ValueError):
            ast_json_to_demotic(bad_pack)

        extra_key = dict(valid_base)
        extra_key["unexpected"] = 123
        with pytest.raises(ValueError, match="Unexpected"):
            ast_json_to_demotic(extra_key)

    def test_06_cli_gbnf_ollama_schema_and_demotic(self, tmp_path: Path):
        gbnf_proc = subprocess.run(
            [
                sys.executable,
                str(SRC_DIR / "grammar_compiler.py"),
                "--pack",
                str(V2_PACK_PATH),
                "--format",
                "gbnf",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "root ::= packet" in gbnf_proc.stdout

        schema_proc = subprocess.run(
            [
                sys.executable,
                str(SRC_DIR / "grammar_compiler.py"),
                "--pack",
                str(V2_PACK_PATH),
                "--format",
                "ollama-schema",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        parsed_schema = json.loads(schema_proc.stdout)
        assert parsed_schema["properties"]["pack_id"]["const"] == "@PACK:toai_v2_pipeline:8497debc"

        ast_file = tmp_path / "ast.json"
        ast_file.write_text(
            json.dumps(
                {
                    "thought": "CLI test",
                    "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                    "src_op": "OMEGA",
                    "payload": {"ok": True},
                    "confidence_p": 0.8,
                    "dst_op": "DEV",
                    "fallback_op": "SAFE_FALLBACK_STATE",
                }
            ),
            encoding="utf-8",
        )
        demotic_proc = subprocess.run(
            [
                sys.executable,
                str(SRC_DIR / "grammar_compiler.py"),
                "--format",
                "demotic",
                "--ast-json",
                str(ast_file),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "@PACK:toai_v2_pipeline:8497debc ::" in demotic_proc.stdout
        assert "OMEGA" in demotic_proc.stdout

    def test_07_edge_slm_cfg_bench_mock_env_and_keep_alive(self, tmp_path: Path, monkeypatch):
        bench_dir = REPO_ROOT / "benchmarks"
        if str(bench_dir) not in sys.path:
            sys.path.insert(0, str(bench_dir))
        import edge_slm_cfg_bench  # noqa: E402

        bench_src = (bench_dir / "edge_slm_cfg_bench.py").read_text(encoding="utf-8")
        assert bench_src.isascii()
        assert "http://" not in bench_src
        assert "https://" not in bench_src

        monkeypatch.setenv("OLLAMA_HOST", "127.0.0.1:11434")
        monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
        assert edge_slm_cfg_bench.resolve_ollama_base_url() == "http://127.0.0.1:11434"

        seen_keep_alives = []

        def spy_requester(url: str, payload=None, timeout_sec: float = 120.0):
            if payload is not None:
                seen_keep_alives.append(payload.get("keep_alive"))
            return edge_slm_cfg_bench._mock_chat_requester(url, payload=payload, timeout_sec=timeout_sec)

        summaries, out_path = edge_slm_cfg_bench.run_benchmark(
            turns_per_condition=2,
            results_dir=tmp_path,
            mock=True,
            requester=spy_requester,
        )
        assert out_path.is_file()
        assert len(summaries) == 4
        assert all(ka == "5m" for ka in seen_keep_alives)
        v6_summary = next(row for row in summaries if row["condition"] == "toai_v6_cfg")
        assert v6_summary["syntax_error_count"] == 0
        assert v6_summary["exec_pass_count"] == 2

