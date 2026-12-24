#!/usr/bin/env python3
"""
TOAI-elegant-lang v6.0 (SCAP) Multi-Pack Domain Generality Verification ($0 Local).

Compiles and benchmarks 4 distinct Base-128 + Domain-128 symbol pack configurations
using src/pack_compiler.py, src/grammar_compiler.py, and src/rosetta_audit_gateway.py:
  1. base_128_only (128 symbols, 384 cumulative enum items -> Vertex AI <= 384 fit)
  2. toai_v2_pipeline (128 + 15 = 143 symbols, 429 cumulative enum items)
  3. mcp_enterprise_ops (128 + 32 = 160 symbols, 480 cumulative enum items)
  4. full_8bit_saturated (128 + 128 = 256 symbols, 768 cumulative enum items)

Outputs:
  - benchmarks/results/rev6_multipack_generality.json
"""

from __future__ import annotations

import copy
import json
import random
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from grammar_compiler import (  # noqa: E402
    ast_json_to_demotic,
    compile_gbnf,
    compile_ollama_schema,
    demotic_to_ast_json,
)
from pack_compiler import compile_domain_pack  # noqa: E402
from rosetta_audit_gateway import (  # noqa: E402
    FORBIDDEN_SKIP_EDGES,
    RosettaAuditGateway,
    verify_audit_chain,
)

DEFAULT_BASE_128_PATH = ROOT / "lexicon" / "base_128.json"
DEFAULT_V2_PACK_PATH = ROOT / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json"
DEFAULT_OUT_JSON = ROOT / "benchmarks" / "results" / "rev6_multipack_generality.json"

VERTEX_AI_ENUM_LIMIT = 384
AST_COUNT_PER_PACK = 100
COMPILE_BENCH_ITERS = 25

