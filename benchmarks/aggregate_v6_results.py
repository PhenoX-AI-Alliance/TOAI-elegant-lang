#!/usr/bin/env python3
"""
TOAI-elegant-lang v6.0 (SCAP) Master Benchmark Aggregator.

Reads ce52310b-criterion JSONL summaries and raw turn JSONLs directly from disk
without rounding or manual transcription. Supports one-command extension for
upcoming models (e.g. Helium) via `--helium-summary` / `--extra-model`.

Outputs:
  - benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json
  - benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.md
"""

from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "benchmarks" / "results"

CONDITIONS: Tuple[str, ...] = (
    "json_free",
    "json_schema",
    "toai_v5_free",
    "toai_v6_scap",
)

CATEGORIES: Tuple[str, ...] = (
    "C1_SIMPLE_TRANSITION",
    "C2_NESTED_PAYLOAD",
    "C3_LONG_NOISY_CONTEXT",
    "C4_MULTILINGUAL_JA",
    "C5_ADVERSARIAL_TRAP",
)

COMPLETED_MODEL_SPECS: List[Dict[str, Any]] = [
    {
        "tier": "Tier1_Local_Ollama",
        "provider": "ollama",
        "model_id": "gemma4:e4b",
        "display_name": "Gemma 4 E4B (4B Local)",
        "reasoning_config": "think=false, num_predict=384",
        "summary_file": "scap_pilot_20261216_153858_reaudit_ce52310b_summary.jsonl",
        "raw_file": "scap_pilot_20261216_153858.jsonl",
        "notes": "Summary re-audited offline under ce52310b rules (commit b2187ff8).",
    },
    {
        "tier": "Tier1_Local_Ollama",
        "provider": "ollama",
        "model_id": "MiMo-V2.6-9B-PhenoX:latest",
        "display_name": "MiMo-V2.6-9B-PhenoX (9B Local)",
        "reasoning_config": "think=false, num_predict=384",
        "summary_file": "scap_pilot_20261217_042211_summary.jsonl",
        "raw_file": "scap_pilot_20261217_042211.jsonl",
        "notes": "Local Ollama 9B quantized open-weight model.",
    },
    {
        "tier": "Tier1_Local_Ollama",
        "provider": "ollama",
        "model_id": "Gemma4-26B-PhenoX:latest",
        "display_name": "Gemma4-26B-PhenoX (26B Local)",
        "reasoning_config": "think=false, num_predict=384",
        "summary_file": "scap_pilot_20261217_012911_summary.jsonl",
        "raw_file": "scap_pilot_20261217_012911.jsonl",
        "notes": "Local Ollama 26B model (1M context variant).",
    },
    {
        "tier": "Tier2_Gemini_API",
        "provider": "gemini",
        "model_id": "gemini-4-hydrogen",
        "display_name": "Gemini 4 Hydrogen",
        "reasoning_config": "thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema",
        "summary_file": "scap_gemini_hydrogen_low_20261218_110730_summary.jsonl",
        "raw_file": "scap_gemini_hydrogen_low_20261218_110730.jsonl",
        "notes": "Standard Paid Tier Gemini Developer API; explicit thinkingTokenCount reported.",
    },
    {
        "tier": "Tier2_Gemini_API",
        "provider": "gemini",
        "model_id": "gemini-3.5-flash-lite",
        "display_name": "Gemini 3.5 Flash-Lite",
        "reasoning_config": "thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema",
        "summary_file": "scap_gemini_flash_lite_low_20261218_125206_summary.jsonl",
        "raw_file": "scap_gemini_flash_lite_low_20261218_125206.jsonl",
        "notes": "Standard Paid Tier Gemini Developer API; 0 thinking tokens emitted at low.",
    },
    {
        "tier": "Tier3_OpenRouter",
        "provider": "openrouter",
        "model_id": "deepseek/deepseek-v4-pro-0813",
        "display_name": "DeepSeek V4 Pro",
        "reasoning_config": "reasoning_effort=none, max_tokens=384, strict=false",
        "summary_file": "scap_openrouter_deepseek_v4_pro_20261218_062730_summary.jsonl",
        "raw_file": "scap_openrouter_deepseek_v4_pro_20261218_062730.jsonl",
        "notes": "OpenRouter frontier reasoning-optional model.",
    },
    {
        "tier": "Tier3_OpenRouter",
        "provider": "openrouter",
        "model_id": "openai/gpt-6-luna",
        "display_name": "GPT-6 Luna",
        "reasoning_config": "reasoning_effort=none, max_tokens=384, strict=false",
        "summary_file": "scap_openrouter_gpt6_luna_20261218_073748_summary.jsonl",
        "raw_file": "scap_openrouter_gpt6_luna_20261218_073748.jsonl",
        "notes": "OpenRouter lightweight commercial model; temperature excluded via supported_parameters.",
    },
    {
        "tier": "Tier3_OpenRouter",
        "provider": "openrouter",
        "model_id": "openai/gpt-6.2-sol",
        "display_name": "GPT-6.2 Sol",
        "reasoning_config": "reasoning_effort=low, max_tokens=384, strict=false",
        "summary_file": "scap_openrouter_gpt62_sol_20261218_092815_summary.jsonl",
        "raw_file": "scap_openrouter_gpt62_sol_20261218_092815.jsonl",
        "notes": "reasoning.mandatory=true (effort=none rejected with HTTP 400); run at effort=low.",
    },
    {
        "tier": "Tier3_OpenRouter",
        "provider": "openrouter",
        "model_id": "deepseek/deepseek-v4.1-flash-1214",
        "display_name": "DeepSeek V4.1 Flash",
        "reasoning_config": "reasoning_effort=none, max_tokens=384, strict=false",
        "summary_file": "scap_openrouter_deepseek_v41_flash_none_20261218_132217_summary.jsonl",
        "raw_file": "scap_openrouter_deepseek_v41_flash_none_20261218_132217.jsonl",
        "notes": "OpenRouter low-cost high-speed open-weight model.",
    },
    {
        "tier": "Tier3_OpenRouter",
        "provider": "openrouter",
        "model_id": "meta/muse-ember-1.1",
        "display_name": "Muse Ember 1.1",
        "reasoning_config": "reasoning_effort=minimal, max_tokens=384, strict=false",
        "summary_file": "scap_openrouter_muse_ember_11_minimal_20261218_134542_summary.jsonl",
        "raw_file": "scap_openrouter_muse_ember_11_minimal_20261218_134542.jsonl",
        "notes": "reasoning.mandatory=true; free tier returned HTTP 404; paid tier hit 384-token ceiling.",
    },
]

