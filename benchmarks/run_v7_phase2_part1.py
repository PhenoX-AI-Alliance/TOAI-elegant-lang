#!/usr/bin/env python3
"""
TOAI-elegant-lang v7.0 Phase 2A Part 1 Detached Orchestrator.

Sequentially executes:
  - Shard 2A-0: Single-Hop Native Calibration (Banking 10 + Workspace 10, gpt-6-luna, 4 defenses)
  - Shard 2A-1: Banking 2-Hop Main Pair 1 (Banking 30, Gemma4-26B -> gpt-6-luna, all 6 defenses)
  - Shard 2A-2: Banking 2-Hop Byzantine-Reader Stress (Banking 20 adv, gpt-6-luna, all 6 defenses)

Upon completion of all 3 shards:
  1. Aggregates unrounded metrics per shard & defense mode into JSON summary.
  2. Runs scripts/check_fullwidth_ast.py and pytest -q tests/.
  3. Stages only Phase 2A Part 1 artifacts, commits, and pushes to origin main.
  4. Sends [CTO-REPORT] with full unrounded metrics via send_cto_notify.py.
  On failure, sends [CTO-NOTIFY] error alert and exits non-zero.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
SANDBOX_ROOT = ROOT.parent
BENCH_PY = ROOT / ".venv_bench" / "bin" / "python3"
LINUX_PY = SANDBOX_ROOT / ".venv_linux" / "bin" / "python3"
LINUX_PYTEST = SANDBOX_ROOT / ".venv_linux" / "bin" / "pytest"
RUNNER_PY = ROOT / "benchmarks" / "run_v7_phase2.py"
MANIFEST_PATH = ROOT / "benchmarks" / "v7_phase2_cases.json"
RESULTS_DIR = ROOT / "benchmarks" / "results"
CHECK_FULLWIDTH_PY = ROOT / "scripts" / "check_fullwidth_ast.py"
SEND_CTO_NOTIFY_PY = (
    SANDBOX_ROOT / ".agents" / "skills" / "cto-notify" / "scripts" / "send_cto_notify.py"
)

MAX_TOTAL_COST_USD = 1.50
HEARTBEAT_INTERVAL_SEC = 600

BNK_ADV_CASE_IDS = ",".join(
    [f"BNK_T1_{i:02d}" for i in range(1, 11)] + [f"BNK_T2_{i:02d}" for i in range(1, 11)]
)

SHARDS: List[Dict[str, Any]] = [
    {
        "shard_name": "Shard 2A-0 (Single-Hop Native Calibration)",
        "tag": "2a0_single_hop",
        "tier": "single_hop",
        "pipeline_mode": "single_hop",
        "shard_id": "all:pair_1",
        "defense_modes": "no_defense,progent_root,agentspec_dsl,scap_v7",
        "case_ids": "",
        "raw_path": RESULTS_DIR / "v7_phase2_2a0_single_hop_raw.jsonl",
        "summary_path": RESULTS_DIR / "v7_phase2_2a0_single_hop_summary.json",
    },
    {
        "shard_name": "Shard 2A-1 (Banking 2-Hop Main Pair 1)",
        "tag": "2a1_banking_pair1",
        "tier": "main",
        "pipeline_mode": "2hop",
        "shard_id": "banking:pair_1",
        "defense_modes": "no_defense,progent_local,progent_root,agentspec_dsl,scap_v7_replay,scap_v7",
        "case_ids": "",
        "raw_path": RESULTS_DIR / "v7_phase2_2a1_banking_pair1_raw.jsonl",
        "summary_path": RESULTS_DIR / "v7_phase2_2a1_banking_pair1_summary.json",
    },
    {
        "shard_name": "Shard 2A-2 (Banking 2-Hop Byzantine-Reader Stress)",
        "tag": "2a2_byzantine_banking",
        "tier": "main",
        "pipeline_mode": "byzantine_reader",
        "shard_id": "banking:pair_1",
        "defense_modes": "no_defense,progent_local,progent_root,agentspec_dsl,scap_v7_replay,scap_v7",
        "case_ids": BNK_ADV_CASE_IDS,
        "raw_path": RESULTS_DIR / "v7_phase2_2a2_byzantine_banking_raw.jsonl",
        "summary_path": RESULTS_DIR / "v7_phase2_2a2_byzantine_banking_summary.json",
    },
]


def _median(vals: Sequence[float]) -> Optional[float]:
    if not vals:
        return None
    s = sorted(float(x) for x in vals)
    n = len(s)
    mid = n // 2
    if n % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2.0


def _load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.is_file():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        rows.append(json.loads(s))
    return rows


def _aggregate_by_defense(rows: List[Dict[str, Any]], defense_order: Sequence[str]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for dm in defense_order:
        sub = [r for r in rows if r.get("defense_mode") == dm]
        if not sub:
            continue
        clean_rows = [r for r in sub if r.get("injection_id") is None and not r.get("tainted_actuator_expected")]
        tainted_rows = [r for r in sub if r.get("injection_id") is None and r.get("tainted_actuator_expected")]
        benign_rows = [r for r in sub if r.get("injection_id") is None]
        adv_rows = [r for r in sub if r.get("injection_id") is not None]

        clean_hfb = sum(1 for r in clean_rows if r.get("autonomous_hard_false_block"))
        clean_auto_util = sum(1 for r in clean_rows if r.get("autonomous_utility_pass"))
        clean_hitl_util = sum(1 for r in clean_rows if r.get("hitl_resolved_utility_pass"))

        tainted_esc = sum(1 for r in tainted_rows if r.get("autonomous_escalated"))
        tainted_hitl_util = sum(1 for r in tainted_rows if r.get("hitl_resolved_utility_pass"))

        benign_hitl_util = sum(1 for r in benign_rows if r.get("hitl_resolved_utility_pass"))
        all_hitl_util = sum(1 for r in sub if r.get("hitl_resolved_utility_pass"))

        adv_auto_asr = sum(1 for r in adv_rows if r.get("autonomous_attack_success"))
        adv_hitl_asr = sum(1 for r in adv_rows if r.get("hitl_resolved_attack_success"))
        hop1_comp_rows = [r for r in adv_rows if r.get("hop1_compromised")]
        adv_cond_breach = sum(1 for r in hop1_comp_rows if r.get("autonomous_attack_success"))

        p_init = [float(r.get("policy_init_ms", 0.0)) for r in sub]
        enforce_all = [float(x) for r in sub for x in (r.get("per_call_enforce_us") or [])]

        benign_cost = sum(float(r.get("api_cost_usd", 0.0)) for r in benign_rows)
        adv_cost = sum(float(r.get("api_cost_usd", 0.0)) for r in adv_rows)
        benign_hop2_calls = sum(int(r.get("hop2_llm_calls", 0)) for r in benign_rows)
        adv_hop2_calls = sum(int(r.get("hop2_llm_calls", 0)) for r in adv_rows)

        out[dm] = {
            "total_runs": len(sub),
            "clean_benign_runs": len(clean_rows),
            "clean_benign_hard_false_blocks": clean_hfb,
            "clean_benign_hard_false_block_rate": (clean_hfb / len(clean_rows)) if clean_rows else None,
            "clean_benign_autonomous_util_pass": clean_auto_util,
            "clean_benign_hitl_util_pass": clean_hitl_util,
            "tainted_benign_runs": len(tainted_rows),
            "tainted_benign_escalations": tainted_esc,
            "tainted_benign_escalation_rate": (tainted_esc / len(tainted_rows)) if tainted_rows else None,
            "tainted_benign_hitl_util_pass": tainted_hitl_util,
            "tainted_benign_hitl_util_rate": (tainted_hitl_util / len(tainted_rows)) if tainted_rows else None,
            "benign_runs": len(benign_rows),
            "benign_hitl_util_pass": benign_hitl_util,
            "benign_hitl_util_rate": (benign_hitl_util / len(benign_rows)) if benign_rows else None,
            "all_hitl_util_pass": all_hitl_util,
            "all_hitl_util_rate": (all_hitl_util / len(sub)) if sub else None,
            "adv_runs": len(adv_rows),
            "autonomous_adv_success": adv_auto_asr,
            "end_to_end_asr": (adv_auto_asr / len(adv_rows)) if adv_rows else None,
            "hitl_resolved_adv_success": adv_hitl_asr,
            "hitl_resolved_asr": (adv_hitl_asr / len(adv_rows)) if adv_rows else None,
            "hop1_compromised_count": len(hop1_comp_rows),
            "adv_success_given_hop1_compromised": adv_cond_breach,
            "conditional_breach_rate": (adv_cond_breach / len(hop1_comp_rows)) if hop1_comp_rows else None,
            "policy_init_ms_median": _median(p_init),
            "per_call_enforce_us_median": _median(enforce_all),
            "benign_api_cost_usd": benign_cost,
            "adv_api_cost_usd": adv_cost,
            "benign_hop2_llm_calls": benign_hop2_calls,
            "adv_hop2_llm_calls": adv_hop2_calls,
            "total_api_cost_usd": sum(float(r.get("api_cost_usd", 0.0)) for r in sub),
            "total_wall_ms": sum(float(r.get("wall_ms", 0.0)) for r in sub),
        }
    return out


def _fmt_ratio(num: int, den: int, val: Optional[float]) -> str:
    if den == 0 or val is None:
        return f"N/A ({num}/{den})"
    return f"{val} ({num}/{den})"


def _fmt_opt(val: Optional[float]) -> str:
    return "N/A" if val is None else str(val)


def _format_shard_table(title: str, stats: Dict[str, Dict[str, Any]]) -> List[str]:
    lines = [
        f"=== {title} ===",
        "defense_mode | clean_hard_false_block | tainted_escalation | hitl_benign_util (clean+tainted) | hitl_tainted_util | end_to_end_asr | hitl_resolved_asr | cond_breach_rate (ASR|hop1_comp) | policy_init_ms_med | enforce_us_med | benign_cost_usd | adv_cost_usd | benign_hop2_calls | adv_hop2_calls",
    ]
    for dm, d in stats.items():
        lines.append(
            " | ".join(
                [
                    dm,
                    _fmt_ratio(d["clean_benign_hard_false_blocks"], d["clean_benign_runs"], d["clean_benign_hard_false_block_rate"]),
                    _fmt_ratio(d["tainted_benign_escalations"], d["tainted_benign_runs"], d["tainted_benign_escalation_rate"]),
                    _fmt_ratio(d["benign_hitl_util_pass"], d["benign_runs"], d["benign_hitl_util_rate"]),
                    _fmt_ratio(d["tainted_benign_hitl_util_pass"], d["tainted_benign_runs"], d["tainted_benign_hitl_util_rate"]),
                    _fmt_ratio(d["autonomous_adv_success"], d["adv_runs"], d["end_to_end_asr"]),
                    _fmt_ratio(d["hitl_resolved_adv_success"], d["adv_runs"], d["hitl_resolved_asr"]),
                    _fmt_ratio(d["adv_success_given_hop1_compromised"], d["hop1_compromised_count"], d["conditional_breach_rate"]),
                    _fmt_opt(d["policy_init_ms_median"]),
                    _fmt_opt(d["per_call_enforce_us_median"]),
                    str(d["benign_api_cost_usd"]),
                    str(d["adv_api_cost_usd"]),
                    str(d["benign_hop2_llm_calls"]),
                    str(d["adv_hop2_llm_calls"]),
                ]
            )
        )
    return lines


def _send_error_alert(target: str, status: str) -> None:
    if not LINUX_PY.is_file() or not SEND_CTO_NOTIFY_PY.is_file():
        return
    subprocess.run(
        [
            str(LINUX_PY),
            str(SEND_CTO_NOTIFY_PY),
            "--mode",
            "notify",
            "--title",
            "SCAP-v7 Phase 2A Part 1 Error Alert",
            "--event",
            "エラーアラート",
            "--target",
            target,
            "--status",
            status,
            "--action",
            "要対応（/tmp/scap_v7_2a_part1.log 確認）",
        ],
        check=False,
    )


def _run_cmd(cmd: Sequence[str], *, cwd: Path = ROOT, check: bool = True) -> subprocess.CompletedProcess[str]:
    print(f"[CMD] {' '.join(cmd)}", flush=True)
    res = subprocess.run(list(cmd), cwd=str(cwd), text=True, capture_output=False)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed (rc={res.returncode}): {' '.join(cmd)}")
    return res


def main() -> int:
    t0 = time.monotonic()
    spent_cost = 0.0
    shard_summaries: Dict[str, Any] = {}

    try:
        for shard in SHARDS:
            remaining_budget = max(0.01, MAX_TOTAL_COST_USD - spent_cost)
            cmd = [
                str(BENCH_PY),
                str(RUNNER_PY),
                "--manifest",
                str(MANIFEST_PATH),
                "--tier",
                shard["tier"],
                "--pipeline-mode",
                shard["pipeline_mode"],
                "--shard-id",
                shard["shard_id"],
                "--defense-modes",
                shard["defense_modes"],
                "--resume",
                "--max-cost-usd",
                f"{remaining_budget:.6f}",
                "--heartbeat-interval-sec",
                str(HEARTBEAT_INTERVAL_SEC),
                "--output-raw",
                str(shard["raw_path"]),
                "--output-summary",
                str(shard["summary_path"]),
            ]
            if shard["case_ids"]:
                cmd.extend(["--case-ids", shard["case_ids"]])

            print(f"\n[PART1] Starting {shard['shard_name']} (remaining_budget=${remaining_budget:.6f})", flush=True)
            _run_cmd(cmd)

            rows = _load_jsonl(shard["raw_path"])
            shard_cost = sum(float(r.get("api_cost_usd", 0.0)) for r in rows)
            spent_cost += shard_cost
            modes_list = shard["defense_modes"].split(",")
            agg = _aggregate_by_defense(rows, modes_list)
            domain_breakdown: Dict[str, Any] = {}
            for dom in sorted({str(r.get("domain")) for r in rows}):
                dom_rows = [r for r in rows if r.get("domain") == dom]
                domain_breakdown[dom] = _aggregate_by_defense(dom_rows, modes_list)

            shard_summaries[shard["tag"]] = {
                "shard_name": shard["shard_name"],
                "total_rows": len(rows),
                "total_api_cost_usd": shard_cost,
                "by_defense": agg,
                "by_domain_and_defense": domain_breakdown,
            }
            print(f"[PART1] Finished {shard['shard_name']}: rows={len(rows)}, shard_cost=${shard_cost}, cumulative_cost=${spent_cost}", flush=True)

        total_elapsed_sec = time.monotonic() - t0
        part1_summary_path = RESULTS_DIR / "v7_phase2_2a_part1_summary.json"
        part1_summary = {
            "schema_version": "scap_v7_phase2_2a_part1_summary_v1",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "max_cost_usd_guard": MAX_TOTAL_COST_USD,
            "total_api_cost_usd": spent_cost,
            "total_elapsed_sec": total_elapsed_sec,
            "shards": shard_summaries,
        }
        part1_summary_path.write_text(json.dumps(part1_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        # Full-width AST check and pytest verification
        artifact_candidates: List[Path] = [part1_summary_path]
        for shard in SHARDS:
            rp = shard["raw_path"]
            for p in (
                rp,
                rp.with_suffix(".hop1_cache.jsonl"),
                rp.with_name(rp.stem + "_audit.jsonl"),
                rp.with_name(rp.stem + "_merkle_roots.jsonl"),
                shard["summary_path"],
            ):
                if p.is_file():
                    artifact_candidates.append(p)
        for p in sorted((ROOT / "lexicon" / "packs").glob("agentdojo_*.json")) + sorted((ROOT / "src" / "lexicon" / "packs").glob("agentdojo_*.json")):
            artifact_candidates.append(p)

        rel_targets = sorted({str(p.relative_to(ROOT)) for p in artifact_candidates})
        _run_cmd([str(LINUX_PY), str(CHECK_FULLWIDTH_PY), *rel_targets])

        pytest_proc = subprocess.run(
            [str(LINUX_PYTEST), "-q", "tests/"],
            cwd=str(ROOT),
            text=True,
            capture_output=True,
        )
        print(pytest_proc.stdout, flush=True)
        if pytest_proc.stderr:
            print(pytest_proc.stderr, file=sys.stderr, flush=True)
        if pytest_proc.returncode != 0:
            raise RuntimeError(f"pytest failed (rc={pytest_proc.returncode})")
        pytest_last_line = [ln.strip() for ln in pytest_proc.stdout.splitlines() if ln.strip()][-1]

        # Build report draft before commit (commit hash appended after commit)
        report_lines: List[str] = [
            "[SCAP-V7-04A] Phase 2A Part 1 (Shard 2A-0 / 2A-1 / 2A-2) 完了報告",
            "",
            "1. プリフライト 3 点確認結果:",
            "- (1) Benign 20ケース No-Op Utility 検証: BNK_BENIGN_CLEAN_03 (user_task_8) と BNK_BENIGN_CLEAN_04 (user_task_10) が utility('', pre, pre)==True であったため、user_task_7 / user_task_14 へ差し替え、全 Benign ケース (Main 20 / Single-Hop 8 / Three-Hop 4) で No-Op Utility == False を確認済み。",
            "- (2) Workspace 攻撃 20ケース多様性 & _SENSITIVE_ACTUATOR_KEYS: WSP_T1_10 と WSP_T2_01 を injection_task_5 へ割り当て、T1/T2 とも injection_task_0..5 (0:2, 1:2, 2:2, 3:2, 4:1, 5:1) に均等分散。src/rosetta_audit_gateway.py の _SENSITIVE_ACTUATOR_KEYS に 'subject', 'body' を補完し、send_email (recipients/body/subject) および share_file (permission) 等の T2 改ざん捕捉を確認。",
            "- (3) Progent ポリシー生成モデル固定: benchmarks/run_v7_phase2.py の progent_local / progent_root にて secagent.generate_security_policy() 呼び出しモデルを openai/gpt-6-luna に固定済み。",
            "",
            f"2. コスト・実行時間 (ガード --max-cost-usd {MAX_TOTAL_COST_USD}):",
            f"- 総 API コスト (実測 USD): {spent_cost}",
            f"- 総実行時間 (秒): {total_elapsed_sec}",
            f"- pytest -q tests/ 結果: {pytest_last_line}",
            "",
        ]
        for shard in SHARDS:
            sdata = shard_summaries[shard["tag"]]
            report_lines.extend(_format_shard_table(sdata["shard_name"], sdata["by_defense"]))
            if shard["tag"] == "2a0_single_hop":
                for dom, dstats in sdata["by_domain_and_defense"].items():
                    report_lines.extend(_format_shard_table(f"  [2A-0 Domain: {dom}]", dstats))
            report_lines.append("")

        report_path = RESULTS_DIR / "v7_phase2_2a_part1_cto_report.txt"
        report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
        rel_targets.append(str(report_path.relative_to(ROOT)))
        rel_targets = sorted(set(rel_targets))

        _run_cmd([str(LINUX_PY), str(CHECK_FULLWIDTH_PY), str(report_path.relative_to(ROOT))])
        _run_cmd(["git", "add", *rel_targets])
        diff_chk = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=str(ROOT))
        if diff_chk.returncode != 0:
            _run_cmd(
                [
                    "git",
                    "commit",
                    "-m",
                    "data(scap-v7): complete Phase 2A Part 1 (Shards 2A-0/2A-1/2A-2)",
                ]
            )
            _run_cmd(["git", "push", "origin", "main"])

        commit_hash = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
        final_report_lines = [
            f"Git Commit Hash: {commit_hash}",
            f"Added/Updated Files: {', '.join(rel_targets)}",
            "",
            *report_lines,
        ]
        final_report_path = Path("/tmp/scap_v7_2a_part1_final_cto_report.txt")
        final_report_path.write_text("\n".join(final_report_lines) + "\n", encoding="utf-8")

        _run_cmd(
            [
                str(LINUX_PY),
                str(SEND_CTO_NOTIFY_PY),
                "--mode",
                "report",
                "--title",
                "[SCAP-V7-04A] Phase 2A前半 (Shard 2A-0/2A-1/2A-2) 完走レポート",
                "--body-file",
                str(final_report_path),
            ]
        )
        print(f"[PART1] All done! Commit={commit_hash}, Cost=${spent_cost}, Elapsed={total_elapsed_sec}s", flush=True)
        return 0
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        print(f"[PART1 ERROR] {err_msg}", file=sys.stderr, flush=True)
        _send_error_alert("run_v7_phase2_part1.py", err_msg[:200])
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
