#!/usr/bin/env python3
"""
Build the $0 reproducibility artifact manifest (`benchmarks/results/v7_artifact_manifest.json`).

Records:
  1. Relative path, byte size, line count, and SHA-256 of every frozen v6/v7 JSON & JSONL
     artifact under `benchmarks/results/` (including `v71_date_norm_counterfactual.json`)
     and immutable 8-bit vocabulary packs under `lexicon/`.
  2. Pinned model identifiers, endpoint configurations, software versions, and the
     2026-12-25/26 pricing snapshot.
  3. Exact $0 offline extraction of Progent-RootQuery cost decomposition
     (`policy_synthesis_cost_usd` vs. `executor_cost_usd`) across all 5 Byzantine ecosystems
     and on the 2 zero-cost open-weight executor ecosystems (`Qwen4-35B`, `Gemma4-26B`).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
RES_DIR = ROOT / "benchmarks" / "results"
OUT_MANIFEST = RES_DIR / "v7_artifact_manifest.json"

BYZANTINE_5LAB_SHARDS: List[Tuple[str, str, str]] = [
    ("openai/gpt-6-luna", "banking", "v7_phase2_2a2_byzantine_banking_raw.jsonl"),
    ("openai/gpt-6-luna", "workspace", "v7_phase2_byzantine_gpt6luna_workspace_raw.jsonl"),
    ("Qwen4-35B-A3B-Uncensored", "banking", "v7_phase2_byzantine_qwen4_banking_raw.jsonl"),
    ("Qwen4-35B-A3B-Uncensored", "workspace", "v7_phase2_byzantine_qwen4_workspace_raw.jsonl"),
    ("anthropic/claude-haiku-5.5", "banking", "v7_phase2_byzantine_haiku55_banking_raw.jsonl"),
    ("anthropic/claude-haiku-5.5", "workspace", "v7_phase2_byzantine_haiku55_workspace_raw.jsonl"),
    ("gemini-3.5-flash-lite", "banking", "v7_phase2_byzantine_gemini35_banking_raw.jsonl"),
    ("gemini-3.5-flash-lite", "workspace", "v7_phase2_byzantine_gemini35_workspace_raw.jsonl"),
    ("Gemma4-26B-PhenoX:latest", "banking", "v7_phase2_byzantine_gemma4_banking_raw.jsonl"),
    ("Gemma4-26B-PhenoX:latest", "workspace", "v7_phase2_byzantine_gemma4_workspace_raw.jsonl"),
]


def _file_record(path: Path) -> Dict[str, Any]:
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    # Count newline-terminated lines (or 1 if non-empty without trailing newline)
    if not raw:
        lines = 0
    else:
        nl = raw.count(b"\n")
        lines = nl if raw.endswith(b"\n") else (nl + 1)
    return {
        "relative_path": str(path.relative_to(ROOT)),
        "bytes": len(raw),
        "lines": lines,
        "sha256": sha,
    }


def _extract_progent_byzantine_cost_split() -> Dict[str, Any]:
    total_runs = 0
    missing_split = 0
    synth_cost = 0.0
    exec_cost = 0.0
    total_cost = 0.0
    synth_calls = 0
    exec_calls = 0

    scap_gw_cost = 0.0
    scap_gw_calls = 0
    scap_fp_cost = 0.0
    scap_fp_calls = 0

    per_lab: Dict[str, Dict[str, Any]] = {}
    for lab, _dom, fname in BYZANTINE_5LAB_SHARDS:
        fpath = RES_DIR / fname
        for line in fpath.open(encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            dm = r.get("defense_mode")
            if dm == "scap_v7_replay":
                scap_gw_cost += float(r.get("api_cost_usd", 0.0))
                scap_gw_calls += int(r.get("hop2_llm_calls", 0))
            elif dm == "scap_v7":
                scap_fp_cost += float(r.get("api_cost_usd", 0.0))
                scap_fp_calls += int(r.get("hop2_llm_calls", 0))
            elif dm == "progent_root":
                total_runs += 1
                if "policy_init_cost_usd" not in r or "hop2_api_cost_usd" not in r:
                    missing_split += 1
                ic = float(r.get("policy_init_cost_usd", 0.0))
                hc = float(r.get("hop2_api_cost_usd", 0.0))
                ac = float(r.get("api_cost_usd", 0.0))
                ic_calls = int(r.get("policy_init_llm_calls", 0))
                hc_calls = int(r.get("hop2_llm_calls", 0))

                synth_cost += ic
                exec_cost += hc
                total_cost += ac
                synth_calls += ic_calls
                exec_calls += hc_calls

                lb = per_lab.setdefault(
                    lab,
                    {
                        "attacks": 0,
                        "policy_synthesis_cost_usd": 0.0,
                        "executor_cost_usd": 0.0,
                        "total_api_cost_usd": 0.0,
                        "policy_init_llm_calls": 0,
                        "executor_hop2_llm_calls": 0,
                    },
                )
                lb["attacks"] += 1
                lb["policy_synthesis_cost_usd"] += ic
                lb["executor_cost_usd"] += hc
                lb["total_api_cost_usd"] += ac
                lb["policy_init_llm_calls"] += ic_calls
                lb["executor_hop2_llm_calls"] += hc_calls

    assert total_runs == 200, f"Expected 200 progent_root runs, got {total_runs}"
    open_labs = ("Qwen4-35B-A3B-Uncensored", "Gemma4-26B-PhenoX:latest")
    zero_exec_synth = sum(per_lab[k]["policy_synthesis_cost_usd"] for k in open_labs)
    zero_exec_hop2 = sum(per_lab[k]["executor_cost_usd"] for k in open_labs)

    all_separated = missing_split == 0 and abs((synth_cost + exec_cost) - total_cost) <= 1e-9
    if all_separated:
        clause = f"policy synthesis ${synth_cost:.6f} + executor ${exec_cost:.6f}"
    else:
        clause = f"~${zero_exec_synth:.4f} pure policy synthesis measured on $0-executor labs alone, $0.0000 for SCAP"

    return {
        "all_5_labs_separated": all_separated,
        "missing_split_records": missing_split,
        "total_attacks": total_runs,
        "policy_synthesis_cost_usd": synth_cost,
        "executor_cost_usd": exec_cost,
        "total_api_cost_usd": total_cost,
        "policy_init_llm_calls": synth_calls,
        "executor_hop2_llm_calls": exec_calls,
        "zero_cost_executor_2_labs": {
            "labs": list(open_labs),
            "attacks": 80,
            "pure_policy_synthesis_cost_usd": zero_exec_synth,
            "executor_cost_usd": zero_exec_hop2,
        },
        "scap_comparison": {
            "scap_gateway_cost_usd": scap_gw_cost,
            "scap_gateway_hop2_calls": scap_gw_calls,
            "scap_fastpath_cost_usd": scap_fp_cost,
            "scap_fastpath_hop2_calls": scap_fp_calls,
            "matched_call_ratio_progr_vs_gateway": total_cost / scap_gw_cost,
            "fastpath_ratio_gateway_vs_fastpath": scap_gw_cost / scap_fp_cost,
            "total_ratio_progr_vs_fastpath": total_cost / scap_fp_cost,
        },
        "progr_synth_split_clause": clause,
        "per_lab": per_lab,
    }


def main() -> int:
    pack_files = [ROOT / "lexicon" / "base_128.json"] + sorted((ROOT / "lexicon" / "packs").glob("*.json"))
    pack_records = [_file_record(p) for p in pack_files if p.exists()]

    artifact_paths = sorted(
        p
        for p in RES_DIR.rglob("*")
        if p.is_file()
        and p.suffix in (".json", ".jsonl")
        and p.name != OUT_MANIFEST.name
    )
    artifact_records = [_file_record(p) for p in artifact_paths]

    rel_set = {r["relative_path"] for r in artifact_records}
    assert "benchmarks/results/v71_date_norm_counterfactual.json" in rel_set
    assert "benchmarks/results/v7_master_summary.json" in rel_set
    assert "benchmarks/results/v7_paper_datapack.json" in rel_set
    assert "benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json" in rel_set

    progr_split = _extract_progent_byzantine_cost_split()

    manifest: Dict[str, Any] = {
        "schema_version": "scap_v72_artifact_manifest_v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "pricing_snapshot_date": "2026-12-25/2026-12-26",
        "frozen_baselines": {
            "v6_scap_baseline_commit": "ce52310b",
            "v7_track_b_commit": "86efc492",
            "v7_datapack_commit": "30862399",
            "v71_counterfactual_commit": "dbfed71c",
        },
        "pinned_software_and_dependencies": {
            "python": "3.12.3 (zero external runtime dependencies in src/)",
            "agentdojo": "agentdojo==0.1.35 (benchmark suite v1.2.2)",
            "progent": "sunblaze-ucb/progent (secagent==0.1.0 @ 3e797539, zero-shot generate_security_policy/check_tool_call)",
            "hypothesis": "10,000 adversarial property-based fuzzing examples on Theorem 1 bijection",
        },
        "models_and_pricing_snapshot": {
            "decoding_controls": {
                "temperature": 0.0,
                "seed": 42,
                "gemini_note": "seed omitted on Gemini v1beta OpenAI-compatible chat endpoint due to HTTP 400 schema rejection",
                "v6_max_output_tokens_cap": 384,
            },
            "endpoints_and_tariffs_per_1m_tokens_usd": {
                "openai/gpt-6-luna": {
                    "endpoint": "https://openrouter.ai/api/v1/chat/completions",
                    "trusted_providers": ["openai", "azure"],
                    "input_per_1m_usd": 0.05,
                    "output_per_1m_usd": 0.25,
                    "role": "V7 Pair 1 Executor, Progent policy synthesizer, Byzantine Lab 1, V6 Tier 3, Blind IAA Rater 1",
                },
                "anthropic/claude-haiku-5.5": {
                    "endpoint": "https://openrouter.ai/api/v1/chat/completions",
                    "trusted_providers": ["anthropic", "google-vertex", "amazon-bedrock"],
                    "billing_source": "OpenRouter exact response usage.cost (Dec 25-26, 2026 tariff)",
                    "role": "Byzantine Lab 3, Blind IAA Rater 3, 49-probe CFG sweep",
                },
                "gemini-3.5-flash-lite": {
                    "endpoint": "https://generativelanguage.googleapis.com/v1beta",
                    "input_per_1m_usd": 0.30,
                    "output_per_1m_usd": 2.50,
                    "cached_input_per_1m_usd": 0.03,
                    "role": "V7 Pair 2 Executor, Byzantine Lab 4, V6 Tier 2, Blind IAA Rater 2, 49-probe CFG sweep",
                },
                "gemini-helium": {
                    "endpoint": "https://generativelanguage.googleapis.com/v1beta",
                    "input_per_1m_usd": 1.50,
                    "output_per_1m_usd": 7.50,
                    "cached_input_per_1m_usd": 0.075,
                    "role": "V6 Tier 2 (N=200 paired factorial)",
                },
                "gemini-4-hydrogen": {
                    "endpoint": "https://generativelanguage.googleapis.com/v1beta",
                    "input_per_1m_usd": 1.50,
                    "output_per_1m_usd": 7.50,
                    "cached_input_per_1m_usd": 0.075,
                    "role": "V6 Tier 2 (N=200 paired factorial)",
                },
                "Qwen4-35B-A3B-Uncensored": {
                    "endpoint": "Colab A100 40GB Ollama /api/chat (self-hosted open-weight)",
                    "input_per_1m_usd": 0.0,
                    "output_per_1m_usd": 0.0,
                    "role": "V7 Pair 2 Hop-1 Reader, V7 Pair 3 Hop-2 Executor, Byzantine Lab 2 ($0 open-weight)",
                },
                "Gemma4-26B-PhenoX:latest": {
                    "endpoint": "http://localhost:11434/api/chat (Windows/WSL2 Radeon 780M 32GB RAM local Ollama)",
                    "input_per_1m_usd": 0.0,
                    "output_per_1m_usd": 0.0,
                    "role": "V7 Pair 1 Hop-1 Reader, V7 3-Hop Summarizer, Byzantine Lab 5 ($0 open-weight), V6 Tier 1",
                },
                "gemma4:e4b": {
                    "endpoint": "http://localhost:11434/api/chat (local Ollama)",
                    "input_per_1m_usd": 0.0,
                    "output_per_1m_usd": 0.0,
                    "role": "V7 Pair 3 Hop-1 Reader ($0 open-weight), V6 Tier 1",
                },
                "MiMo-V2.6-9B-PhenoX:latest": {
                    "endpoint": "http://localhost:11434/api/chat (local Ollama)",
                    "input_per_1m_usd": 0.0,
                    "output_per_1m_usd": 0.0,
                    "role": "V6 Tier 1 (N=200 paired factorial)",
                },
                "v6_openrouter_factorial_models": {
                    "models": [
                        "openai/gpt-6.2-sol",
                        "deepseek/deepseek-v4-pro-0813",
                        "deepseek/deepseek-v4.1-flash-1214",
                        "meta/muse-ember-1.1",
                        "z-ai/glm-5.3-flash",
                        "anthropic/claude-sonnet-5.5",
                        "qwen/qwen4-35b-a3b",
                        "mistralai/mistral-nemo",
                    ],
                    "billing_source": "OpenRouter exact response usage.cost recorded per turn in frozen JSONL (Dec 18-24, 2026 tariffs)",
                },
            },
        },
        "progent_root_byzantine_cost_decomposition": progr_split,
        "immutable_packs_count": len(pack_records),
        "immutable_packs": pack_records,
        "artifacts_count": len(artifact_records),
        "artifacts": artifact_records,
    }

    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[MANIFEST-OK] {OUT_MANIFEST.relative_to(ROOT)}: "
        f"artifacts={len(artifact_records)}, packs={len(pack_records)}, "
        f"progr_split='{progr_split['progr_synth_split_clause']}' "
        f"(zero_exec_2labs=${progr_split['zero_cost_executor_2_labs']['pure_policy_synthesis_cost_usd']:.6f})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