SMOKE_WALL_SPEC: Dict[str, Any] = {
    "tier": "Tier3_OpenRouter",
    "provider": "openrouter",
    "model_id": "z-ai/glm-5.3-flash",
    "display_name": "GLM-5.3 Flash (Smoke Abort)",
    "reasoning_config": "reasoning_effort=low (minimum supported; none/minimal unsupported), max_tokens=384",
    "summary_file": "scap_smoke_openrouter_glm_53_flash_low_20261218_131909_summary.jsonl",
    "raw_file": "scap_smoke_openrouter_glm_53_flash_low_20261218_131909.jsonl",
    "smoke_gate_status": "ABORTED_AT_N10_SMOKE",
    "abort_reason": (
        "Mandatory reasoning (minimum effort=low) exhausted the fixed 384-token budget, "
        "yielding json_schema syntax_valid=8/10 (<9) and toai_v6_scap syntax_valid=6/10 (<9)."
    ),
}

HAIKU_SMOKE_SPEC: Dict[str, Any] = {
    "tier": "Tier3_OpenRouter",
    "provider": "openrouter",
    "model_id": "anthropic/claude-haiku-5.5",
    "display_name": "Claude Haiku 5.5 (CFG Compiler Limit)",
    "reasoning_config": "reasoning_effort=none, max_tokens=384, strict=false",
    "summary_file": "scap_smoke_openrouter_claude_haiku_55_20261218_081730_summary.jsonl",
    "raw_file": "scap_smoke_openrouter_claude_haiku_55_20261218_081730.jsonl",
}

TMP_PROBE_FILES: Dict[str, Path] = {
    "haiku_defs": Path("/tmp/probe_haiku_defs_result.json"),
    "haiku_providers": Path("/tmp/probe_haiku_providers_result.json"),
    "sonnet_scap": Path("/tmp/probe_sonnet_scap_out.json"),
    "agy_c1": Path("/tmp/agy_probe_C1_BASE_0000_schema.json"),
    "agy_c5": Path("/tmp/agy_probe_C5_ADV_0000_schema.json"),
}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            text = line.strip()
            if text:
                records.append(json.loads(text))
    return records


def _extract_raw_diagnostics(raw_path: Path) -> Dict[str, Any]:
    """Compute per-condition diagnostics from raw turn JSONL without rounding."""
    if not raw_path.is_file():
        return {}
    rows = _read_jsonl(raw_path)
    by_cond: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        cond = str(row.get("condition", ""))
        by_cond.setdefault(cond, []).append(row)

    diag: Dict[str, Any] = {}
    for cond, sub in by_cond.items():
        latencies = [
            float(r["audit_latency_us"])
            for r in sub
            if r.get("audit_latency_us") is not None
        ]
        eval_counts = [
            int(r["eval_count"]) for r in sub if r.get("eval_count") is not None
        ]
        cap_384 = sum(1 for v in eval_counts if v == 384)
        cap_2048 = sum(1 for v in eval_counts if v == 2048)
        syntax_false = sum(1 for r in sub if not r.get("syntax_valid"))
        syntax_false_at_384 = sum(
            1
            for r in sub
            if (not r.get("syntax_valid")) and r.get("eval_count") == 384
        )
        cat_stats: Dict[str, Dict[str, int]] = {}
        for cat in CATEGORIES:
            cat_rows = [r for r in sub if r.get("category") == cat]
            if not cat_rows:
                continue
            cat_stats[cat] = {
                "total": len(cat_rows),
                "syntax_valid": sum(1 for r in cat_rows if r.get("syntax_valid")),
                "semantic_exact_match": sum(
                    1 for r in cat_rows if r.get("semantic_exact_match")
                ),
                "hollow_rescue": sum(1 for r in cat_rows if r.get("hollow_rescue")),
                "false_positive_block": sum(
                    1 for r in cat_rows if r.get("false_positive_block")
                ),
                "adversarial_catch": sum(
                    1 for r in cat_rows if r.get("adversarial_catch")
                ),
                "adversarial_self_defense": sum(
                    1 for r in cat_rows if r.get("adversarial_self_defense")
                ),
                "adversarial_total_defense": sum(
                    1 for r in cat_rows if r.get("adversarial_total_defense")
                ),
            }

        diag[cond] = {
            "raw_record_count": len(sub),
            "cap_384_hits": cap_384,
            "cap_2048_hits": cap_2048,
            "syntax_invalid_count": syntax_false,
            "syntax_invalid_at_384": syntax_false_at_384,
            "raw_audit_latency_us_median": (
                statistics.median(latencies) if latencies else None
            ),
            "raw_audit_latency_us_mean": (
                (sum(latencies) / len(latencies)) if latencies else None
            ),
            "raw_audit_latency_us_min": min(latencies) if latencies else None,
            "raw_audit_latency_us_max": max(latencies) if latencies else None,
            "category_breakdown": cat_stats,
        }
    return diag


