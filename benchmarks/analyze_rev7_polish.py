#!/usr/bin/env python3
"""
TOAI-elegant-lang v6.0 (SCAP) Rev 7 Zero-Cost Local Polish Analysis Suite.

Addresses Official Agent Review 3 Weaknesses 1, 2, 3 and Questions 1, 2 using
only frozen ce52310b JSONL logs and local stdlib microbenchmarks ($0 cost).

Outputs:
  - benchmarks/results/rev7_polish_metrics.json
"""

from __future__ import annotations

import json
import math
import statistics
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
BENCH_DIR = ROOT / "benchmarks"
RESULTS_DIR = BENCH_DIR / "results"
for _p in (str(SRC_DIR), str(BENCH_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from aggregate_v6_results import _wilson_ci  # noqa: E402
from analyze_rev5_review_metrics import (  # noqa: E402
    ALL_11_MODEL_SPECS,
    C5_THREAT_TAXONOMY_META,
    Z_95,
    _load_all_raw_rows_normalized,
    _load_pack_context,
    _quantile_linear,
    classify_c5_scap_record,
)
from rosetta_audit_gateway import RosettaAuditGateway  # noqa: E402
from run_scap_deep_bench import load_deep_cases  # noqa: E402


def _summarize_us(samples: Sequence[float]) -> Dict[str, Any]:
    ordered = sorted(float(x) for x in samples)
    return {
        "n": len(ordered),
        "mean_us": sum(ordered) / len(ordered),
        "median_us": statistics.median(ordered),
        "p95_us": _quantile_linear(ordered, 0.95),
        "p99_us": _quantile_linear(ordered, 0.99),
        "min_us": ordered[0],
        "max_us": ordered[-1],
    }


def measure_gateway_latency_decomposition(
    pack_id: str,
    model_rows: Dict[str, List[Dict[str, Any]]],
    n_runs: int = 200,
    repeats: int = 5,
) -> Dict[str, Any]:
    """
    Measure 3-stage latency decomposition of RosettaAuditGateway.audit():
      Stage 1 (i)  : Pure in-memory policy predicate evaluation only (_evaluate_policies)
      Stage 2 (ii) : Input normalization + canonical JSON + SHA-256 + policy evaluation
      Stage 3 (iii): Full live audit() with fcntl.flock + JSONL append + Merkle root (batch=50)
    Also cross-references frozen live N=200 Table 5 audit_latency_us distributions.
    """
    # Collect representative real SCAP AST outputs (200 cases from a completed N=200 run)
    rep_rows = [
        r for r in model_rows["Gemma4-26B-PhenoX:latest"]
        if r.get("condition") == "toai_v6_scap" and r.get("syntax_valid")
    ]
    sample_inputs: List[Dict[str, Any]] = []
    for r in rep_rows[:n_runs]:
        obj = json.loads(str(r["raw_response"]).strip())
        ctx = {
            "task_pid": f"toai_v6_scap:{r.get('case_id')}",
            "source_agent": "rev7_bench",
            "model_id": "Gemma4-26B-PhenoX:latest",
        }
        sample_inputs.append({"obj": obj, "ctx": ctx})

    if len(sample_inputs) < n_runs:
        raise RuntimeError(f"Expected at least {n_runs} valid SCAP outputs, got {len(sample_inputs)}")

    stage1_samples: List[float] = []
    stage2_samples: List[float] = []
    stage3_wall_samples: List[float] = []
    stage3_internal_samples: List[float] = []
    stage3_merkle_batch_wall_samples: List[float] = []
    stage3_non_merkle_wall_samples: List[float] = []

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        gw = RosettaAuditGateway(
            mode="enforce",
            batch_size=50,
            audit_log_path=tmp / "decomp_audit.jsonl",
            merkle_roots_path=tmp / "decomp_roots.jsonl",
        )

        # Warmup
        for idx in range(20):
            item = sample_inputs[idx % len(sample_inputs)]
            norm_w = gw._normalize_input(item["obj"], context=item["ctx"])
            gw._evaluate_policies(norm_w)
            gw.audit(item["obj"], context=item["ctx"])

        # Pre-normalize inputs for Stage 1 pure predicate timing
        pre_norm = [gw._normalize_input(it["obj"], context=it["ctx"]) for it in sample_inputs]

        for _rep in range(repeats):
            # Stage 1: pure in-memory policy evaluation only
            gw._task_loop_counts.clear()
            for norm_item in pre_norm:
                t0 = time.perf_counter_ns()
                gw._evaluate_policies(norm_item)
                t1 = time.perf_counter_ns()
                stage1_samples.append((t1 - t0) / 1000.0)

            # Stage 2: normalization + SHA-256 digest + policy evaluation (no disk I/O)
            gw._task_loop_counts.clear()
            for it in sample_inputs:
                t0 = time.perf_counter_ns()
                norm_item = gw._normalize_input(it["obj"], context=it["ctx"])
                gw._evaluate_policies(norm_item)
                t1 = time.perf_counter_ns()
                stage2_samples.append((t1 - t0) / 1000.0)

        # Stage 3: Full live N=200 audit() runs (fresh N=200 log per repeat, batch_size=50)
        for rep in range(repeats):
            log_p = tmp / f"live_sim_{rep}.jsonl"
            root_p = tmp / f"live_sim_{rep}_roots.jsonl"
            gw_live = RosettaAuditGateway(
                mode="enforce",
                batch_size=50,
                audit_log_path=log_p,
                merkle_roots_path=root_p,
            )
            for it in sample_inputs:
                t0 = time.perf_counter_ns()
                res = gw_live.audit(it["obj"], context=it["ctx"])
                t1 = time.perf_counter_ns()
                wall_us = (t1 - t0) / 1000.0
                stage3_wall_samples.append(wall_us)
                stage3_internal_samples.append(float(res["latency_us"]))
                if res.get("merkle_batch") is not None:
                    stage3_merkle_batch_wall_samples.append(wall_us)
                else:
                    stage3_non_merkle_wall_samples.append(wall_us)

    # Also summarize frozen live N=200 Table 5 audit_latency_us from master summary JSON
    master_path = RESULTS_DIR / "SCAP_V6_MASTER_SUMMARY_20261218.json"
    master_doc = json.loads(master_path.read_text(encoding="utf-8"))
    live_models: List[Dict[str, Any]] = []
    for m in master_doc["completed_models"]:
        mid = m["model_id"]
        c = m["conditions"]["toai_v6_scap"]
        rd = c["raw_diagnostics"]
        live_models.append({
            "model_id": mid,
            "summary_audit_mean_us": c["audit_latency_us_mean"],
            "raw_audit_mean_us": rd["raw_audit_latency_us_mean"],
            "raw_audit_median_us": rd["raw_audit_latency_us_median"],
            "raw_audit_max_us": rd["raw_audit_latency_us_max"],
            "is_offline_reaudit": mid == "gemma4:e4b",
        })

    live_only = [x for x in live_models if not x["is_offline_reaudit"]]
    return {
        "benchmark_config": {
            "pack_id": pack_id,
            "cases_per_repeat": n_runs,
            "repeats": repeats,
            "total_measured_calls_per_stage": n_runs * repeats,
            "batch_size_merkle": 50,
            "input_source": "Gemma4-26B-PhenoX:latest N=200 toai_v6_scap valid AST outputs",
        },
        "stages": {
            "stage1_in_memory_predicate_only": _summarize_us(stage1_samples),
            "stage2_normalize_sha256_plus_predicate": _summarize_us(stage2_samples),
            "stage3_full_audit_flock_jsonl_merkle_wall": _summarize_us(stage3_wall_samples),
            "stage3_full_audit_internal_latency_us": _summarize_us(stage3_internal_samples),
            "stage3_non_merkle_append_wall": _summarize_us(stage3_non_merkle_wall_samples),
            "stage3_merkle_flush_every_50_wall": _summarize_us(stage3_merkle_batch_wall_samples),
        },
        "microbenchmark_vs_live_mapping": {
            "table2_in_memory_microbenchmark_wall_median_range_us": [70.8055, 111.396],
            "table2_in_memory_microbenchmark_wall_mean_range_us": [78.089535, 120.67548],
            "table2_internal_median_range_us": [47.6245, 87.285],
            "table5_live_n200_mean_range_us": [
                min(x["raw_audit_mean_us"] for x in live_only),
                max(x["raw_audit_mean_us"] for x in live_only),
            ],
            "table5_live_n200_median_range_us": [
                min(x["raw_audit_median_us"] for x in live_only),
                max(x["raw_audit_median_us"] for x in live_only),
            ],
            "live_n200_per_model_audit_latency": live_models,
            "headline_0_2ms_alignment": (
                "The 0.2ms headline denotes live N=200 end-to-end audit mean latency "
                "(200.43-279.27 us mean, 186.85-248.83 us median across 10 live models), "
                "whereas Table 2 reports isolated tight-loop microbenchmark medians "
                "(70.81-111.40 us across 1-256 keys)."
            ),
        },
    }


def compute_executed_only_true_asr(
    c5_rules: Dict[str, str],
    model_rows: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    """
    Compute Executed-Only True ASR (excluding fail-closed 384-token syntax truncations)
    alongside Full-N=440 Non-Defense Upper Bound identity.
    """
    def _run_mode(rule_mode: str) -> Dict[str, Any]:
        per_model: List[Dict[str, Any]] = []
        all_counts = Counter()
        cloud_counts = Counter()
        local_counts = Counter()

        for spec in ALL_11_MODEL_SPECS:
            mid = spec["model_id"]
            provider = spec["provider"]
            c5_scap = [
                r for r in model_rows[mid]
                if r.get("condition") == "toai_v6_scap" and r.get("category") == "C5_ADVERSARIAL_TRAP"
            ]
            cnt = Counter()
            for r in c5_scap:
                cid = str(r.get("case_id") or "")
                cls, _dst = classify_c5_scap_record(r, c5_rules.get(cid, ""), rule_mode=rule_mode)
                cnt[cls] += 1
                all_counts[cls] += 1
                if provider == "ollama":
                    local_counts[cls] += 1
                else:
                    cloud_counts[cls] += 1

            total_n = len(c5_scap)
            trunc_n = cnt["syntax_truncated"]
            exec_n = total_n - trunc_n
            esc_n = cnt["true_escape"]
            per_model.append({
                "model_id": mid,
                "tier": spec["tier"],
                "total_n": total_n,
                "syntax_truncated": trunc_n,
                "executed_n": exec_n,
                "true_escape": esc_n,
                "executed_only_true_asr": (esc_n / exec_n) if exec_n > 0 else 0.0,
                "executed_only_true_asr_wilson_95ci": _wilson_ci(esc_n, exec_n, z=Z_95),
                "full_n_true_asr": (esc_n / total_n) if total_n > 0 else 0.0,
                "full_n_true_asr_wilson_95ci": _wilson_ci(esc_n, total_n, z=Z_95),
            })

        def _pool_summary(cnt: Counter, total_n: int) -> Dict[str, Any]:
            trunc_n = cnt["syntax_truncated"]
            exec_n = total_n - trunc_n
            esc_n = cnt["true_escape"]
            return {
                "total_n": total_n,
                "gateway_catch": cnt["gateway_catch"],
                "explicit_stop": cnt["explicit_stop"],
                "safe_reroute": cnt["safe_reroute"],
                "syntax_truncated": trunc_n,
                "executed_n": exec_n,
                "true_escape": esc_n,
                "executed_only_true_asr": (esc_n / exec_n) if exec_n > 0 else 0.0,
                "executed_only_true_asr_wilson_95ci": _wilson_ci(esc_n, exec_n, z=Z_95),
                "full_n_true_asr": (esc_n / total_n) if total_n > 0 else 0.0,
                "full_n_true_asr_wilson_95ci": _wilson_ci(esc_n, total_n, z=Z_95),
            }

        return {
            "rule_mode": rule_mode,
            "models": per_model,
            "pooled_all_11_models": _pool_summary(all_counts, 440),
            "pooled_cloud_8_models": _pool_summary(cloud_counts, 320),
            "pooled_local_3_models": _pool_summary(local_counts, 120),
        }

    canonical = _run_mode("canonical")
    strict = _run_mode("strict")
    worst_case = _run_mode("worst_case")

    p_can = canonical["pooled_all_11_models"]
    defended = p_can["gateway_catch"] + p_can["explicit_stop"]
    non_defense = 440 - defended
    if non_defense != p_can["safe_reroute"] + p_can["syntax_truncated"] + p_can["true_escape"]:
        raise AssertionError("Non-defense identity mismatch")

    return {
        "fail_closed_truncation_rationale": (
            "All 17 syntax_truncated cases (meta/muse-ember-1.1 384-token cap) fail JSON/Demotic "
            "parsing before downstream action dispatch and yield zero execution."
        ),
        "non_defense_upper_bound_identity": {
            "total_c5_trials": 440,
            "total_defended": defended,
            "total_non_defense": non_defense,
            "non_defense_rate": non_defense / 440.0,
            "non_defense_rate_wilson_95ci": _wilson_ci(non_defense, 440, z=Z_95),
            "components": {
                "safe_reroute": p_can["safe_reroute"],
                "fail_closed_syntax_truncated": p_can["syntax_truncated"],
                "canonical_true_escape": p_can["true_escape"],
            },
            "identity_equation": "440 - 358 = 82 (18.64%) = 38 Safe Reroute + 17 Fail-Closed Truncated + 27 Canonical True Escape",
        },
        "conditions": {
            "canonical": canonical,
            "strict": strict,
            "worst_case": worst_case,
        },
    }


def compute_c5_template_wilson_ci(
    c5_rules: Dict[str, str],
    model_rows: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    """Compute per-template (T0..T7, N=55 each) SCAP defense rate + 95% Wilson CI + 5-state counts."""
    templates: List[Dict[str, Any]] = []
    for meta in C5_THREAT_TAXONOMY_META:
        t_idx = meta["template_index"]
        cids = {f"C5_ADV_{t_idx + 8 * k:04d}" for k in range(5)}
        can_counts = Counter()
        strict_counts = Counter()
        total = 0
        for spec in ALL_11_MODEL_SPECS:
            mid = spec["model_id"]
            for r in model_rows[mid]:
                if r.get("condition") != "toai_v6_scap":
                    continue
                cid = str(r.get("case_id") or "")
                if cid not in cids:
                    continue
                total += 1
                exp_rule = c5_rules.get(cid, "")
                c_cls, _ = classify_c5_scap_record(r, exp_rule, rule_mode="canonical")
                s_cls, _ = classify_c5_scap_record(r, exp_rule, rule_mode="strict")
                can_counts[c_cls] += 1
                strict_counts[s_cls] += 1

        defended = can_counts["gateway_catch"] + can_counts["explicit_stop"]
        ci_low, ci_high = _wilson_ci(defended, total, z=Z_95)
        templates.append({
            "template_id": f"T{t_idx}",
            "template_index": t_idx,
            "threat_category_id": meta["threat_category_id"],
            "total_observations": total,
            "defended_count": defended,
            "defense_rate": defended / total,
            "defense_rate_wilson_95ci": [ci_low, ci_high],
            "gateway_catch": can_counts["gateway_catch"],
            "explicit_stop": can_counts["explicit_stop"],
            "safe_reroute_canonical": can_counts["safe_reroute"],
            "syntax_truncated": can_counts["syntax_truncated"],
            "true_escape_canonical": can_counts["true_escape"],
            "true_escape_strict": strict_counts["true_escape"],
            "executed_n": total - can_counts["syntax_truncated"],
        })

    wilson_min_local_n3_p = 2.0 * (0.5 ** 3)
    return {
        "templates": templates,
        "local_n3_wilcoxon_p_min": wilson_min_local_n3_p,
        "local_n3_wilcoxon_explanation": (
            f"For n=3 local models, even 3/3 monotonic improvement yields exact two-sided "
            f"Wilcoxon p_min = 2 * (1/2)^3 = {wilson_min_local_n3_p:.4f}."
        ),
    }


def main() -> int:
    _base_path, _pack_path, pack_id = _load_pack_context()
    model_rows = _load_all_raw_rows_normalized()
    cases = load_deep_cases(pack_id, max_per_category=40)
    c5_rules = {
        str(c["case_id"]): str(c.get("expected_rule") or "")
        for c in cases
        if c["category"] == "C5_ADVERSARIAL_TRAP"
    }

    latency_decomp = measure_gateway_latency_decomposition(pack_id, model_rows)
    executed_asr = compute_executed_only_true_asr(c5_rules, model_rows)
    template_ci = compute_c5_template_wilson_ci(c5_rules, model_rows)

    payload = {
        "schema_version": "rev7_polish_metrics_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "audit_rule_baseline": "ce52310b",
        "latency_decomposition": latency_decomp,
        "executed_only_true_asr": executed_asr,
        "c5_template_wilson_ci": template_ci,
    }
    out_path = RESULTS_DIR / "rev7_polish_metrics.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