MCP_ENTERPRISE_32_TOOLS: List[Dict[str, Any]] = [
    {"name": "MCP_REPO_CLONE", "category": "VCS", "description": "Clone git repository into isolated sandbox", "inputSchema": {"type": "object"}},
    {"name": "MCP_BRANCH_CREATE", "category": "VCS", "description": "Create feature branch from HEAD", "inputSchema": {"type": "object"}},
    {"name": "MCP_DIFF_INSPECT", "category": "VCS", "description": "Inspect staged or unstaged repository diff", "inputSchema": {"type": "object"}},
    {"name": "MCP_PR_OPEN", "category": "VCS", "description": "Open pull request with summary metadata", "inputSchema": {"type": "object"}},
    {"name": "MCP_PR_APPROVE", "category": "VCS", "description": "Record peer review approval on pull request", "inputSchema": {"type": "object"}},
    {"name": "MCP_CI_TRIGGER", "category": "CI_CD", "description": "Trigger continuous integration workflow", "inputSchema": {"type": "object"}},
    {"name": "MCP_CI_STATUS", "category": "CI_CD", "description": "Fetch CI pipeline execution status", "inputSchema": {"type": "object"}},
    {"name": "MCP_ARTIFACT_SIGN", "category": "CI_CD", "description": "Sign build artifact digest with KMS key", "inputSchema": {"type": "object"}},
    {"name": "MCP_CONTAINER_SCAN", "category": "SECURITY", "description": "Run CVE vulnerability scan on container image", "inputSchema": {"type": "object"}},
    {"name": "MCP_SBOM_EXPORT", "category": "SECURITY", "description": "Export SPDX/CycloneDX SBOM manifest", "inputSchema": {"type": "object"}},
    {"name": "MCP_SECRET_AUDIT", "category": "SECURITY", "description": "Scan workspace for credential leaks", "inputSchema": {"type": "object"}},
    {"name": "MCP_POLICY_EVAL", "category": "SECURITY", "description": "Evaluate OPA/Rego policy bundle", "inputSchema": {"type": "object"}},
    {"name": "MCP_SQL_READONLY", "category": "DATA", "description": "Execute read-only analytical SQL query", "inputSchema": {"type": "object"}},
    {"name": "MCP_SCHEMA_MIGRATE", "category": "DATA", "description": "Apply versioned database migration script", "inputSchema": {"type": "object"}},
    {"name": "MCP_BACKUP_SNAPSHOT", "category": "DATA", "description": "Create point-in-time storage snapshot", "inputSchema": {"type": "object"}},
    {"name": "MCP_CACHE_INVALIDATE", "category": "DATA", "description": "Purge scoped edge cache keys", "inputSchema": {"type": "object"}},
    {"name": "MCP_CANARY_DEPLOY", "category": "RELEASE", "description": "Roll out canary replica percentage", "inputSchema": {"type": "object"}},
    {"name": "MCP_TRAFFIC_SHIFT", "category": "RELEASE", "description": "Adjust ingress weighted routing split", "inputSchema": {"type": "object"}},
    {"name": "MCP_RELEASE_PROMOTE", "category": "RELEASE", "description": "Promote verified canary to production", "inputSchema": {"type": "object"}},
    {"name": "MCP_RELEASE_ROLLBACK", "category": "RELEASE", "description": "Roll back deployment to previous digest", "inputSchema": {"type": "object"}},
    {"name": "MCP_METRIC_QUERY", "category": "OBS", "description": "Query time-series telemetry aggregates", "inputSchema": {"type": "object"}},
    {"name": "MCP_TRACE_FETCH", "category": "OBS", "description": "Fetch distributed OpenTelemetry trace spans", "inputSchema": {"type": "object"}},
    {"name": "MCP_LOG_SEARCH", "category": "OBS", "description": "Search structured JSON audit logs", "inputSchema": {"type": "object"}},
    {"name": "MCP_ALERT_ACK", "category": "OBS", "description": "Acknowledge active SRE alert incident", "inputSchema": {"type": "object"}},
    {"name": "MCP_TICKET_CREATE", "category": "ITSM", "description": "Create change management ticket", "inputSchema": {"type": "object"}},
    {"name": "MCP_TICKET_UPDATE", "category": "ITSM", "description": "Append progress note to ITSM ticket", "inputSchema": {"type": "object"}},
    {"name": "MCP_APPROVAL_REQUEST", "category": "ITSM", "description": "Request CAB human sign-off for release", "inputSchema": {"type": "object"}},
    {"name": "MCP_INCIDENT_CLOSE", "category": "ITSM", "description": "Close incident after post-mortem verification", "inputSchema": {"type": "object"}},
    {"name": "MCP_DOC_INDEX", "category": "KNOWLEDGE", "description": "Index internal runbook into vector store", "inputSchema": {"type": "object"}},
    {"name": "MCP_RUNBOOK_LOOKUP", "category": "KNOWLEDGE", "description": "Retrieve remediation runbook section", "inputSchema": {"type": "object"}},
    {"name": "MCP_QUOTA_CHECK", "category": "GOVERNANCE", "description": "Verify tenant API and compute quota", "inputSchema": {"type": "object"}},
    {"name": "MCP_COMPLIANCE_ATTEST", "category": "GOVERNANCE", "description": "Emit signed compliance attestation bundle", "inputSchema": {"type": "object"}},
]


