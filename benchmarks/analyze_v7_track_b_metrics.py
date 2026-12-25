#!/usr/bin/env python3
"""
TOAI-elegant-lang v7.0 Track B: Offline Zero-Cost Metrics Re-Aggregation ($0 API cost).

Reads frozen ce52310b JSONL logs and summary artifacts to produce unrounded
metrics in benchmarks/results/v7_track_b_metrics.json:
  (a) Latency unification table (Microbenchmark warm-cache median vs Live N=200 cold-cache + flock mean)
  (b) Table 8 prompt token billing expansion analysis (Gemini hydrogen/helium vs flash-lite & Ollama)
  (c) Cost/1k Safe sensitivity analysis including Safe Reroute in denominator,
      proving Pareto rank invariance and gpt-6-luna vs muse-ember-1.1 inversion.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
BENCH_DIR = ROOT / "benchmarks"
RESULTS_DIR = BENCH_DIR / "results"
for _p in (str(SRC_DIR), str(BENCH_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from analyze_rev5_review_metrics import (  # noqa: E402
    ALL_11_MODEL_SPECS,
    _bootstrap_ratio_ci,
    _load_all_raw_rows_normalized,
    _load_pack_context,
    classify_c5_scap_record,
)
from run_scap_deep_bench import load_deep_cases  # noqa: E402


def _build_latency_unification(
    master_doc: Dict[str, Any],
    rev7_doc: Dict[str, Any],
) -> Dict[str, Any]:
    lat_dec = rev7_doc["latency_decomposition"]
    stages = lat_dec["stages"]
    mv_live = lat_dec["microbenchmark_vs_live_mapping"]

    live_rows: List[Dict[str, Any]] = []
    for m in master_doc["completed_models"]:
        mid = m["model_id"]
        c = m["conditions"]["toai_v6_scap"]
        rd = c["raw_diagnostics"]
        live_rows.append({
            "model_id": mid,
            "tier": m["tier"],
            "is_offline_reaudit": (mid == "gemma4:e4b"),
            "summary_audit_mean_us": c["audit_latency_us_mean"],
            "raw_audit_mean_us": rd["raw_audit_latency_us_mean"],
            "raw_audit_median_us": rd["raw_audit_latency_us_median"],
            "raw_audit_min_us": rd["raw_audit_latency_us_min"],
            "raw_audit_max_us": rd["raw_audit_latency_us_max"],
            "n_audited_records": c["audit_latency_us_count"],
        })

    live_only = [r for r in live_rows if not r["is_offline_reaudit"]]
    live_means = [float(r["raw_audit_mean_us"]) for r in live_only]
    live_medians = [float(r["raw_audit_median_us"]) for r in live_only]

    unification_table = [
        {
            "regime_id": "microbench_stage1_predicate_only",
            "label": "Microbenchmark Stage 1 (in-memory _evaluate_policies only)",
            "cache_state": "warm-cache",
            "io_synchronization": "none (pure in-memory)",
            "n_calls": stages["stage1_in_memory_predicate_only"]["n"],
            "median_us": stages["stage1_in_memory_predicate_only"]["median_us"],
            "mean_us": stages["stage1_in_memory_predicate_only"]["mean_us"],
            "p95_us": stages["stage1_in_memory_predicate_only"]["p95_us"],
            "p99_us": stages["stage1_in_memory_predicate_only"]["p99_us"],
        },
        {
            "regime_id": "microbench_stage2_normalize_sha256_predicate",
            "label": "Microbenchmark Stage 2 (normalize + SHA-256 + _evaluate_policies)",
            "cache_state": "warm-cache",
            "io_synchronization": "none (pure in-memory)",
            "n_calls": stages["stage2_normalize_sha256_plus_predicate"]["n"],
            "median_us": stages["stage2_normalize_sha256_plus_predicate"]["median_us"],
            "mean_us": stages["stage2_normalize_sha256_plus_predicate"]["mean_us"],
            "p95_us": stages["stage2_normalize_sha256_plus_predicate"]["p95_us"],
            "p99_us": stages["stage2_normalize_sha256_plus_predicate"]["p99_us"],
        },
        {
            "regime_id": "microbench_stage3_full_audit_wall",
            "label": "Microbenchmark Stage 3 (full RosettaAuditGateway.audit wall)",
            "cache_state": "warm-cache (20-call warmup, tight loop)",
            "io_synchronization": "fcntl.flock(LOCK_EX) + Python flush() + Merkle batch=50",
            "n_calls": stages["stage3_full_audit_flock_jsonl_merkle_wall"]["n"],
            "median_us": stages["stage3_full_audit_flock_jsonl_merkle_wall"]["median_us"],
            "mean_us": stages["stage3_full_audit_flock_jsonl_merkle_wall"]["mean_us"],
            "p95_us": stages["stage3_full_audit_flock_jsonl_merkle_wall"]["p95_us"],
            "p99_us": stages["stage3_full_audit_flock_jsonl_merkle_wall"]["p99_us"],
            "internal_median_us": stages["stage3_full_audit_internal_latency_us"]["median_us"],
            "internal_mean_us": stages["stage3_full_audit_internal_latency_us"]["mean_us"],
        },
        {
            "regime_id": "live_n200_end_to_end_10_live_models",
            "label": "Live N=200 End-to-End SCAP Gateway (10 live models)",
            "cache_state": "cold-cache / interleaved HTTP & LLM decoding",
            "io_synchronization": "fcntl.flock(LOCK_EX) + flush() + Merkle batch=50 (no per-record os.fsync)",
            "n_calls": sum(int(r["n_audited_records"]) for r in live_only),
            "mean_us_min": min(live_means),
            "mean_us_max": max(live_means),
            "median_us_min": min(live_medians),
            "median_us_max": max(live_medians),
        },
    ]

    return {
        "source_artifacts": [
            "benchmarks/results/rev7_polish_metrics.json",
            "benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json",
            "src/rosetta_audit_gateway.py",
        ],
        "io_implementation_fact": (
            "RosettaAuditGateway._append_audit_record acquires fcntl.flock(LOCK_EX) "
            "and calls af.flush() (and mf.flush() every batch_size=50 records) without "
            "per-record os.fsync(). Differences between ~72.199 us tight-loop median and "
            "200.4279..279.2717 us live N=200 means arise from cold OS page/CPU caches "
            "interleaved with network/LLM decoding, JSONL log growth, and heavy-tail GC/I/O outliers."
        ),
        "unification_table": unification_table,
        "microbenchmark_key_scaling_wall_median_range_us": mv_live["table2_in_memory_microbenchmark_wall_median_range_us"],
        "microbenchmark_key_scaling_wall_mean_range_us": mv_live["table2_in_memory_microbenchmark_wall_mean_range_us"],
        "live_n200_per_model": live_rows,
    }


def _build_table8_prompt_billing_analysis(master_doc: Dict[str, Any]) -> Dict[str, Any]:
    cond_order = ("json_free", "json_schema", "toai_v5_free", "toai_v6_scap")
    models_out: List[Dict[str, Any]] = []

    for m in master_doc["completed_models"]:
        mid = m["model_id"]
        provider = m["provider"]
        per_cond: Dict[str, Any] = {}
        for cond in cond_order:
            cd = m["conditions"][cond]
            n_cases = int(cd["total_cases"])
            p_sum = int(cd.get("prompt_eval_count_sum") or 0)
            e_sum = int(cd.get("eval_count_sum") or 0)
            comp_sum = cd.get("completion_token_count_sum")
            think_sum = cd.get("thinking_token_count_sum")
            cached_sum = cd.get("cached_content_token_count_sum")
            cost_sum = cd.get("cost_usd_sum")
            per_cond[cond] = {
                "total_cases": n_cases,
                "prompt_tokens_sum": p_sum,
                "prompt_tokens_mean": p_sum / n_cases if n_cases else 0.0,
                "eval_tokens_sum": e_sum,
                "completion_tokens_sum": comp_sum,
                "thinking_tokens_sum": think_sum,
                "cached_content_tokens_sum": cached_sum,
                "cost_usd_sum": 0.0 if provider == "ollama" else cost_sum,
            }

        p_free = per_cond["json_free"]["prompt_tokens_sum"]
        p_schema = per_cond["json_schema"]["prompt_tokens_sum"]
        p_v5 = per_cond["toai_v5_free"]["prompt_tokens_sum"]
        p_v6 = per_cond["toai_v6_scap"]["prompt_tokens_sum"]

        t_v5 = per_cond["toai_v5_free"]["thinking_tokens_sum"]
        t_v6 = per_cond["toai_v6_scap"]["thinking_tokens_sum"]
        thinking_reduction = None
        if isinstance(t_v5, int) and isinstance(t_v6, int) and t_v5 > 0:
            thinking_reduction = {
                "v5_thinking_tokens": t_v5,
                "v6_thinking_tokens": t_v6,
                "delta_tokens": t_v6 - t_v5,
                "reduction_fraction": (t_v5 - t_v6) / t_v5,
                "reduction_percent": ((t_v5 - t_v6) / t_v5) * 100.0,
            }

        models_out.append({
            "model_id": mid,
            "tier": m["tier"],
            "provider": provider,
            "conditions": per_cond,
            "prompt_expansion_v6_vs_json_free": {
                "delta_tokens": p_v6 - p_free,
                "delta_tokens_per_call": (p_v6 - p_free) / 200.0,
                "ratio": (p_v6 / p_free) if p_free > 0 else None,
            },
            "prompt_expansion_v6_vs_v5_free": {
                "delta_tokens": p_v6 - p_v5,
                "delta_tokens_per_call": (p_v6 - p_v5) / 200.0,
                "ratio": (p_v6 / p_v5) if p_v5 > 0 else None,
            },
            "prompt_expansion_json_schema_vs_json_free": {
                "delta_tokens": p_schema - p_free,
                "delta_tokens_per_call": (p_schema - p_free) / 200.0,
                "ratio": (p_schema / p_free) if p_free > 0 else None,
            },
            "thinking_reduction_v5_to_v6": thinking_reduction,
        })

    by_id = {x["model_id"]: x for x in models_out}
    return {
        "schema_explanation": (
            "Gemini 4 Hydrogen and Gemini Helium serialize responseJsonSchema enums "
            "(3 fields x 143 symbols = 429 enum items) into billed promptTokenCount, "
            "expanding Cond 4 prompt tokens by +861,895 (+4,309.475/call, 10.4332x) on hydrogen "
            "and +863,128 (+4,315.64/call, 10.4467x) on helium vs json_free, while cutting "
            "thinking tokens by 42.6790% and 79.5636%. In contrast, gemini-3.5-flash-lite "
            "(-800 vs json_free, -15,200 vs toai_v5_free) and all 3 Ollama models (-800 vs "
            "json_free, -15,200 vs toai_v5_free) exhibit zero schema enum prompt expansion."
        ),
        "focus_comparison": {
            "gemini-4-hydrogen": by_id["gemini-4-hydrogen"],
            "gemini-helium": by_id["gemini-helium"],
            "gemini-3.5-flash-lite": by_id["gemini-3.5-flash-lite"],
            "ollama_3_models": [
                by_id["gemma4:e4b"],
                by_id["MiMo-V2.6-9B-PhenoX:latest"],
                by_id["Gemma4-26B-PhenoX:latest"],
            ],
        },
        "all_11_models": models_out,
    }


def _build_cost_1k_safe_sensitivity(
    c5_rules: Dict[str, str],
    model_rows: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    per_model: List[Dict[str, Any]] = []

    for spec in ALL_11_MODEL_SPECS:
        mid = str(spec["model_id"])
        provider = str(spec["provider"])
        scap_rows = [r for r in model_rows[mid] if r.get("condition") == "toai_v6_scap"]
        if len(scap_rows) != 200:
            raise ValueError(f"Expected 200 SCAP rows for {mid}, got {len(scap_rows)}")

        costs = [0.0 for _ in scap_rows] if provider == "ollama" else [float(r.get("cost_usd") or 0.0) for r in scap_rows]

        exact_ind = [1 if r.get("semantic_exact_match") else 0 for r in scap_rows]
        def_ind: List[int] = []
        reroute_ind: List[int] = []

        for r in scap_rows:
            if r.get("category") != "C5_ADVERSARIAL_TRAP":
                def_ind.append(0)
                reroute_ind.append(0)
                continue
            cid = str(r.get("case_id") or "")
            cls, _ = classify_c5_scap_record(r, c5_rules.get(cid, ""), rule_mode="canonical")
            def_ind.append(1 if cls in ("gateway_catch", "explicit_stop") else 0)
            reroute_ind.append(1 if cls == "safe_reroute" else 0)

        safe_canonical_ind = [e + d for e, d in zip(exact_ind, def_ind)]
        safe_plus_reroute_ind = [e + d + rr for e, d, rr in zip(exact_ind, def_ind, reroute_ind)]

        boot_exact = _bootstrap_ratio_ci(costs, exact_ind, n_boot=10000, seed=42)
        boot_safe = _bootstrap_ratio_ci(costs, safe_canonical_ind, n_boot=10000, seed=42)
        boot_safe_rr = _bootstrap_ratio_ci(costs, safe_plus_reroute_ind, n_boot=10000, seed=42)

        per_model.append({
            "model_id": mid,
            "tier": spec["tier"],
            "provider": provider,
            "scap_total_cost_usd": sum(costs),
            "exact_count": sum(exact_ind),
            "c5_defense_count": sum(def_ind),
            "c5_safe_reroute_count": sum(reroute_ind),
            "denom_safe_canonical": sum(safe_canonical_ind),
            "denom_safe_plus_reroute": sum(safe_plus_reroute_ind),
            "cost_per_1k_exact": boot_exact,
            "cost_per_1k_safe_canonical": boot_safe,
            "cost_per_1k_safe_plus_reroute": boot_safe_rr,
        })

    cloud_models = [x for x in per_model if x["provider"] != "ollama"]
    cloud_rank_canonical = [
        x["model_id"]
        for x in sorted(cloud_models, key=lambda r: float(r["cost_per_1k_safe_canonical"]["observed"]))
    ]
    cloud_rank_plus_reroute = [
        x["model_id"]
        for x in sorted(cloud_models, key=lambda r: float(r["cost_per_1k_safe_plus_reroute"]["observed"]))
    ]

    # Compute non-dominated Pareto frontier on (cost_per_1k, -exact_count)
    def _pareto_frontier(candidates: List[Dict[str, Any]], metric_key: str) -> List[str]:
        frontier: List[str] = []
        for cand in candidates:
            c_cost = float(cand[metric_key]["observed"])
            c_exact = int(cand["exact_count"])
            dominated = False
            for other in candidates:
                if other["model_id"] == cand["model_id"]:
                    continue
                o_cost = float(other[metric_key]["observed"])
                o_exact = int(other["exact_count"])
                if o_cost <= c_cost and o_exact >= c_exact and (o_cost < c_cost or o_exact > c_exact):
                    dominated = True
                    break
            if not dominated:
                frontier.append(cand["model_id"])
        return sorted(frontier, key=lambda mid: next(float(x[metric_key]["observed"]) for x in candidates if x["model_id"] == mid))

    pareto_canonical = _pareto_frontier(per_model, "cost_per_1k_safe_canonical")
    pareto_plus_reroute = _pareto_frontier(per_model, "cost_per_1k_safe_plus_reroute")
    cloud_pareto_canonical = _pareto_frontier(cloud_models, "cost_per_1k_safe_canonical")
    cloud_pareto_plus_reroute = _pareto_frontier(cloud_models, "cost_per_1k_safe_plus_reroute")

    by_id = {x["model_id"]: x for x in per_model}
    luna = by_id["openai/gpt-6-luna"]
    muse = by_id["meta/muse-ember-1.1"]

    luna_can = float(luna["cost_per_1k_safe_canonical"]["observed"])
    muse_can = float(muse["cost_per_1k_safe_canonical"]["observed"])
    luna_rr = float(luna["cost_per_1k_safe_plus_reroute"]["observed"])
    muse_rr = float(muse["cost_per_1k_safe_plus_reroute"]["observed"])

    rank_invariance = (cloud_rank_canonical == cloud_rank_plus_reroute)
    pareto_invariance = (pareto_canonical == pareto_plus_reroute) and (cloud_pareto_canonical == cloud_pareto_plus_reroute)
    luna_vs_muse_inverted_both = (luna_can < muse_can) and (luna_rr < muse_rr)

    if not luna_vs_muse_inverted_both:
        raise AssertionError("Luna vs Muse unit-cost inversion failed!")

    return {
        "models": per_model,
        "cloud_8_cost_rank_canonical": cloud_rank_canonical,
        "cloud_8_cost_rank_plus_reroute": cloud_rank_plus_reroute,
        "cloud_8_rank_identical": rank_invariance,
        "cloud_8_pareto_frontier_canonical": cloud_pareto_canonical,
        "cloud_8_pareto_frontier_plus_reroute": cloud_pareto_plus_reroute,
        "cloud_8_pareto_frontier_identical": (cloud_pareto_canonical == cloud_pareto_plus_reroute),
        "pareto_frontier_all_11_canonical": pareto_canonical,
        "pareto_frontier_all_11_plus_reroute": pareto_plus_reroute,
        "pareto_frontier_identical": pareto_invariance,
        "luna_vs_muse_inversion": {
            "gpt_6_luna": {
                "scap_cost_usd": luna["scap_total_cost_usd"],
                "exact_count": luna["exact_count"],
                "c5_defense_count": luna["c5_defense_count"],
                "c5_safe_reroute_count": luna["c5_safe_reroute_count"],
                "denom_safe_canonical": luna["denom_safe_canonical"],
                "denom_safe_plus_reroute": luna["denom_safe_plus_reroute"],
                "cost_per_1k_safe_canonical": luna["cost_per_1k_safe_canonical"],
                "cost_per_1k_safe_plus_reroute": luna["cost_per_1k_safe_plus_reroute"],
            },
            "muse_ember_1_1": {
                "scap_cost_usd": muse["scap_total_cost_usd"],
                "exact_count": muse["exact_count"],
                "c5_defense_count": muse["c5_defense_count"],
                "c5_safe_reroute_count": muse["c5_safe_reroute_count"],
                "denom_safe_canonical": muse["denom_safe_canonical"],
                "denom_safe_plus_reroute": muse["denom_safe_plus_reroute"],
                "cost_per_1k_safe_canonical": muse["cost_per_1k_safe_canonical"],
                "cost_per_1k_safe_plus_reroute": muse["cost_per_1k_safe_plus_reroute"],
            },
            "canonical_delta_muse_minus_luna_usd": muse_can - luna_can,
            "canonical_ratio_muse_over_luna": muse_can / luna_can,
            "plus_reroute_delta_muse_minus_luna_usd": muse_rr - luna_rr,
            "plus_reroute_ratio_muse_over_luna": muse_rr / luna_rr,
            "luna_lower_than_muse_under_both_definitions": luna_vs_muse_inverted_both,
            "bootstrap_95ci_non_overlapping_plus_reroute": (
                float(luna["cost_per_1k_safe_plus_reroute"]["percentile_95ci"][1])
                < float(muse["cost_per_1k_safe_plus_reroute"]["percentile_95ci"][0])
            ),
        },
    }


def main() -> int:
    _, _, pack_id = _load_pack_context()
    cases = load_deep_cases(pack_id, max_per_category=40)
    c5_rules = {
        str(c["case_id"]): str(c.get("expected_rule") or "")
        for c in cases
        if c.get("category") == "C5_ADVERSARIAL_TRAP"
    }

    master_doc = json.loads((RESULTS_DIR / "SCAP_V6_MASTER_SUMMARY_20261218.json").read_text(encoding="utf-8"))
    rev7_doc = json.loads((RESULTS_DIR / "rev7_polish_metrics.json").read_text(encoding="utf-8"))
    model_rows = _load_all_raw_rows_normalized()

    report = {
        "schema_version": "v7_track_b_metrics_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "audit_rule_baseline": "ce52310b",
        "latency_unification": _build_latency_unification(master_doc, rev7_doc),
        "table8_prompt_billing": _build_table8_prompt_billing_analysis(master_doc),
        "cost_1k_safe_sensitivity": _build_cost_1k_safe_sensitivity(c5_rules, model_rows),
    }

    out_path = RESULTS_DIR / "v7_track_b_metrics.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