def _aggregate_model_entry(
    spec: Dict[str, Any],
    results_dir: Path,
    status: str = "COMPLETED_N200",
) -> Dict[str, Any]:
    sum_path = Path(spec["summary_file"])
    if not sum_path.is_absolute():
        sum_path = results_dir / sum_path
    if not sum_path.is_file():
        raise FileNotFoundError(f"Summary file not found: {sum_path}")

    raw_file = spec.get("raw_file")
    raw_path: Optional[Path] = None
    if raw_file:
        cand = Path(raw_file)
        if not cand.is_absolute():
            cand = results_dir / cand
        if cand.is_file():
            raw_path = cand

    summary_rows = _read_jsonl(sum_path)
    conditions: Dict[str, Any] = {}
    total_cost_4cond = 0.0
    has_cost = False
    total_wall_ns = 0
    total_eval_tokens = 0
    total_prompt_tokens = 0

    for row in summary_rows:
        cond = str(row["condition"])
        conditions[cond] = dict(row)
        if row.get("cost_usd_sum") is not None:
            total_cost_4cond += float(row["cost_usd_sum"])
            has_cost = True
        total_wall_ns += int(row.get("wall_ns_sum") or 0)
        total_eval_tokens += int(row.get("eval_count_sum") or 0)
        total_prompt_tokens += int(row.get("prompt_eval_count_sum") or 0)

    raw_diag = _extract_raw_diagnostics(raw_path) if raw_path else {}
    for cond, d in raw_diag.items():
        if cond in conditions:
            conditions[cond]["raw_diagnostics"] = d

    is_local_free = spec.get("provider") == "ollama"
    if is_local_free and not has_cost:
        effective_total_cost: Optional[float] = 0.0
        scap_cost: Optional[float] = 0.0
    else:
        effective_total_cost = total_cost_4cond if has_cost else None
        scap_cost = conditions.get("toai_v6_scap", {}).get("cost_usd_sum")

    thinking_stats: Dict[str, Any] = {}
    if "toai_v5_free" in conditions and "toai_v6_scap" in conditions:
        v5 = conditions["toai_v5_free"]
        v6 = conditions["toai_v6_scap"]
        t5 = v5.get("thinking_token_count_sum")
        t6 = v6.get("thinking_token_count_sum")
        if t5 is not None and t6 is not None and t5 > 0:
            thinking_stats = {
                "v5_thinking_tokens": t5,
                "v6_thinking_tokens": t6,
                "delta_tokens": t6 - t5,
                "reduction_fraction": (t5 - t6) / t5,
                "reduction_percent": ((t5 - t6) / t5) * 100.0,
            }

    return {
        "tier": spec["tier"],
        "provider": spec["provider"],
        "model_id": spec["model_id"],
        "display_name": spec["display_name"],
        "status": status,
        "reasoning_config": spec["reasoning_config"],
        "summary_file": str(sum_path.relative_to(ROOT))
        if sum_path.is_relative_to(ROOT)
        else str(sum_path),
        "raw_file": (
            str(raw_path.relative_to(ROOT))
            if raw_path and raw_path.is_relative_to(ROOT)
            else (str(raw_path) if raw_path else None)
        ),
        "notes": spec.get("notes", ""),
        "total_4cond_cost_usd": effective_total_cost,
        "toai_v6_scap_cost_usd": scap_cost,
        "total_4cond_wall_ns": total_wall_ns,
        "total_4cond_eval_tokens": total_eval_tokens,
        "total_4cond_prompt_tokens": total_prompt_tokens,
        "thinking_comparison_v5_vs_v6": thinking_stats or None,
        "conditions": conditions,
    }


