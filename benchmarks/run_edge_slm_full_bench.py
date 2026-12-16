#!/usr/bin/env python3
"""TOAI-elegant-lang v6.0 full edge-SLM benchmark (4 conditions x N turns)."""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from grammar_compiler import ast_json_to_demotic, compile_ollama_schema
from rosetta_audit_gateway import RosettaAuditGateway


def resolve_ollama_base_url() -> str:
    for key in ("OLLAMA_BASE_URL", "OLLAMA_HOST"):
        val = os.environ.get(key, "").strip()
        if val:
            return val.rstrip("/")
    env_path = ROOT.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() in ("OLLAMA_BASE_URL", "OLLAMA_HOST") and v.strip():
                return v.strip().strip('"').strip("'").rstrip("/")
    raise RuntimeError("OLLAMA_BASE_URL or OLLAMA_HOST must be set via env or .env")


def http_post_json(url: str, payload: dict, timeout: int = 180) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_prompt(condition: str, turn_idx: int, pack_id: str) -> str:
    scenarios = [
        ("DEV", "QA", "exit_code=0, tests=44 passed, ready for QA verification"),
        ("QA", "SECURITY_AUDIT", "exit_code=0, all checks passed, proceed to audit"),
        ("QA", "DEV", "exit_code=1, unit test failed, return to dev for fix"),
        ("SECURITY_AUDIT", "ARTICLE_SYNTHESIS", "exit_code=0, zero vuln found"),
        ("SECURITY_AUDIT", "HOLD_FOR_HUMAN", "confidence low, require human gate"),
    ]
    src_s, dst_s, note = scenarios[turn_idx % len(scenarios)]
    if condition == "json_free":
        return (
            f"Turn {turn_idx}. Emit ONLY a compact JSON object with keys "
            f"pack_id, src_op, dst_op, confidence_p, payload for transition "
            f"{src_s} -> {dst_s} ({note}). pack_id={pack_id}."
        )
    if condition == "json_schema":
        return (
            f"Turn {turn_idx}. Transition {src_s} -> {dst_s} ({note}). "
            f"Use pack_id={pack_id}."
        )
    if condition == "toai_v5_free":
        return (
            f"Turn {turn_idx}. Output ONLY one TOAI Demotic line: "
            f"{pack_id} :: {src_s} -> {dst_s} [p:0.92] ({note})."
        )
    return (
        f"Turn {turn_idx}. Think briefly in thought field, then output exact "
        f"transition {src_s} -> {dst_s} ({note}) with pack_id={pack_id}, "
        f"confidence_p between 0.0 and 1.0, fallback_op HOLD_FOR_HUMAN or null."
    )


def run_benchmark(model: str, turns: int = 50) -> None:
    base_url = resolve_ollama_base_url()
    chat_url = base_url + "/api/chat"
    base_path = ROOT / "lexicon" / "base_128.json"
    pack_path = ROOT / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json"
    pack_data = json.loads(pack_path.read_text(encoding="utf-8"))
    pack_id = pack_data["pack_id"]
    schema = compile_ollama_schema(base_path, pack_path)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "benchmarks" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_path = out_dir / f"edge_slm_full_bench_{ts}.jsonl"
    turns_path = out_dir / f"edge_slm_full_bench_{ts}_turns.jsonl"
    audit_tmp = out_dir / f"edge_slm_full_bench_{ts}_audit.jsonl"
    roots_tmp = out_dir / f"edge_slm_full_bench_{ts}_roots.jsonl"

    gateway = RosettaAuditGateway(
        mode="shadow",
        batch_size=50,
        audit_log_path=audit_tmp,
        merkle_roots_path=roots_tmp,
    )

    conditions = ["json_free", "json_schema", "toai_v5_free", "toai_v6_cfg"]
    summaries = []

    for cond in conditions:
        syntax_err = 0
        exec_pass = 0
        eval_count_sum = 0
        eval_dur_sum = 0
        prompt_dur_sum = 0
        audit_latencies = []

        for t in range(turns):
            prompt = build_prompt(cond, t, pack_id)
            req_body = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "keep_alive": "5m",
                "options": {"num_predict": 512, "temperature": 0.0},
            }
            if "qwen3" in model.lower():
                req_body["think"] = False
            if cond in ("json_schema", "toai_v6_cfg"):
                req_body["format"] = schema

            t0 = time.perf_counter_ns()
            res = http_post_json(chat_url, req_body)
            wall_ns = time.perf_counter_ns() - t0

            content = res.get("message", {}).get("content", "")
            ec = int(res.get("eval_count", 0) or 0)
            ed = int(res.get("eval_duration", 0) or 0)
            pd = int(res.get("prompt_eval_duration", 0) or 0)
            eval_count_sum += ec
            eval_dur_sum += ed
            prompt_dur_sum += pd

            ok_syntax = False
            ok_exec = False
            audit_us = None

            try:
                if cond == "toai_v5_free":
                    ok_syntax = bool(content.strip()) and ("->" in content)
                    ok_exec = ok_syntax and (pack_id in content)
                else:
                    obj = json.loads(content)
                    ok_syntax = isinstance(obj, dict)
                    if cond == "toai_v6_cfg":
                        wire = ast_json_to_demotic(obj, base_path=base_path, pack_path=pack_path)
                        ok_exec = bool(wire)
                        audit_res = gateway.audit(
                            obj,
                            context={
                                "task_pid": f"BENCH_{t}",
                                "source_agent": model,
                                "model_id": model,
                            },
                        )
                        audit_us = audit_res.get("latency_us")
                        if audit_us is not None:
                            audit_latencies.append(audit_us)
                    else:
                        ok_exec = ok_syntax and all(
                            k in obj for k in ("src_op", "dst_op", "confidence_p")
                        )
            except Exception:
                ok_syntax = False
                ok_exec = False

            if not ok_syntax:
                syntax_err += 1
            if ok_exec:
                exec_pass += 1

            turn_rec = {
                "condition": cond,
                "turn": t,
                "model": model,
                "ok_syntax": ok_syntax,
                "ok_exec": ok_exec,
                "eval_count": ec,
                "eval_duration_ns": ed,
                "prompt_eval_duration_ns": pd,
                "wall_ns": wall_ns,
                "audit_latency_us": audit_us,
            }
            with turns_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(turn_rec, ensure_ascii=True) + "\n")

        summary = {
            "model": model,
            "condition": cond,
            "total_turns": turns,
            "syntax_error_count": syntax_err,
            "exec_pass_count": exec_pass,
            "eval_count": eval_count_sum,
            "eval_duration_ns": eval_dur_sum,
            "prompt_eval_duration_ns": prompt_dur_sum,
            "audit_latency_us_min": min(audit_latencies) if audit_latencies else None,
            "audit_latency_us_max": max(audit_latencies) if audit_latencies else None,
        }
        summaries.append(summary)
        with summary_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(summary, ensure_ascii=True) + "\n")

    print(json.dumps({"summary_path": str(summary_path), "summaries": summaries}, indent=2))


if __name__ == "__main__":
    target_model = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5:3b"
    target_turns = int(sys.argv[2]) if len(sys.argv) > 2 else 50
    run_benchmark(target_model, target_turns)