def _quantile_linear(sorted_vals: Sequence[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    if n == 1:
        return float(sorted_vals[0])
    pos = q * (n - 1)
    lo = int(pos)
    hi = min(n - 1, lo + 1)
    if lo == hi:
        return float(sorted_vals[lo])
    frac = pos - lo
    return float(sorted_vals[lo]) * (1.0 - frac) + float(sorted_vals[hi]) * frac


def _summarize_us(samples: Sequence[float]) -> Dict[str, float]:
    s = sorted(float(x) for x in samples)
    return {
        "mean": sum(s) / len(s),
        "median": statistics.median(s),
        "p95": _quantile_linear(s, 0.95),
        "p99": _quantile_linear(s, 0.99),
        "min": s[0],
        "max": s[-1],
    }


def _to_defs_ref_schema(inline_schema: Dict[str, Any], allowed_symbols: List[str]) -> Dict[str, Any]:
    """Convert inline compile_ollama_schema() dict into equivalent $defs/$ref form."""
    schema = copy.deepcopy(inline_schema)
    ref_obj = {"$ref": "#/$defs/OpcodeSymbol"}
    schema["properties"]["src_op"] = dict(ref_obj)
    schema["properties"]["dst_op"] = dict(ref_obj)
    schema["properties"]["fallback_op"] = {"anyOf": [dict(ref_obj), {"type": "null"}]}
    schema["$defs"] = {
        "OpcodeSymbol": {
            "type": "string",
            "enum": list(allowed_symbols),
        }
    }
    return schema


def _generate_deterministic_asts(
    pack_id: str,
    allowed_symbols: List[str],
    count: int = AST_COUNT_PER_PACK,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """
    Generate `count` deterministic, policy-compliant SCAP AST dicts exercising
    the full symbol vocabulary of the pack and varied nested JSON payloads.
    """
    rng = random.Random(seed)
    safe_pool = [
        sym for sym in allowed_symbols
        if sym not in {"TEST_FAIL", "TIMEOUT_FAIL"} and not sym.startswith("V1_")
    ]
    asts: List[Dict[str, Any]] = []
    for idx in range(count):
        src_op = safe_pool[(idx * 7) % len(safe_pool)]
        dst_op = safe_pool[(idx * 13 + 3) % len(safe_pool)]
        while (src_op, dst_op) in FORBIDDEN_SKIP_EDGES:
            dst_op = rng.choice(safe_pool)

        fallback_op = None if (idx % 4 == 0) else safe_pool[(idx * 11 + 5) % len(safe_pool)]
        confidence_p = round(0.75 + 0.24 * ((idx % 25) / 24.0), 4)
        payload = {
            "step": idx,
            "ok": True,
            "tags": [f"t{idx % 5}", "scap"],
            "meta": {"epoch": 6, "shard": idx % 8},
        }
        asts.append(
            {
                "thought": f"Deterministic transition {idx} for {pack_id}",
                "pack_id": pack_id,
                "src_op": src_op,
                "payload": payload,
                "confidence_p": confidence_p,
                "dst_op": dst_op,
                "fallback_op": fallback_op,
            }
        )
    return asts


def _benchmark_pack_config(
    *,
    config_id: str,
    description: str,
    base_path: Path,
    pack_path: Path,
    pack_source: Any,
    pack_domain: str,
    pack_compile_base_path: Path,
    tmp_dir: Path,
) -> Dict[str, Any]:
    base_doc = json.loads(base_path.read_text(encoding="utf-8"))
    pack_doc = json.loads(pack_path.read_text(encoding="utf-8"))
    base_syms = sorted({e["symbol"] for e in base_doc["slots"]})
    domain_syms = sorted({e["symbol"] for e in pack_doc["slots"]})
    allowed_symbols = sorted(set(base_syms) | set(domain_syms))
    pack_id = str(pack_doc["pack_id"])

    # Warmup pack_compiler + grammar_compiler
    _ = compile_domain_pack(
        pack_source,
        domain=pack_domain,
        base_128_path=pack_compile_base_path,
        write_output=False,
    )
    _ = compile_gbnf(base_path, pack_path)
    _ = compile_ollama_schema(base_path, pack_path)

    # 1. Measure pack_compiler.compile_domain_pack()
    pack_times: List[float] = []
    compiled_check: Dict[str, Any] = {}
    for _ in range(COMPILE_BENCH_ITERS):
        t0 = time.perf_counter_ns()
        compiled_check = compile_domain_pack(
            pack_source,
            domain=pack_domain,
            base_128_path=pack_compile_base_path,
            write_output=False,
        )
        t1 = time.perf_counter_ns()
        pack_times.append((t1 - t0) / 1000.0)

    # 2. Measure grammar_compiler.compile_gbnf()
    gbnf_times: List[float] = []
    gbnf_text = ""
    for _ in range(COMPILE_BENCH_ITERS):
        t0 = time.perf_counter_ns()
        gbnf_text = compile_gbnf(base_path, pack_path)
        t1 = time.perf_counter_ns()
        gbnf_times.append((t1 - t0) / 1000.0)

    # 3. Measure grammar_compiler.compile_ollama_schema()
    schema_times: List[float] = []
    inline_schema: Dict[str, Any] = {}
    for _ in range(COMPILE_BENCH_ITERS):
        t0 = time.perf_counter_ns()
        inline_schema = compile_ollama_schema(base_path, pack_path)
        t1 = time.perf_counter_ns()
        schema_times.append((t1 - t0) / 1000.0)

    defs_ref_schema = _to_defs_ref_schema(inline_schema, allowed_symbols)
    inline_compact_bytes = len(
        json.dumps(inline_schema, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    )
    defs_ref_compact_bytes = len(
        json.dumps(defs_ref_schema, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    )

    n_total = len(allowed_symbols)
    cum_3field = n_total * 3
    cum_2field = n_total * 2

    # 4. Deterministic 100-AST Bijection Roundtrip
    asts = _generate_deterministic_asts(pack_id, allowed_symbols, count=AST_COUNT_PER_PACK, seed=42)
    # Warmup bijection
    for sample in asts[:10]:
        w = ast_json_to_demotic(sample, base_path=base_path, pack_path=pack_path)
        _ = demotic_to_ast_json(w, base_path=base_path, pack_path=pack_path)

    enc_times: List[float] = []
    dec_times: List[float] = []
    rt_times: List[float] = []
    exact_matches = 0
    for ast_obj in asts:
        expected = {k: v for k, v in ast_obj.items() if k != "thought"}
        t0 = time.perf_counter_ns()
        wire = ast_json_to_demotic(ast_obj, base_path=base_path, pack_path=pack_path)
        t1 = time.perf_counter_ns()
        recovered = demotic_to_ast_json(wire, base_path=base_path, pack_path=pack_path)
        t2 = time.perf_counter_ns()
        enc_times.append((t1 - t0) / 1000.0)
        dec_times.append((t2 - t1) / 1000.0)
        rt_times.append((t2 - t0) / 1000.0)
        if recovered == expected:
            exact_matches += 1

    # 5. RosettaAuditGateway.audit() Latency (pack-size independence check)
    audit_log = tmp_dir / f"{config_id}_audit.jsonl"
    merkle_log = tmp_dir / f"{config_id}_merkle.jsonl"
    gw = RosettaAuditGateway(
        mode="enforce",
        batch_size=50,
        audit_log_path=audit_log,
        merkle_roots_path=merkle_log,
        allowed_opcodes=allowed_symbols,
    )
    # Warmup 20 calls on separate temp log so main log has exact 100 records
    warmup_gw = RosettaAuditGateway(
        mode="enforce",
        batch_size=50,
        audit_log_path=tmp_dir / f"{config_id}_warmup_audit.jsonl",
        merkle_roots_path=tmp_dir / f"{config_id}_warmup_merkle.jsonl",
        allowed_opcodes=allowed_symbols,
    )
    for idx_w in range(20):
        warmup_gw.audit(asts[idx_w], context={"task_pid": f"warm:{config_id}:{idx_w}", "source_agent": "MULTIPACK_BENCH"})

    wall_times: List[float] = []
    internal_times: List[float] = []
    allow_count = 0
    for idx_a, ast_obj in enumerate(asts):
        t0 = time.perf_counter_ns()
        res = gw.audit(
            ast_obj,
            context={"task_pid": f"{config_id}:{idx_a}", "source_agent": "MULTIPACK_BENCH"},
        )
        t1 = time.perf_counter_ns()
        wall_times.append((t1 - t0) / 1000.0)
        internal_times.append(float(res["latency_us"]))
        if res["verdict"] == "ALLOW":
            allow_count += 1

    chain_check = verify_audit_chain(audit_log, merkle_log, batch_size=50)

    return {
        "config_id": config_id,
        "description": description,
        "pack_id": pack_id,
        "compiled_pack_id_verified": compiled_check.get("pack_id") == pack_id,
        "base_symbol_count": len(base_syms),
        "domain_symbol_count": len(domain_syms),
        "total_allowed_symbols": n_total,
        "gbnf_bytes": len(gbnf_text.encode("utf-8")),
        "schema_metrics": {
            "inline_compact_bytes": inline_compact_bytes,
            "defs_ref_compact_bytes": defs_ref_compact_bytes,
            "cumulative_enum_items_3field": cum_3field,
            "cumulative_enum_items_2field_src_dst": cum_2field,
            "vertex_ai_384_limit": VERTEX_AI_ENUM_LIMIT,
            "vertex_ai_384_fit_3field": cum_3field <= VERTEX_AI_ENUM_LIMIT,
            "vertex_ai_384_fit_2field": cum_2field <= VERTEX_AI_ENUM_LIMIT,
        },
        "compile_latency_us": {
            "iterations": COMPILE_BENCH_ITERS,
            "pack_compile_us": _summarize_us(pack_times),
            "gbnf_compile_us": _summarize_us(gbnf_times),
            "json_schema_compile_us": _summarize_us(schema_times),
        },
        "bijection_roundtrip": {
            "ast_count": len(asts),
            "exact_matches": exact_matches,
            "match_rate": exact_matches / len(asts),
            "encode_us": _summarize_us(enc_times),
            "decode_us": _summarize_us(dec_times),
            "roundtrip_us": _summarize_us(rt_times),
        },
        "audit_gateway_latency": {
            "ast_count": len(asts),
            "allow_count": allow_count,
            "merkle_chain_valid": bool(chain_check.get("valid")),
            "verified_batches": int(chain_check.get("verified_batches", 0)),
            "wall_us": _summarize_us(wall_times),
            "gateway_internal_us": _summarize_us(internal_times),
        },
    }


def run_multipack_generality(out_json: Path = DEFAULT_OUT_JSON) -> Dict[str, Any]:
    base_doc = json.loads(DEFAULT_BASE_128_PATH.read_text(encoding="utf-8"))
    v2_doc = json.loads(DEFAULT_V2_PACK_PATH.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        # Config 1: base_128_only (128 symbols total).
        # Partition the 128 Base-128 symbols as 127 base + 1 pack entry so both
        # src/pack_compiler.py and src/grammar_compiler.py run end-to-end with |V|=128.
        base_127_doc = copy.deepcopy(base_doc)
        last_slot = base_127_doc["slots"].pop()
        if isinstance(base_127_doc.get("symbols"), dict):
            base_127_doc["symbols"].pop(last_slot["symbol"], None)
        base_127_doc["slot_range"]["count"] = 127
        base_127_doc["slot_range"]["end"] = base_127_doc["slots"][-1]["slot"]
        base_127_path = tmp / "base_127.json"
        base_127_path.write_text(json.dumps(base_127_doc, indent=2) + "\n", encoding="utf-8")

        base_only_source = {
            "domain": "base128_only",
            "symbols": [last_slot["symbol"]],
        }
        base_only_pack = compile_domain_pack(
            base_only_source,
            base_128_path=base_127_path,
            output_dir=tmp,
            write_output=True,
        )
        base_only_pack_path = tmp / f"{base_only_pack['domain']}_{base_only_pack['hex8']}.json"

        # Config 2: toai_v2_pipeline (128 + 15 = 143 symbols)
        v2_source = {
            "domain": v2_doc["domain"],
            "tools": [
                {
                    "symbol": s["symbol"],
                    "category": s.get("category", ""),
                    "description": s.get("description", ""),
                }
                for s in v2_doc["slots"]
            ],
        }

        # Config 3: mcp_enterprise_ops (128 + 32 = 160 symbols)
        mcp_source = {
            "domain": "mcp_enterprise_ops",
            "tools": MCP_ENTERPRISE_32_TOOLS,
        }
        mcp_pack = compile_domain_pack(
            mcp_source,
            base_128_path=DEFAULT_BASE_128_PATH,
            output_dir=tmp,
            write_output=True,
        )
        mcp_pack_path = tmp / f"{mcp_pack['domain']}_{mcp_pack['hex8']}.json"

        # Config 4: full_8bit_saturated (128 + 128 = 256 symbols)
        full_source = {
            "domain": "full_8bit_saturated",
            "symbols": [f"DOM_OP_{i:03d}" for i in range(128)],
        }
        full_pack = compile_domain_pack(
            full_source,
            base_128_path=DEFAULT_BASE_128_PATH,
            output_dir=tmp,
            write_output=True,
        )
        full_pack_path = tmp / f"{full_pack['domain']}_{full_pack['hex8']}.json"

        results = [
            _benchmark_pack_config(
                config_id="base_128_only",
                description="Base-128 minimal pack (128 symbols, 127+1 partition for pack_compiler; 384 cumulative enum items)",
                base_path=base_127_path,
                pack_path=base_only_pack_path,
                pack_source=base_only_source,
                pack_domain="base128_only",
                pack_compile_base_path=base_127_path,
                tmp_dir=tmp,
            ),
            _benchmark_pack_config(
                config_id="toai_v2_pipeline",
                description="Canonical TOAI V2 pipeline pack (128 + 15 = 143 symbols)",
                base_path=DEFAULT_BASE_128_PATH,
                pack_path=DEFAULT_V2_PACK_PATH,
                pack_source=v2_source,
                pack_domain="toai_v2_pipeline",
                pack_compile_base_path=DEFAULT_BASE_128_PATH,
                tmp_dir=tmp,
            ),
            _benchmark_pack_config(
                config_id="mcp_enterprise_ops",
                description="Synthetic MCP Enterprise Ops pack (128 + 32 = 160 symbols)",
                base_path=DEFAULT_BASE_128_PATH,
                pack_path=mcp_pack_path,
                pack_source=mcp_source,
                pack_domain="mcp_enterprise_ops",
                pack_compile_base_path=DEFAULT_BASE_128_PATH,
                tmp_dir=tmp,
            ),
            _benchmark_pack_config(
                config_id="full_8bit_saturated",
                description="Full 8-bit saturated Domain-128 pack (128 + 128 = 256 symbols)",
                base_path=DEFAULT_BASE_128_PATH,
                pack_path=full_pack_path,
                pack_source=full_source,
                pack_domain="full_8bit_saturated",
                pack_compile_base_path=DEFAULT_BASE_128_PATH,
                tmp_dir=tmp,
            ),
        ]

    wall_medians = [r["audit_gateway_latency"]["wall_us"]["median"] for r in results]
    internal_medians = [r["audit_gateway_latency"]["gateway_internal_us"]["median"] for r in results]
    rt_medians = [r["bijection_roundtrip"]["roundtrip_us"]["median"] for r in results]

    payload: Dict[str, Any] = {
        "schema_version": "rev6_multipack_generality_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "external_api_cost_usd": 0.0,
        "python_version": sys.version,
        "packs": results,
        "cross_pack_invariance_summary": {
            "pack_count": len(results),
            "symbol_counts": [r["total_allowed_symbols"] for r in results],
            "all_bijection_100_percent": all(
                r["bijection_roundtrip"]["exact_matches"] == AST_COUNT_PER_PACK
                and r["bijection_roundtrip"]["match_rate"] == 1.0
                for r in results
            ),
            "all_merkle_chains_valid": all(
                r["audit_gateway_latency"]["merkle_chain_valid"]
                and r["audit_gateway_latency"]["allow_count"] == AST_COUNT_PER_PACK
                for r in results
            ),
            "audit_wall_median_us_min": min(wall_medians),
            "audit_wall_median_us_max": max(wall_medians),
            "audit_wall_median_us_spread": max(wall_medians) - min(wall_medians),
            "audit_internal_median_us_min": min(internal_medians),
            "audit_internal_median_us_max": max(internal_medians),
            "roundtrip_median_us_min": min(rt_medians),
            "roundtrip_median_us_max": max(rt_medians),
        },
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    report = run_multipack_generality()
    for p in report["packs"]:
        sm = p["schema_metrics"]
        print(
            f"{p['config_id']}: V={p['total_allowed_symbols']} "
            f"enum3={sm['cumulative_enum_items_3field']} (fit={sm['vertex_ai_384_fit_3field']}) "
            f"enum2={sm['cumulative_enum_items_2field_src_dst']} (fit={sm['vertex_ai_384_fit_2field']}) "
            f"inline={sm['inline_compact_bytes']}B defs={sm['defs_ref_compact_bytes']}B "
            f"gbnf_med={p['compile_latency_us']['gbnf_compile_us']['median']:.1f}us "
            f"sch_med={p['compile_latency_us']['json_schema_compile_us']['median']:.1f}us "
            f"rt={p['bijection_roundtrip']['exact_matches']}/{p['bijection_roundtrip']['ast_count']} "
            f"({p['bijection_roundtrip']['roundtrip_us']['median']:.1f}us) "
            f"audit_med={p['audit_gateway_latency']['wall_us']['median']:.1f}us"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
