"""
Unit tests for TOAI-elegant-lang v6.0 Step 1 Ticket 1:
  - Base-128 lexicon (0x00..0x7F) integrity
  - src/pack_compiler.py deterministic compilation, validation, collision detection,
    slot range (0x80..0xFF), CLI behavior, and pure-ASCII compliance.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import pack_compiler  # noqa: E402
from pack_compiler import (  # noqa: E402
    compile_domain_pack,
    get_pack_output_path,
    load_base_128_symbols,
)


class TestPackCompilerV6:
    def test_01_pack_compiler_is_pure_ascii_and_base128_valid(self):
        compiler_src = (SRC_DIR / "pack_compiler.py").read_text(encoding="utf-8")
        assert compiler_src.isascii()

        base_path = REPO_ROOT / "lexicon" / "base_128.json"
        assert base_path.is_file()
        base_data = json.loads(base_path.read_text(encoding="utf-8"))
        assert base_data["slot_range"]["start"] == "0x00"
        assert base_data["slot_range"]["end"] == "0x7F"
        assert base_data["slot_range"]["count"] == 128
        assert len(base_data["slots"]) == 128
        for idx, entry in enumerate(base_data["slots"]):
            assert entry["slot_index"] == idx
            assert entry["slot"] == f"0x{idx:02X}"
            assert entry["symbol"].isascii()

        reserved = load_base_128_symbols(base_path)
        assert "OMEGA" in reserved
        assert "PROTO_TX_ROLLBACK" in reserved

    def test_02_determinism_of_sha256_and_pack_id(self, tmp_path: Path):
        input_a = {
            "domain": "order_flow",
            "symbols": ["ZETA_STEP", "ALPHA_STEP", "BETA_STEP"],
        }
        input_b = {
            "domain": "order_flow",
            "symbols": ["BETA_STEP", "ZETA_STEP", "ALPHA_STEP"],
        }
        res_a = compile_domain_pack(input_a, output_dir=tmp_path)
        res_b = compile_domain_pack(input_b, output_dir=tmp_path)

        assert res_a["sha256"] == res_b["sha256"]
        assert res_a["hex8"] == res_a["sha256"][:8]
        assert res_a["pack_id"] == f"@PACK:order_flow:{res_a['hex8']}"
        assert res_a["pack_id"] == res_b["pack_id"]
        assert [s["symbol"] for s in res_a["slots"]] == [
            "ALPHA_STEP",
            "BETA_STEP",
            "ZETA_STEP",
        ]

    def test_03_base128_collision_detection(self, tmp_path: Path):
        with pytest.raises(ValueError, match="Base-128"):
            compile_domain_pack(
                {"domain": "bad_collision", "symbols": ["CUSTOM_OK", "OMEGA"]},
                output_dir=tmp_path,
                write_output=False,
            )

        with pytest.raises(ValueError, match="Base-128"):
            compile_domain_pack(
                {"domain": "bad_collision", "symbols": ["PROTO_TX_ROLLBACK"]},
                output_dir=tmp_path,
                write_output=False,
            )

    def test_04_reject_over_128_slots_duplicates_and_invalid_symbols(self, tmp_path: Path):
        # 129 symbols -> ValueError
        over_limit = [f"SYM_{i:03d}" for i in range(129)]
        with pytest.raises(ValueError, match="capacity"):
            compile_domain_pack(
                {"domain": "overflow_dom", "symbols": over_limit},
                output_dir=tmp_path,
                write_output=False,
            )

        # Duplicate symbols -> ValueError
        with pytest.raises(ValueError, match="Duplicate"):
            compile_domain_pack(
                {"domain": "dup_dom", "symbols": ["DUP_SYM", "DUP_SYM"]},
                output_dir=tmp_path,
                write_output=False,
            )

        # Invalid symbol names -> ValueError
        bad_names = [
            "lowercase_sym",
            "HYPHEN-SYM",
            "1STARTS_WITH_DIGIT",
            "HAS SPACE",
            "DOUBLE__UNDERSCORE",
            "_LEADING_UNDERSCORE",
            "TRAILING_UNDERSCORE_",
            "NON_ASCII_\u00a7",
            "",
        ]
        for bad in bad_names:
            with pytest.raises(ValueError):
                compile_domain_pack(
                    {"domain": "invalid_dom", "symbols": [bad]},
                    output_dir=tmp_path,
                    write_output=False,
                )

    def test_05_output_json_and_slot_range_0x80_to_0xff(self, tmp_path: Path):
        # Exact 128 boundary test (0x80..0xFF)
        max_symbols = [f"DOMAIN_OP_{i:03d}" for i in range(128)]
        mcp_payload = {
            "domain": "max_mcp_domain",
            "tools": [
                {"name": sym, "description": f"Op {sym}"} for sym in max_symbols
            ],
        }
        pack = compile_domain_pack(mcp_payload, output_dir=tmp_path)
        out_path = get_pack_output_path(pack, output_dir=tmp_path)
        assert out_path.is_file()

        loaded = json.loads(out_path.read_text(encoding="utf-8"))
        assert loaded["pack_id"] == pack["pack_id"]
        assert loaded["slot_range"]["start"] == "0x80"
        assert loaded["slot_range"]["end"] == "0xFF"
        assert loaded["slot_range"]["count"] == 128
        assert len(loaded["slots"]) == 128

        for offset, entry in enumerate(loaded["slots"]):
            expected_idx = 0x80 + offset
            assert 0x80 <= entry["slot_index"] <= 0xFF
            assert entry["slot_index"] == expected_idx
            assert entry["slot"] == f"0x{expected_idx:02X}"
            assert loaded["symbols"][entry["symbol"]] == entry["slot"]

    def test_06_cli_and_initial_v2_pipeline_pack_integrity(self, tmp_path: Path):
        # Verify pre-built initial V2 pipeline sample pack in lexicon/packs/
        packs_dir = REPO_ROOT / "lexicon" / "packs"
        v2_packs = sorted(packs_dir.glob("toai_v2_pipeline_*.json"))
        assert len(v2_packs) >= 1
        sample_pack = json.loads(v2_packs[0].read_text(encoding="utf-8"))
        for req_sym in ("DEV", "QA", "SECURITY_AUDIT", "ARTICLE_SYNTHESIS", "HOLD_FOR_HUMAN"):
            assert req_sym in sample_pack["symbols"]
            slot_val = int(sample_pack["symbols"][req_sym], 16)
            assert 0x80 <= slot_val <= 0xFF

        # Verify CLI execution
        src_file = tmp_path / "cli_input.json"
        src_file.write_text(
            json.dumps({"tools": [{"name": "CLI_TOOL_A"}, {"name": "CLI_TOOL_B"}]}),
            encoding="utf-8",
        )
        proc = subprocess.run(
            [
                sys.executable,
                str(SRC_DIR / "pack_compiler.py"),
                str(src_file),
                "--domain",
                "cli_test",
                "--output-dir",
                str(tmp_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        cli_out = json.loads(proc.stdout.strip())
        assert cli_out["pack_id"].startswith("@PACK:cli_test:")
        assert Path(cli_out["output_path"]).is_file()