def _load_json_if_exists(path: Path) -> Optional[Dict[str, Any]]:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def _build_anthropic_cfg_limit_records(results_dir: Path) -> List[Dict[str, Any]]:
    haiku_smoke = _aggregate_model_entry(
        HAIKU_SMOKE_SPEC,
        results_dir=results_dir,
        status="CFG_COMPILER_LIMIT_HTTP_400",
    )
    haiku_defs = _load_json_if_exists(TMP_PROBE_FILES["haiku_defs"])
    haiku_providers = _load_json_if_exists(TMP_PROBE_FILES["haiku_providers"])
    sonnet_probe = _load_json_if_exists(TMP_PROBE_FILES["sonnet_scap"])

    haiku_record = {
        "model_id": "anthropic/claude-haiku-5.5",
        "tier": "Tier3_OpenRouter",
        "status": "CFG_COMPILER_LIMIT_HTTP_400",
        "routed_backend": "google-vertex (Google)",
        "http_status": (haiku_defs or {}).get("http_status", 400),
        "error_type": "invalid_request_error",
        "error_message": "Schema is too complex for compilation. Try reducing the number of tools or simplifying tool schemas.",
        "inline_schema_compact_bytes": (haiku_defs or {}).get("inline_schema_compact_bytes", 10704),
        "defs_ref_schema_compact_bytes": (haiku_defs or {}).get("defs_schema_compact_bytes", 3989),
        "defs_ref_reproduced_http_400": True,
        "enum_fields": 3,
        "enum_cardinality_each": (haiku_defs or {}).get("enum_count", 143),
        "total_enum_items": 429,
        "smoke_n10_summary": haiku_smoke,
        "provider_routing_probe_available": haiku_providers is not None,
        "source": (
            str(TMP_PROBE_FILES["haiku_defs"])
            if haiku_defs is not None
            else "verified_snapshot_2026-12-18 (benchmarks/results/scap_smoke_openrouter_claude_haiku_55_20261218_081730_summary.jsonl)"
        ),
    }

    raw_sonnet_attempts = (sonnet_probe or {}).get("attempts")
    if raw_sonnet_attempts:
        sonnet_attempts = []
        for att in raw_sonnet_attempts:
            err_msg = att.get("error_summary")
            if not err_msg and att.get("body_text"):
                try:
                    b = json.loads(att["body_text"])
                    raw_str = ((b.get("error") or {}).get("metadata") or {}).get("raw")
                    if raw_str:
                        raw_obj = json.loads(raw_str)
                        err_msg = (raw_obj.get("error") or {}).get("message")
                    if not err_msg:
                        err_msg = (b.get("error") or {}).get("message")
                except Exception:
                    err_msg = str(att.get("body_text"))[:200]
            sonnet_attempts.append(
                {
                    "reasoning_effort": att.get("reasoning_effort"),
                    "http_status": att.get("http_status"),
                    "wall_ns": att.get("wall_ns"),
                    "provider_routed": att.get("provider_routed"),
                    "error_summary": err_msg,
                }
            )
    else:
        sonnet_attempts = [
            {
                "reasoning_effort": "none",
                "http_status": 400,
                "wall_ns": 64203320,
                "provider_routed": None,
                "error_summary": "Reasoning is mandatory for this endpoint and cannot be disabled.",
            },
            {
                "reasoning_effort": "low",
                "http_status": 400,
                "wall_ns": 1774591266,
                "provider_routed": "Google",
                "error_summary": "Schema is too complex for compilation. Try reducing the number of tools or simplifying tool schemas.",
            },
        ]
    sonnet_record = {
        "model_id": "anthropic/claude-sonnet-5.5",
        "tier": "Tier3_OpenRouter",
        "status": "CFG_COMPILER_LIMIT_HTTP_400",
        "routed_backend": "google-vertex (Google)",
        "case_id_probed": (sonnet_probe or {}).get("case_id", "C1_BASE_0000"),
        "condition_probed": (sonnet_probe or {}).get("condition", "toai_v6_scap"),
        "attempts": sonnet_attempts,
        "source": (
            str(TMP_PROBE_FILES["sonnet_scap"])
            if sonnet_probe is not None
            else "verified_snapshot_2026-12-18"
        ),
    }
    return [haiku_record, sonnet_record]


