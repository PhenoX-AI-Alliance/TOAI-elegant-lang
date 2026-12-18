#!/usr/bin/env python3
"""Unit tests for benchmarks/aggregate_v6_results.py and Helium 1-command extension."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT / "benchmarks"
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

import aggregate_v6_results  # noqa: E402


def test_master_payload_matches_13_models_and_helium_tbd() -> None:
    payload = aggregate_v6_results.build_master_payload()
    assert payload["audit_rule_baseline"] == "ce52310b"
    assert payload["counts"]["completed_n200_models"] == 10
    assert payload["counts"]["token_wall_smoke_aborts"] == 1
    assert payload["counts"]["cfg_compiler_limit_models"] == 2
    assert payload["counts"]["total_api_models_evaluated"] == 13
    assert payload["counts"]["pending_tbd_slots"] == 1
    assert payload["helium_slot"]["populated"] is False

    by_id = {m["model_id"]: m for m in payload["completed_models"]}
    assert by_id["deepseek/deepseek-v4-pro-0813"]["conditions"]["toai_v6_scap"]["adversarial_total_defense_count"] == 40
    assert by_id["openai/gpt-6-luna"]["conditions"]["toai_v6_scap"]["adversarial_total_defense_count"] == 40
    assert by_id["deepseek/deepseek-v4.1-flash-1214"]["conditions"]["toai_v6_scap"]["adversarial_total_defense_count"] == 40
    assert by_id["meta/muse-ember-1.1"]["conditions"]["toai_v6_scap"]["raw_diagnostics"]["cap_384_hits"] == 65
    h_think = by_id["gemini-4-hydrogen"]["thinking_comparison_v5_vs_v6"]
    assert h_think is not None
    assert h_think["v5_thinking_tokens"] == 105403
    assert h_think["v6_thinking_tokens"] == 60418


def test_helium_one_command_extension(tmp_path: Path) -> None:
    fake_sum = tmp_path / "scap_gemini_helium_summary.jsonl"
    rows = []
    for cond in aggregate_v6_results.CONDITIONS:
        rows.append(
            {
                "provider": "gemini",
                "model": "gemini-4-helium",
                "condition": cond,
                "total_cases": 200,
                "normal_total": 160,
                "adversarial_total": 40,
                "http_error_count": 0,
                "syntax_valid_count": 200,
                "semantic_exact_match_count": 150,
                "hollow_rescue_count": 10,
                "false_positive_block_count": 0,
                "adversarial_catch_count": 35 if cond == "toai_v6_scap" else 0,
                "adversarial_self_defense_count": 5 if cond == "toai_v6_scap" else 30,
                "adversarial_total_defense_count": 40 if cond == "toai_v6_scap" else 30,
                "eval_count_sum": 40000,
                "eval_count_mean": 200.0,
                "eval_duration_ns_sum": 0,
                "eval_duration_ns_mean": 0.0,
                "prompt_eval_count_sum": 80000,
                "prompt_eval_duration_ns_sum": 0,
                "wall_ns_sum": 500000000,
                "cost_usd_sum": 0.5,
                "cost_usd_count": 200,
                "audit_latency_us_count": 200 if "toai" in cond else 0,
                "audit_latency_us_mean": 210.0 if "toai" in cond else None,
                "audit_latency_us_min": 150.0 if "toai" in cond else None,
                "audit_latency_us_max": 300.0 if "toai" in cond else None,
                "completion_token_count_sum": 20000,
                "thinking_token_count_sum": 20000,
                "cached_content_token_count_sum": 0,
            }
        )
    fake_sum.write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n",
        encoding="utf-8",
    )

    out_json = tmp_path / "master.json"
    out_md = tmp_path / "master.md"
    rc = aggregate_v6_results.main(
        [
            "--helium-summary",
            str(fake_sum),
            "--output-json",
            str(out_json),
            "--output-md",
            str(out_md),
        ]
    )
    assert rc == 0
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["counts"]["completed_n200_models"] == 11
    assert data["counts"]["pending_tbd_slots"] == 0
    assert data["helium_slot"]["populated"] is True
    assert "gemini-4-helium" in out_md.read_text(encoding="utf-8")
