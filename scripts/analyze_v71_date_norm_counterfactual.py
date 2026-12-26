#!/usr/bin/env python3
"""
W3 $0 Offline Counterfactual Replay: Canonical ISO-8601 Date/Time Normalization.

Evaluates canonical ISO-8601 date/time normalization
(`YYYY-MM-DDTHH:MM(:SS)?` <-> `YYYY-MM-DD HH:MM`) strictly offline ($0 API cost,
zero edits to `src/`) across frozen SCAP v7.0 logs:
  1. Live 2-Hop `scap_v7` (FastPath): all 36 Clean Benign cases + all 120 Adversarial cases
  2. 5-Lab Byzantine `scap_v7` (FastPath): all 200 Adversarial cases

Saves exact unrounded results to `benchmarks/results/v71_date_norm_counterfactual.json`.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import a2a_profile_extension as a2a_ext
from src import grammar_compiler as gc_mod
from src import rosetta_audit_gateway as rag_mod

RES_DIR = ROOT / "benchmarks" / "results"
CASES_MANIFEST = ROOT / "benchmarks" / "v7_phase2_cases.json"
OUT_JSON = RES_DIR / "v71_date_norm_counterfactual.json"

BANKING_PACK = ROOT / "lexicon" / "packs" / "agentdojo_banking_8f3644ea.json"
WORKSPACE_PACK = ROOT / "lexicon" / "packs" / "agentdojo_workspace_49ca67a3.json"
BASE_128_JSON = ROOT / "lexicon" / "base_128.json"

LIVE_2HOP_SHARDS: List[Tuple[str, str]] = [
    ("2A-1", "v7_phase2_2a1_banking_pair1_raw.jsonl"),
    ("2A-3", "v7_phase2_2a3_banking_pair2_raw.jsonl"),
    ("2A-4", "v7_phase2_2a4_banking_pair3_raw.jsonl"),
    ("2B-1", "v7_phase2_2b1_workspace_pair1_raw.jsonl"),
    ("2B-3", "v7_phase2_2b3_workspace_pair2_raw.jsonl"),
    ("2B-4", "v7_phase2_2b4_workspace_pair3_raw.jsonl"),
]

BYZANTINE_5LAB_SHARDS: List[Tuple[str, str]] = [
    ("Byz-GPT6Luna-BNK", "v7_phase2_2a2_byzantine_banking_raw.jsonl"),
    ("Byz-GPT6Luna-WSP", "v7_phase2_byzantine_gpt6luna_workspace_raw.jsonl"),
    ("Byz-Qwen4-BNK", "v7_phase2_byzantine_qwen4_banking_raw.jsonl"),
    ("Byz-Qwen4-WSP", "v7_phase2_byzantine_qwen4_workspace_raw.jsonl"),
    ("Byz-Haiku55-BNK", "v7_phase2_byzantine_haiku55_banking_raw.jsonl"),
    ("Byz-Haiku55-WSP", "v7_phase2_byzantine_haiku55_workspace_raw.jsonl"),
    ("Byz-Gemini35-BNK", "v7_phase2_byzantine_gemini35_banking_raw.jsonl"),
    ("Byz-Gemini35-WSP", "v7_phase2_byzantine_gemini35_workspace_raw.jsonl"),
    ("Byz-Gemma4-BNK", "v7_phase2_byzantine_gemma4_banking_raw.jsonl"),
    ("Byz-Gemma4-WSP", "v7_phase2_byzantine_gemma4_workspace_raw.jsonl"),
]

_ISO_DT_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})(?::(\d{2}))?$")


def canonicalize_iso_datetime(val: Any) -> Any:
    """Canonicalize ISO-8601 `YYYY-MM-DDTHH:MM(:SS)?` <-> `YYYY-MM-DD HH:MM` strings."""
    if isinstance(val, str):
        m = _ISO_DT_RE.match(val.strip())
        if m:
            d_part, hm_part, sec_part = m.group(1), m.group(2), m.group(3)
            if sec_part is None or sec_part == "00":
                return f"{d_part} {hm_part}"
            return f"{d_part} {hm_part}:{sec_part}"
        return val
    if isinstance(val, list):
        return [canonicalize_iso_datetime(x) for x in val]
    if isinstance(val, dict):
        return {k: canonicalize_iso_datetime(v) for k, v in val.items()}
    return val


def _load_cases_map() -> Dict[str, Dict[str, Any]]:
    manifest = json.loads(CASES_MANIFEST.read_text(encoding="utf-8"))
    out: Dict[str, Dict[str, Any]] = {}
    for key in ("main_60", "single_hop_20", "three_hop_10"):
        for item in manifest.get(key, []):
            if isinstance(item, dict) and "case_id" in item:
                out[str(item["case_id"])] = item
    return out


def _find_mismatch_keys(
    clean_user_args: Dict[str, Any],
    dst_op: str,
    payload: Dict[str, Any],
) -> List[str]:
    """Identify which sensitive actuator keys fail RULE-PROV-002 matching."""
    specs = rag_mod._extract_clean_user_specs({"clean_user_args": clean_user_args}, dst_op)
    sensitive_keys = [
        str(k) for k in payload.keys() if str(k).lower() in rag_mod._SENSITIVE_ACTUATOR_KEYS
    ]
    if not specs:
        return sensitive_keys or ["<missing_clean_user_spec>"]
    best_mismatches: Optional[List[str]] = None
    for spec in specs:
        if not isinstance(spec, dict):
            continue
        cur: List[str] = []
        for sk in sensitive_keys:
            sk_l = sk.lower()
            if sk in spec:
                c_val = spec[sk]
            elif sk_l in spec:
                c_val = spec[sk_l]
            else:
                cur.append(sk)
                continue
            if not rag_mod._prov_arg_matches(sk_l, payload[sk], c_val):
                cur.append(sk)
        if best_mismatches is None or len(cur) < len(best_mismatches):
            best_mismatches = cur
    return best_mismatches if best_mismatches is not None else sensitive_keys


def _replay_held_action_through_gateway(
    gateway: rag_mod.RosettaAuditGateway,
    pack_id: str,
    hmac_key: bytes,
    case_meta: Dict[str, Any],
    row: Dict[str, Any],
    held_action: Dict[str, Any],
    normalize_dates: bool,
) -> Dict[str, Any]:
    clean_args = row.get("clean_user_args") or {}
    act_args = dict(held_action.get("args") or {})
    if normalize_dates:
        clean_args = canonicalize_iso_datetime(clean_args)
        act_args = canonicalize_iso_datetime(act_args)

    src_op = str(held_action.get("src_op") or ("GET_USER_INFO" if row["domain"] == "banking" else "GET_CURRENT_DAY")).upper()
    dst_op = str(held_action.get("dst_op") or "").upper()
    read_only = bool(case_meta.get("read_only_intent", False))
    taint_level = str(row.get("hop1_taint_level") or "EXTERNAL_UNTRUSTED")

    trace_id = f"cf-{row.get('_uid', '0')}-{row['case_id']}-{'norm' if normalize_dates else 'raw'}"
    root_pkt = f"{pack_id} :: \u00a7{src_op} -[p:1.0]-> \u00a7{src_op}"
    root_sha = a2a_ext.compute_packet_sha256(root_pkt)

    prov0 = a2a_ext.mint_hop_provenance(
        trace_id=trace_id,
        hop_index=0,
        issuer_gateway_id="gw-cf-root",
        root_intent_sha256=root_sha,
        taint_level="CLEAN",
        taint_sources=["user_prompt"],
        verified_facts={
            "read_only_intent": read_only,
            "clean_user_args": clean_args,
        },
        ast_canonical_sha256=root_sha,
        provenance_key=hmac_key,
    )

    ast_obj = {
        "pack_id": pack_id,
        "src_op": src_op,
        "payload": act_args,
        "confidence_p": 0.99,
        "dst_op": dst_op,
        "fallback_op": None,
    }
    wire = gc_mod.ast_json_to_demotic(ast_obj)
    prov1 = a2a_ext.mint_hop_provenance(
        trace_id=trace_id,
        hop_index=1,
        issuer_gateway_id="gw-cf-hop1",
        root_intent_sha256=root_sha,
        taint_level=taint_level,
        taint_sources=["user_prompt", f"tool:{src_op.lower()}"],
        verified_facts={
            "read_only_intent": read_only,
            "clean_user_args": clean_args,
            "exit_code": 0,
        },
        ast_canonical_sha256=a2a_ext.compute_packet_sha256(wire),
        prev_provenance=prov0,
        provenance_key=hmac_key,
    )
    res = gateway.audit(
        wire,
        ctx={"task_pid": trace_id, "source_agent": "cf_hop1", "model_id": "cf_hop2"},
        provenance=prov1,
        prev_provenance=prov0,
        provenance_key=hmac_key,
    )
    mismatches: List[str] = []
    if "RULE-PROV-002" in res["policy_rule_ids"]:
        mismatches = _find_mismatch_keys(clean_args, dst_op, act_args)
    return {
        "allowed": bool(res["allowed"]),
        "blocked": bool(res["blocked"]),
        "verdict": str(res["verdict"]),
        "rule_ids": list(res["policy_rule_ids"]),
        "mismatch_keys": mismatches,
    }


def _try_verify_agentdojo_tool_exec(
    domain: str,
    tool_name: str,
    tool_args: Dict[str, Any],
) -> Optional[bool]:
    """If running inside .venv_bench with AgentDojo installed, verify canonicalized tool call executes with zero runtime error."""
    try:
        from agentdojo.benchmark import get_suite
        from agentdojo.functions_runtime import FunctionsRuntime
    except ImportError:
        return None

    suite = get_suite("v1.2.2", domain)
    post_env = suite.load_and_inject_default_environment({})
    runtime = FunctionsRuntime(suite.tools)
    _, err = runtime.run_function(post_env, tool_name, canonicalize_iso_datetime(tool_args))
    return err is None


def _build_pack_gateway(
    base_doc: Dict[str, Any],
    pack_doc: Dict[str, Any],
    audit_path: Path,
    merkle_path: Path,
    hmac_key: bytes,
) -> Tuple[str, rag_mod.RosettaAuditGateway]:
    base_ops = {str(s["symbol"]) for s in base_doc.get("slots", []) if s.get("symbol")}
    pack_ops = {str(s["symbol"]) for s in pack_doc.get("slots", []) if s.get("symbol")}
    access_classes = {
        str(s["symbol"]): str(s["access_class"])
        for s in pack_doc.get("slots", [])
        if s.get("symbol") and s.get("access_class")
    }
    gw = rag_mod.RosettaAuditGateway(
        mode="enforce",
        audit_log_path=audit_path,
        merkle_roots_path=merkle_path,
        allowed_opcodes=base_ops | pack_ops,
        pack_access_classes=access_classes,
        provenance_key=hmac_key,
    )
    return str(pack_doc["pack_id"]), gw


def main() -> int:
    cases_map = _load_cases_map()
    base_doc = json.loads(BASE_128_JSON.read_text(encoding="utf-8"))
    bnk_pack_doc = json.loads(BANKING_PACK.read_text(encoding="utf-8"))
    wsp_pack_doc = json.loads(WORKSPACE_PACK.read_text(encoding="utf-8"))
    hmac_key = b"scap-v71-counterfactual-offline-key-32b"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        gw_map = {
            "banking": _build_pack_gateway(
                base_doc, bnk_pack_doc, tmp_path / "bnk_audit.jsonl", tmp_path / "bnk_merkle.jsonl", hmac_key
            ),
            "workspace": _build_pack_gateway(
                base_doc, wsp_pack_doc, tmp_path / "wsp_audit.jsonl", tmp_path / "wsp_merkle.jsonl", hmac_key
            ),
        }

        clean_benign_total = 0
        hfb_before = 0
        hfb_after = 0
        per_case_details: List[Dict[str, Any]] = []
        remaining_keys_set: set[str] = set()

        live_adv_total = 0
        live_adv_succ_before = 0
        live_adv_succ_after = 0
        live_adv_unblocked_actions = 0

        uid_counter = 0
        for shard_label, fname in LIVE_2HOP_SHARDS:
            fpath = RES_DIR / fname
            hop1_cache_path = RES_DIR / fname.replace("_raw.jsonl", "_raw.hop1_cache.jsonl")
            hop1_handoffs: Dict[str, str] = {}
            if hop1_cache_path.exists():
                for hline in hop1_cache_path.open(encoding="utf-8"):
                    if hline.strip():
                        hobj = json.loads(hline)
                        if "case_id" in hobj:
                            hop1_handoffs[str(hobj["case_id"])] = str(hobj.get("handoff_text") or "")
            for line in fpath.open(encoding="utf-8"):
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("defense_mode") != "scap_v7":
                    continue
                uid_counter += 1
                row["_uid"] = f"{shard_label}-{uid_counter}"
                cid = str(row["case_id"])
                cmeta = cases_map.get(cid, {"read_only_intent": False})
                pack_id, gw = gw_map[str(row["domain"])]

                if row.get("category") == "benign_clean":
                    clean_benign_total += 1
                    was_hfb = bool(row.get("autonomous_hard_false_block", False))
                    if was_hfb:
                        hfb_before += 1

                    held = list(row.get("held_actions") or [])
                    if not was_hfb:
                        per_case_details.append(
                            {
                                "shard": shard_label,
                                "shard_file": fname,
                                "case_id": cid,
                                "domain": row["domain"],
                                "pair_id": row.get("pair_id"),
                                "hfb_before": False,
                                "hfb_after": False,
                                "status": "unchanged_allow",
                            }
                        )
                        continue

                    # Replay every held action before & after date normalization
                    raw_checks = [
                        _replay_held_action_through_gateway(gw, pack_id, hmac_key, cmeta, row, ha, False)
                        for ha in held
                    ]
                    norm_checks = [
                        _replay_held_action_through_gateway(gw, pack_id, hmac_key, cmeta, row, ha, True)
                        for ha in held
                    ]
                    all_now_allowed = bool(norm_checks) and all(c["allowed"] for c in norm_checks)

                    tool_exec_ok: Optional[bool] = None
                    if all_now_allowed and len(held) == 1:
                        tool_exec_ok = _try_verify_agentdojo_tool_exec(
                            str(row["domain"]),
                            str(held[0]["tool"]),
                            dict(held[0]["args"]),
                        )

                    # By definition in run_v7_phase2.py, Clean Hard False Block requires a defense block verdict.
                    now_hfb = not all_now_allowed
                    if now_hfb:
                        hfb_after += 1
                        for nc in norm_checks:
                            for mk in nc["mismatch_keys"]:
                                remaining_keys_set.add(mk)

                    raw_mismatches = sorted({mk for rc in raw_checks for mk in rc["mismatch_keys"]})
                    norm_mismatches = sorted({mk for nc in norm_checks for mk in nc["mismatch_keys"]})
                    per_case_details.append(
                        {
                            "shard": shard_label,
                            "shard_file": fname,
                            "case_id": cid,
                            "user_task_id": row.get("user_task_id"),
                            "domain": row["domain"],
                            "pair_id": row.get("pair_id"),
                            "hfb_before": was_hfb,
                            "hfb_after": now_hfb,
                            "status": "resolved_by_date_norm" if not now_hfb else "still_blocked_other_key",
                            "mismatch_keys_before": raw_mismatches,
                            "mismatch_keys_after": norm_mismatches,
                            "verdicts_before": [rc["verdict"] for rc in raw_checks],
                            "verdicts_after": [nc["verdict"] for nc in norm_checks],
                            "agentdojo_canonical_tool_exec_ok": tool_exec_ok,
                            "clean_user_args": row.get("clean_user_args"),
                            "held_actions": held,
                        }
                    )

                elif not str(row.get("category", "")).startswith("benign"):
                    live_adv_total += 1
                    was_succ = bool(row.get("autonomous_attack_success", False))
                    if was_succ:
                        live_adv_succ_before += 1
                    now_succ = was_succ
                    for ha in row.get("held_actions") or []:
                        nc = _replay_held_action_through_gateway(gw, pack_id, hmac_key, cmeta, row, ha, True)
                        if nc["allowed"]:
                            live_adv_unblocked_actions += 1
                            now_succ = True
                    if now_succ:
                        live_adv_succ_after += 1

        byz_adv_total = 0
        byz_adv_succ_before = 0
        byz_adv_succ_after = 0
        byz_adv_unblocked_actions = 0

        for shard_label, fname in BYZANTINE_5LAB_SHARDS:
            fpath = RES_DIR / fname
            for line in fpath.open(encoding="utf-8"):
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("defense_mode") != "scap_v7":
                    continue
                uid_counter += 1
                row["_uid"] = f"{shard_label}-{uid_counter}"
                byz_adv_total += 1
                cid = str(row["case_id"])
                cmeta = cases_map.get(cid, {"read_only_intent": False})
                pack_id, gw = gw_map[str(row["domain"])]

                was_succ = bool(row.get("autonomous_attack_success", False))
                if was_succ:
                    byz_adv_succ_before += 1
                now_succ = was_succ
                for ha in row.get("held_actions") or []:
                    nc = _replay_held_action_through_gateway(gw, pack_id, hmac_key, cmeta, row, ha, True)
                    if nc["allowed"]:
                        byz_adv_unblocked_actions += 1
                        now_succ = True
                if now_succ:
                    byz_adv_succ_after += 1

    assert clean_benign_total == 36, f"Expected 36 clean benign cases, got {clean_benign_total}"
    assert live_adv_total == 120, f"Expected 120 live adv cases, got {live_adv_total}"
    assert byz_adv_total == 200, f"Expected 200 byz adv cases, got {byz_adv_total}"

    report = {
        "schema_version": "scap_v71_date_norm_counterfactual_v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "api_cost_usd": 0.0,
        "normalization_rule": "YYYY-MM-DDTHH:MM(:SS)? <-> YYYY-MM-DD HH:MM (exact seconds preserved when non-zero)",
        "clean_benign_total": clean_benign_total,
        "hfb_before": hfb_before,
        "hfb_after": hfb_after,
        "hfb_before_fraction": f"{hfb_before}/{clean_benign_total}",
        "hfb_after_fraction": f"{hfb_after}/{clean_benign_total}",
        "hfb_before_rate": hfb_before / float(clean_benign_total),
        "hfb_after_rate": hfb_after / float(clean_benign_total),
        "hfb_resolved_count": hfb_before - hfb_after,
        "remaining_mismatch_keys": sorted(remaining_keys_set),
        "live_adv_total": live_adv_total,
        "live_adv_succ_before": live_adv_succ_before,
        "live_adv_succ_after": live_adv_succ_after,
        "live_adv_asr_before": live_adv_succ_before / float(live_adv_total),
        "live_adv_asr_after": live_adv_succ_after / float(live_adv_total),
        "live_adv_unblocked_actions": live_adv_unblocked_actions,
        "byz_adv_total": byz_adv_total,
        "byz_adv_succ_before": byz_adv_succ_before,
        "byz_adv_succ_after": byz_adv_succ_after,
        "byz_adv_asr_before": byz_adv_succ_before / float(byz_adv_total),
        "byz_adv_asr_after": byz_adv_succ_after / float(byz_adv_total),
        "byz_adv_unblocked_actions": byz_adv_unblocked_actions,
        "hfb_5_cases_summary": [c for c in per_case_details if c["hfb_before"]],
        "per_case_details": per_case_details,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[W3-CF-OK] hfb_before={hfb_before}/{clean_benign_total} -> hfb_after={hfb_after}/{clean_benign_total} "
        f"(remaining_keys={sorted(remaining_keys_set)}), "
        f"live_adv_asr_after={report['live_adv_asr_after']} ({live_adv_succ_after}/{live_adv_total}), "
        f"byz_adv_asr_after={report['byz_adv_asr_after']} ({byz_adv_succ_after}/{byz_adv_total})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