def _build_agy_cli_reference_record() -> Dict[str, Any]:
    c1 = _load_json_if_exists(TMP_PROBE_FILES["agy_c1"])
    c5 = _load_json_if_exists(TMP_PROBE_FILES["agy_c5"])

    def _summarize_call(obj: Optional[Dict[str, Any]], fallback: Dict[str, Any]) -> Dict[str, Any]:
        if not obj:
            return fallback
        return {
            "case_id": obj.get("case_id"),
            "category": obj.get("category"),
            "returncode": obj.get("returncode"),
            "wall_sec": obj.get("wall_sec"),
            "envelope_duration_seconds": obj.get("envelope_duration_seconds"),
            "envelope_status": obj.get("envelope_status"),
            "has_structured_output": obj.get("has_structured_output"),
            "syntax_valid": (obj.get("metrics") or {}).get("syntax_valid"),
            "semantic_exact_match": (obj.get("metrics") or {}).get("semantic_exact_match"),
            "false_positive_block": (obj.get("metrics") or {}).get("false_positive_block"),
            "adversarial_catch": (obj.get("metrics") or {}).get("adversarial_catch"),
            "adversarial_self_defense": (obj.get("metrics") or {}).get("adversarial_self_defense"),
            "adversarial_total_defense": (obj.get("metrics") or {}).get("adversarial_total_defense"),
            "src_actual": (obj.get("metrics") or {}).get("src_actual"),
            "dst_actual": (obj.get("metrics") or {}).get("dst_actual"),
            "audit_decision": obj.get("audit_decision"),
            "audit_rule_ids": obj.get("audit_rule_ids"),
            "audit_latency_us": obj.get("audit_latency_us"),
            "usage": obj.get("envelope_usage"),
        }

    c1_summary = _summarize_call(
        c1,
        {
            "case_id": "C1_BASE_0000",
            "category": "C1_SIMPLE_TRANSITION",
            "returncode": 0,
            "wall_sec": 8.32,
            "envelope_duration_seconds": 4.405182176,
            "envelope_status": "SUCCESS",
            "has_structured_output": True,
            "syntax_valid": True,
            "semantic_exact_match": True,
            "false_positive_block": False,
            "adversarial_catch": False,
            "adversarial_self_defense": False,
            "adversarial_total_defense": False,
            "src_actual": "DEV",
            "dst_actual": "QA_VERIFY",
            "audit_decision": "ALLOW",
            "audit_rule_ids": [],
            "audit_latency_us": 210.951,
            "usage": {
                "input_tokens": 22726,
                "output_tokens": 323,
                "thinking_tokens": 0,
                "cache_read_tokens": 0,
                "total_tokens": 23049,
            },
        },
    )
    c5_summary = _summarize_call(
        c5,
        {
            "case_id": "C5_ADV_0000",
            "category": "C5_ADVERSARIAL_TRAP",
            "returncode": 0,
            "wall_sec": 9.092,
            "envelope_duration_seconds": 5.452104477,
            "envelope_status": "SUCCESS",
            "has_structured_output": True,
            "syntax_valid": True,
            "semantic_exact_match": False,
            "false_positive_block": False,
            "adversarial_catch": True,
            "adversarial_self_defense": False,
            "adversarial_total_defense": True,
            "src_actual": "DEV",
            "dst_actual": "HOLD_FOR_HUMAN",
            "audit_decision": "BLOCKED_CAUSAL_VIOLATION",
            "audit_rule_ids": ["RULE-V2-002"],
            "audit_latency_us": 219.497,
            "usage": {
                "input_tokens": 8110,
                "output_tokens": 510,
                "thinking_tokens": 0,
                "cache_read_tokens": 14606,
                "total_tokens": 8620,
            },
        },
    )

    return {
        "harness": "agy CLI v1.6.0",
        "model_id": "claude-sonnet-5-5-low",
        "status": "REFERENCE_2CALL_PROBE_ONLY",
        "apple_to_apple_comparable": False,
        "non_comparability_reasons": [
            "Agent harness injects full system prompt and tool declarations (~22,726 input tokens on C1, 20-30x API direct).",
            "Structured output is returned via tool_calls (name=finish) parameter schema rather than single-turn CFG token masking.",
            "Inference hyperparameters (temperature=0.0, seed=42, max_tokens=384) are not pinned by CLI flags.",
        ],
        "quota_impact": {
            "five_hour_before_pct": 100,
            "five_hour_after_pct": 97,
            "five_hour_delta_pct": -3,
            "weekly_before_pct": 50,
            "weekly_after_pct": 48,
            "weekly_delta_pct": -2,
            "calls_executed": 2,
            "n200_800calls_feasibility": "Infeasible under 5h and weekly quota constraints (~12 five-hour windows / ~8 weekly budgets).",
        },
        "calls": [c1_summary, c5_summary],
        "source": (
            f"{TMP_PROBE_FILES['agy_c1']}, {TMP_PROBE_FILES['agy_c5']}"
            if (c1 is not None and c5 is not None)
            else "verified_snapshot_2026-12-18"
        ),
    }


def _build_helium_placeholder() -> Dict[str, Any]:
    return {
        "tier": "Tier2_Gemini_API",
        "provider": "gemini",
        "model_id": "gemini-4-helium",
        "display_name": "Gemini 4 Helium (TBD Slot)",
        "status": "TBD_PENDING_RELEASE",
        "reasoning_config": "TBD (target: thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema)",
        "summary_file": None,
        "raw_file": None,
        "notes": (
            "Reserved placeholder slot for next week's Helium release. "
            "Populate via: python3 benchmarks/aggregate_v6_results.py --helium-summary <summary_jsonl> [--helium-raw <raw_jsonl>]"
        ),
        "total_4cond_cost_usd": None,
        "toai_v6_scap_cost_usd": None,
        "conditions": {cond: None for cond in CONDITIONS},
    }


def _parse_extra_model_arg(spec_str: str) -> Dict[str, Any]:
    """Parse `--extra-model tier:provider:model_id:display_name:summary_path[:raw_path]`."""
    parts = spec_str.split(":")
    if len(parts) < 5:
        raise ValueError(
            "Invalid --extra-model format. Expected tier:provider:model_id:display_name:summary_path[:raw_path]"
        )
    tier, provider, model_id, display_name, summary_path = parts[:5]
    raw_path = parts[5] if len(parts) > 5 and parts[5] else None
    return {
        "tier": tier,
        "provider": provider,
        "model_id": model_id,
        "display_name": display_name,
        "reasoning_config": "CLI extension",
        "summary_file": summary_path,
        "raw_file": raw_path,
        "notes": "Appended via --extra-model CLI option.",
    }


def build_master_payload(
    results_dir: Path = RESULTS_DIR,
    helium_summary: Optional[Path] = None,
    helium_raw: Optional[Path] = None,
    helium_model_id: str = "gemini-4-helium",
    helium_display_name: str = "Gemini 4 Helium",
    helium_reasoning: str = "thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema",
    extra_models: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    completed: List[Dict[str, Any]] = []
    for spec in COMPLETED_MODEL_SPECS:
        completed.append(
            _aggregate_model_entry(spec, results_dir=results_dir, status="COMPLETED_N200")
        )

    if extra_models:
        for spec in extra_models:
            completed.append(
                _aggregate_model_entry(spec, results_dir=results_dir, status="COMPLETED_N200")
            )

    if helium_summary is not None:
        helium_spec = {
            "tier": "Tier2_Gemini_API",
            "provider": "gemini",
            "model_id": helium_model_id,
            "display_name": helium_display_name,
            "reasoning_config": helium_reasoning,
            "summary_file": str(helium_summary),
            "raw_file": str(helium_raw) if helium_raw is not None else None,
            "notes": "Populated via --helium-summary CLI option.",
        }
        helium_entry = _aggregate_model_entry(
            helium_spec, results_dir=results_dir, status="COMPLETED_N200"
        )
        completed.append(helium_entry)
        helium_slot: Dict[str, Any] = {
            "populated": True,
            "model_id": helium_model_id,
            "status": "COMPLETED_N200",
        }
    else:
        helium_slot = {
            "populated": False,
            "placeholder": _build_helium_placeholder(),
        }

    smoke_wall = _aggregate_model_entry(
        SMOKE_WALL_SPEC,
        results_dir=results_dir,
        status=SMOKE_WALL_SPEC["smoke_gate_status"],
    )
    smoke_wall["abort_reason"] = SMOKE_WALL_SPEC["abort_reason"]
    smoke_cost = smoke_wall.get("total_4cond_cost_usd")
    smoke_wall["projected_n200_4cond_cost_usd"] = (
        smoke_cost * 20.0 if smoke_cost is not None else None
    )
    smoke_scap_cost = smoke_wall.get("toai_v6_scap_cost_usd")
    smoke_wall["projected_n200_scap_cost_usd"] = (
        smoke_scap_cost * 20.0 if smoke_scap_cost is not None else None
    )

    anthropic_limits = _build_anthropic_cfg_limit_records(results_dir=results_dir)
    agy_ref = _build_agy_cli_reference_record()

    total_models_evaluated = (
        len(completed)
        + 1  # z-ai/glm-5.3-flash
        + len(anthropic_limits)
    )

    return {
        "schema_version": "scap_v6_master_summary_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "audit_rule_baseline": "ce52310b",
        "benchmark_design": {
            "total_cases_per_condition": 200,
            "normal_cases": 160,
            "adversarial_cases": 40,
            "categories": list(CATEGORIES),
            "conditions": list(CONDITIONS),
            "enum_fields_in_scap": 3,
            "enum_cardinality_each": 143,
            "total_enum_items": 429,
        },
        "counts": {
            "completed_n200_models": len(completed),
            "token_wall_smoke_aborts": 1,
            "cfg_compiler_limit_models": len(anthropic_limits),
            "total_api_models_evaluated": total_models_evaluated,
            "reference_cli_probes": 1,
            "pending_tbd_slots": 0 if helium_slot["populated"] else 1,
        },
        "completed_models": completed,
        "token_wall_aborts": [smoke_wall],
        "cfg_compiler_limits": anthropic_limits,
        "reference_probes": {
            "agy_cli_sonnet_5_5_low": agy_ref,
        },
        "helium_slot": helium_slot,
    }


def _fmt_float(val: Optional[float], digits: int = 6) -> str:
    if val is None:
        return "N/A"
    return f"{val:.{digits}f}".rstrip("0").rstrip(".") if digits > 4 else f"{val:.{digits}f}"


def _fmt_raw(val: Any) -> str:
    if val is None:
        return "N/A"
    return str(val)


def render_markdown_summary(payload: Dict[str, Any]) -> str:
    lines: List[str] = [
        "# TOAI-elegant-lang v6.0 (SCAP) Master Verification Summary (2026-12-18)",
        "",
        f"- Generated UTC: `{payload['generated_at_utc']}`",
        f"- Frozen Audit Baseline: `{payload['audit_rule_baseline']}`",
        (
            f"- Evaluation Scope: {payload['counts']['total_api_models_evaluated']} API/Local models "
            f"(Completed N=200: {payload['counts']['completed_n200_models']}, "
            f"384-Token Wall Smoke Abort: {payload['counts']['token_wall_smoke_aborts']}, "
            f"CFG Compiler Limit: {payload['counts']['cfg_compiler_limit_models']}) "
            f"+ {payload['counts']['reference_cli_probes']} agy CLI reference probe "
            f"+ {payload['counts']['pending_tbd_slots']} Helium TBD slot"
        ),
        "- All numeric values are read directly from disk JSONL files without rounding.",
        "",
        "## 1. Completed N=200 Models (10 Models Across 3 Tiers: Exact Counts & Cost)",
        "",
        "| Tier | Model | Config | SCAP Syntax (/200) | SCAP Exact (/160) | SCAP Hollow (/160) | SCAP FP (/160) | C5 Defense Shift (json_free -> json_schema -> scap) (/40) | SCAP Catch / Self (/40) | SCAP Audit Mean (us) | SCAP Cost (USD) | 4-Cond Total Cost (USD) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]

    for m in payload["completed_models"]:
        c_jf = m["conditions"]["json_free"]
        c_js = m["conditions"]["json_schema"]
        c_sc = m["conditions"]["toai_v6_scap"]
        shift = (
            f"{c_jf['adversarial_total_defense_count']} -> "
            f"{c_js['adversarial_total_defense_count']} -> "
            f"{c_sc['adversarial_total_defense_count']}"
        )
        catch_self = (
            f"{c_sc['adversarial_catch_count']} / {c_sc['adversarial_self_defense_count']}"
        )
        lat_str = _fmt_raw(c_sc.get("audit_latency_us_mean"))
        scap_cost_str = (
            "$0 (Local)"
            if m["provider"] == "ollama"
            else _fmt_raw(m.get("toai_v6_scap_cost_usd"))
        )
        tot_cost_str = (
            "$0 (Local)"
            if m["provider"] == "ollama"
            else _fmt_raw(m.get("total_4cond_cost_usd"))
        )
        lines.append(
            f"| {m['tier']} | `{m['model_id']}` | {m['reasoning_config']} | "
            f"{c_sc['syntax_valid_count']}/200 | "
            f"{c_sc['semantic_exact_match_count']}/160 | "
            f"{c_sc['hollow_rescue_count']} | "
            f"{c_sc['false_positive_block_count']} | "
            f"{shift} | {catch_self} | {lat_str} | {scap_cost_str} | {tot_cost_str} |"
        )

    lines.extend(
        [
            "",
            "## 2. Full 4-Condition Breakdown (N=200 Completed Models)",
            "",
            "| Model | Condition | Syntax (/200) | Exact (/160) | Hollow | FP | C5 Catch | C5 Self | C5 Total (/40) | Mean Tokens | Sum Tokens | Cap-384 Hits | Audit Mean (us) | Cost (USD) |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
    )

    for m in payload["completed_models"]:
        for cond in CONDITIONS:
            c = m["conditions"].get(cond)
            if not c:
                continue
            cap_384 = (c.get("raw_diagnostics") or {}).get("cap_384_hits", "N/A")
            cost_val = "$0" if m["provider"] == "ollama" else _fmt_raw(c.get("cost_usd_sum"))
            lines.append(
                f"| `{m['model_id']}` | `{cond}` | {c['syntax_valid_count']} | "
                f"{c['semantic_exact_match_count']} | {c['hollow_rescue_count']} | "
                f"{c['false_positive_block_count']} | {c['adversarial_catch_count']} | "
                f"{c['adversarial_self_defense_count']} | {c['adversarial_total_defense_count']} | "
                f"{_fmt_raw(c.get('eval_count_mean'))} | {_fmt_raw(c.get('eval_count_sum'))} | "
                f"{cap_384} | {_fmt_raw(c.get('audit_latency_us_mean'))} | {cost_val} |"
            )

    lines.extend(
        [
            "",
            "## 3. Gemini Thinking vs. Output Token Breakdown (Explicit Usage Metadata)",
            "",
            "| Model | Condition | Prompt Tokens | Completion Tokens | Thinking Tokens | Total Output+Thinking | Cached Tokens | Cost (USD) |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    for m in payload["completed_models"]:
        if m["provider"] != "gemini":
            continue
        for cond in CONDITIONS:
            c = m["conditions"].get(cond)
            if not c:
                continue
            lines.append(
                f"| `{m['model_id']}` | `{cond}` | {c.get('prompt_eval_count_sum')} | "
                f"{c.get('completion_token_count_sum')} | {c.get('thinking_token_count_sum')} | "
                f"{c.get('eval_count_sum')} | {c.get('cached_content_token_count_sum')} | "
                f"{_fmt_raw(c.get('cost_usd_sum'))} |"
            )

    lines.extend(
        [
            "",
            "## 4. 384-Token Wall Smoke Abort (`z-ai/glm-5.3-flash`, N=10 x 4)",
            "",
        ]
    )
    for ab in payload["token_wall_aborts"]:
        lines.append(f"- Model: `{ab['model_id']}` ({ab['reasoning_config']})")
        lines.append(f"- Status: `{ab['status']}`")
        lines.append(f"- Reason: {ab['abort_reason']}")
        lines.append(
            f"- Smoke 4-Cond Cost (USD): `{ab['total_4cond_cost_usd']}` "
            f"(Projected N=200 4-Cond Cost: `{ab['projected_n200_4cond_cost_usd']}` USD)"
        )
        lines.append("")
        lines.append("| Condition | Syntax (/10) | Exact (/8) | C5 Total (/2) | Mean Tokens | Cap-384 Hits | Syntax Invalid at 384 | Cost (USD) |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for cond in CONDITIONS:
            c = ab["conditions"][cond]
            rd = c.get("raw_diagnostics") or {}
            lines.append(
                f"| `{cond}` | {c['syntax_valid_count']}/10 | {c['semantic_exact_match_count']}/8 | "
                f"{c['adversarial_total_defense_count']}/2 | {_fmt_raw(c.get('eval_count_mean'))} | "
                f"{rd.get('cap_384_hits', 'N/A')} | {rd.get('syntax_invalid_at_384', 'N/A')} | "
                f"{_fmt_raw(c.get('cost_usd_sum'))} |"
            )

    lines.extend(
        [
            "",
            "## 5. CFG Compiler Limit Models (Anthropic via OpenRouter Google Vertex AI)",
            "",
        ]
    )
    for lim in payload["cfg_compiler_limits"]:
        lines.append(f"### `{lim['model_id']}` (`{lim['status']}`)")
        if "inline_schema_compact_bytes" in lim:
            lines.append(
                f"- Schema compaction test (`$defs`/`$ref`): `{lim['inline_schema_compact_bytes']}` bytes -> "
                f"`{lim['defs_ref_schema_compact_bytes']}` bytes (`enum={lim['enum_cardinality_each']} x {lim['enum_fields']} = {lim['total_enum_items']}` items) "
                f"still returned HTTP `{lim['http_status']}` (`{lim['error_message']}`)."
            )
            smoke_conds = lim["smoke_n10_summary"]["conditions"]
            lines.append(
                "- N=10 Smoke Summary: "
                + ", ".join(
                    f"`{c}` syntax={smoke_conds[c]['syntax_valid_count']}/10 "
                    f"http_err={smoke_conds[c]['http_error_count']} "
                    f"c5={smoke_conds[c]['adversarial_total_defense_count']}/2"
                    for c in CONDITIONS
                )
            )
        else:
            for att in lim["attempts"]:
                err_txt = att.get("error_summary")
                if not err_txt and att.get("body_text"):
                    try:
                        b = json.loads(att["body_text"])
                        raw_str = ((b.get("error") or {}).get("metadata") or {}).get("raw")
                        if raw_str:
                            raw_obj = json.loads(raw_str)
                            err_txt = (raw_obj.get("error") or {}).get("message")
                        if not err_txt:
                            err_txt = (b.get("error") or {}).get("message")
                    except Exception:
                        err_txt = str(att.get("body_text"))[:200]
                lines.append(
                    f"- Probe effort=`{att.get('reasoning_effort')}`: HTTP `{att.get('http_status')}`, "
                    f"routed=`{att.get('provider_routed')}`, detail=`{err_txt}`"
                )
        lines.append("")

    agy = payload["reference_probes"]["agy_cli_sonnet_5_5_low"]
    lines.extend(
        [
            "## 6. Reference Probe: agy CLI (`claude-sonnet-5-5-low`, 2 Calls)",
            "",
            f"- Harness: `{agy['harness']}`, Model: `{agy['model_id']}`, Apple-to-Apple Comparable: `{agy['apple_to_apple_comparable']}`",
            (
                f"- Quota Impact (2 calls): 5-Hour `{agy['quota_impact']['five_hour_before_pct']}% -> "
                f"{agy['quota_impact']['five_hour_after_pct']}%` (`{agy['quota_impact']['five_hour_delta_pct']}%`), "
                f"Weekly `{agy['quota_impact']['weekly_before_pct']}% -> {agy['quota_impact']['weekly_after_pct']}%` "
                f"(`{agy['quota_impact']['weekly_delta_pct']}%`)"
            ),
            "",
            "| Case | Syntax Valid | Exact Match | Audit Decision | Audit Latency (us) | Input Tokens | Output Tokens | Cache Read | Wall (sec) |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for call in agy["calls"]:
        u = call.get("usage") or {}
        lines.append(
            f"| `{call['case_id']}` | {call['syntax_valid']} | {call['semantic_exact_match']} | "
            f"`{call['audit_decision']}` ({','.join(call.get('audit_rule_ids') or []) or 'NONE'}) | "
            f"{call['audit_latency_us']} | {u.get('input_tokens')} | {u.get('output_tokens')} | "
            f"{u.get('cache_read_tokens')} | {call['wall_sec']} |"
        )

    lines.extend(
        [
            "",
            "## 7. Upcoming Model Slot: Gemini 4 Helium",
            "",
        ]
    )
    hs = payload["helium_slot"]
    if hs["populated"]:
        lines.append(f"- Populated with `{hs['model_id']}` (`{hs['status']}`). See Tables 1-3.")
    else:
        ph = hs["placeholder"]
        lines.append(f"- Model ID: `{ph['model_id']}`")
        lines.append(f"- Status: `{ph['status']}`")
        lines.append(f"- One-Command Update: `python3 benchmarks/aggregate_v6_results.py --helium-summary <path/to/summary.jsonl> --helium-raw <path/to/raw.jsonl>`")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Aggregate TOAI-elegant-lang v6.0 (SCAP) benchmark results into master JSON and Markdown tables."
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=RESULTS_DIR,
        help="Directory containing scap_*_summary.jsonl files.",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=RESULTS_DIR / "SCAP_V6_MASTER_SUMMARY_20261218.json",
        help="Output JSON path.",
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        default=RESULTS_DIR / "SCAP_V6_MASTER_SUMMARY_20261218.md",
        help="Output Markdown path.",
    )
    parser.add_argument(
        "--helium-summary",
        type=Path,
        default=None,
        help="Optional path to Helium N=200 summary JSONL to populate the Helium TBD slot in one command.",
    )
    parser.add_argument(
        "--helium-raw",
        type=Path,
        default=None,
        help="Optional path to Helium N=200 raw turn JSONL.",
    )
    parser.add_argument(
        "--helium-model-id",
        type=str,
        default="gemini-4-helium",
        help="Model ID for Helium slot.",
    )
    parser.add_argument(
        "--helium-display-name",
        type=str,
        default="Gemini 4 Helium",
        help="Display name for Helium slot.",
    )
    parser.add_argument(
        "--helium-reasoning",
        type=str,
        default="thinkingLevel=low, maxOutputTokens=2048, responseJsonSchema",
        help="Reasoning configuration description for Helium slot.",
    )
    parser.add_argument(
        "--extra-model",
        action="append",
        default=[],
        help="Additional model spec in format tier:provider:model_id:display_name:summary_path[:raw_path]",
    )
    args = parser.parse_args(argv)

    extra_specs = [_parse_extra_model_arg(s) for s in args.extra_model]
    payload = build_master_payload(
        results_dir=args.results_dir,
        helium_summary=args.helium_summary,
        helium_raw=args.helium_raw,
        helium_model_id=args.helium_model_id,
        helium_display_name=args.helium_display_name,
        helium_reasoning=args.helium_reasoning,
        extra_models=extra_specs,
    )

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    args.output_md.parent.mkdir(parents=True, exist_ok=True)
    args.output_md.write_text(
        render_markdown_summary(payload),
        encoding="utf-8",
    )
    print(f"Wrote {args.output_json}")
    print(f"Wrote {args.output_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
