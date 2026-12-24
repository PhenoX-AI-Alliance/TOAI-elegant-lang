#!/usr/bin/env python3
"""
TOAI-elegant-lang v6.0 (SCAP) Rev 7 Extended Cross-Provider CFG Compiler Sweep.

Addresses Official Agent Review 3 Weakness 4 & Question 4:
  (a) Auto-selects 2 additional independent providers supporting OpenRouter
      structured_outputs / response_format (priority: Qwen + Mistral; fallback:
      Meta/Cohere/xAI) via $0 GET /v1/models and probes 128x3 (384), 129x3 (387),
      143x3 (429), and 256x3 (768) with max_tokens=32.
  (b) Complements the 4 existing comparison stacks (Local Ollama Gemma4-26B,
      Gemini API gemini-3.5-flash-lite, OpenRouter openai/gpt-6-luna,
      OpenRouter deepseek/deepseek-v4.1-flash-1214) at the exact boundary points
      128x3 (384) and 129x3 (387).
  (c) Combines rev5_cfg_compiler_sweep.json + Rev 7 probes into a complete
      7-stack (8-model) matrix under a strict <= $0.05 USD budget cap.

Outputs:
  - benchmarks/results/rev7_cfg_extended_sweep.json
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
BENCH_DIR = ROOT / "benchmarks"
RESULTS_DIR = BENCH_DIR / "results"
for _p in (str(SRC_DIR), str(BENCH_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from grammar_compiler import compile_ollama_schema  # noqa: E402
from run_scap_deep_bench import (  # noqa: E402
    _format_http_exception,
    fetch_openrouter_supported_parameters,
    filter_openrouter_fixed_options,
    resolve_gemini_api_key,
    resolve_gemini_base_url,
    resolve_openrouter_api_key,
    resolve_openrouter_base_url,
)
from sweep_cfg_compiler_limits import (  # noqa: E402
    MAX_TOKENS_PROBE,
    SweepBudgetTracker,
    ULTRA_SHORT_PROMPT,
    _extract_openrouter_error_detail,
    build_scap_probe_schema,
    build_symbol_pool,
    probe_gemini_schema,
    probe_local_ollama_schema,
    probe_openrouter_schema,
)

MAX_EXTERNAL_CALLS_REV7 = 22
MAX_COST_USD_REV7 = 0.05
REV7_BOUNDARY_ENUM_NS = (128, 129)
REV7_FULL_ENUM_NS = (128, 129, 143, 256)

_EXCLUDED_MODEL_TOKENS = (":batch", ":tee", ":free", ":extended", "-vl-", "voxtral", "coder")


def fetch_openrouter_catalog(base_url: str, api_key: str) -> List[Dict[str, Any]]:
    """Fetch full OpenRouter /models catalog via $0 GET."""
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/models",
        headers={"Authorization": f"Bearer {api_key}"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        doc = json.loads(resp.read().decode("utf-8"))
    return list(doc.get("data") or [])


def _price_score(model_obj: Dict[str, Any]) -> float:
    pricing = model_obj.get("pricing") or {}
    try:
        p_in = float(pricing.get("prompt") or 1.0)
        p_out = float(pricing.get("completion") or 1.0)
    except Exception:
        return 1e9
    if p_in < 0 or p_out < 0:
        return 1e9
    return p_in + 0.25 * p_out


def select_provider_candidates(
    catalog: List[Dict[str, Any]],
    prefixes: Tuple[str, ...],
) -> List[Dict[str, Any]]:
    """Select low-cost current text models supporting structured_outputs + response_format."""
    out: List[Dict[str, Any]] = []
    for m in catalog:
        mid = str(m.get("id") or "")
        if not any(mid.startswith(pref) for pref in prefixes):
            continue
        if any(tok in mid.lower() for tok in _EXCLUDED_MODEL_TOKENS):
            continue
        sp = set(m.get("supported_parameters") or [])
        if "structured_outputs" not in sp or "response_format" not in sp:
            continue
        out.append({
            "model_id": mid,
            "supported_parameters": sorted(sp),
            "pricing": m.get("pricing") or {},
            "score": _price_score(m),
        })
    out.sort(key=lambda item: (item["score"], item["model_id"]))
    return out


def probe_openrouter_flex(
    *,
    tracker: SweepBudgetTracker,
    openrouter_url: str,
    headers: Dict[str, str],
    model: str,
    supported_params: Optional[frozenset[str]],
    base_symbols: List[str],
    enum_n: int,
    experiment_tag: str,
) -> Dict[str, Any]:
    """Probe OpenRouter model with strict=False response_format without forcing reasoning."""
    tracker.check_can_call(is_external=True)
    symbols = build_symbol_pool(enum_n, base_symbols)
    schema, total_enum_items, compact_bytes = build_scap_probe_schema(
        symbols,
        use_defs=False,
        num_enum_fields=3,
        payload_depth=1,
    )
    fixed_opts, _ = filter_openrouter_fixed_options(
        {"temperature": 0.0, "seed": 42, "max_tokens": MAX_TOKENS_PROBE},
        supported_params,
    )
    req_body: Dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": ULTRA_SHORT_PROMPT}],
        **fixed_opts,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": schema["title"],
                "strict": False,
                "schema": schema,
            },
        },
        "provider": {"require_parameters": True},
    }
    if supported_params is not None and "reasoning_effort" in supported_params:
        req_body["reasoning"] = {"effort": "none"}

    req = urllib.request.Request(
        openrouter_url,
        data=json.dumps(req_body).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )

    http_status = 0
    error_msg: Optional[str] = None
    routed_provider: Optional[str] = None
    cost_usd = 0.0
    prompt_tokens = 0
    completion_tokens = 0
    t0 = time.perf_counter_ns()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            http_status = int(resp.status)
            res = json.loads(resp.read().decode("utf-8"))
        usage = res.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens", 0) or 0)
        completion_tokens = int(usage.get("completion_tokens", 0) or 0)
        raw_cost = usage.get("cost")
        cost_usd = float(raw_cost) if raw_cost is not None else 0.0
        routed_provider = str(res.get("provider")) if res.get("provider") else None
    except urllib.error.HTTPError as exc:
        http_status = int(exc.code)
        raw_err = exc.read().decode("utf-8", errors="replace")
        error_msg, routed_provider = _extract_openrouter_error_detail(http_status, raw_err)
    except Exception as exc:
        http_status = -1
        error_msg = _format_http_exception(exc)
    wall_ms = (time.perf_counter_ns() - t0) / 1_000_000.0

    entry = {
        "experiment": experiment_tag,
        "provider": "openrouter",
        "model": model,
        "reasoning_effort": "none" if "reasoning" in req_body else "omitted",
        "schema_format": "inline",
        "enum_n": enum_n,
        "num_enum_fields": 3,
        "total_enum_items": total_enum_items,
        "payload_depth": 1,
        "schema_compact_bytes": compact_bytes,
        "http_status": http_status,
        "compiled_ok": http_status == 200,
        "routed_provider": routed_provider,
        "error_message": error_msg,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": cost_usd,
        "wall_ms": wall_ms,
    }
    tracker.record(entry, is_external=True)
    return entry


def _probe_provider_group(
    *,
    group_label: str,
    candidates: List[Dict[str, Any]],
    tracker: SweepBudgetTracker,
    openrouter_url: str,
    headers: Dict[str, str],
    base_symbols: List[str],
) -> Dict[str, Any]:
    """Probe candidates in priority order across [128, 129, 143, 256] until one succeeds cleanly."""
    attempts: List[Dict[str, Any]] = []
    for cand in candidates[:4]:
        mid = cand["model_id"]
        sp = frozenset(cand["supported_parameters"])
        probes: List[Dict[str, Any]] = []
        routing_failed = False
        for enum_n in REV7_FULL_ENUM_NS:
            res = probe_openrouter_flex(
                tracker=tracker,
                openrouter_url=openrouter_url,
                headers=headers,
                model=mid,
                supported_params=sp,
                base_symbols=base_symbols,
                enum_n=enum_n,
                experiment_tag=f"rev7_additional_{group_label}",
            )
            probes.append(res)
            # If the very first call (384) fails due to OpenRouter routing/404/429 (not 400 schema), try next candidate
            if enum_n == 128 and res["http_status"] in (404, 429, -1):
                routing_failed = True
                break
        attempts.append({
            "model_id": mid,
            "pricing": cand["pricing"],
            "probes": probes,
            "routing_failed": routing_failed,
        })
        if not routing_failed and len(probes) == len(REV7_FULL_ENUM_NS):
            return {
                "group": group_label,
                "selected_model": mid,
                "pricing": cand["pricing"],
                "probes": probes,
                "fallback_attempts": attempts,
            }
    raise RuntimeError(f"All candidates failed routing for {group_label}: {attempts}")


def _build_full_7_stack_matrix(
    rev5_doc: Dict[str, Any],
    complement_probes: List[Dict[str, Any]],
    add1: Dict[str, Any],
    add2: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Build consolidated 7-stack (8-model) matrix across 384, 387, 429, 768 items."""
    by_model_items: Dict[str, Dict[int, Dict[str, Any]]] = {}

    def _register(entry: Dict[str, Any]) -> None:
        mid = str(entry.get("model") or "")
        items = int(entry.get("total_enum_items") or 0)
        if not mid or items not in (384, 387, 429, 768):
            return
        if entry.get("schema_format") != "inline" or entry.get("num_enum_fields") != 3:
            return
        by_model_items.setdefault(mid, {})[items] = {
            "http_status": entry["http_status"],
            "compiled_ok": entry["compiled_ok"],
            "routed_provider": entry.get("routed_provider"),
            "schema_compact_bytes": entry.get("schema_compact_bytes"),
            "cost_usd": entry.get("cost_usd", 0.0),
        }

    for p in rev5_doc["haiku_5_5_enum_cardinality_sweep"]["inline"]["probes"]:
        _register(p)
    for p in rev5_doc["sonnet_5_5_boundary_confirmation"]:
        _register(p)
    for p in rev5_doc["cross_provider_comparison_143x3_and_256x3"]["probes"]:
        _register(p)
    for p in complement_probes:
        _register(p)
    for p in add1["probes"]:
        _register(p)
    for p in add2["probes"]:
        _register(p)

    ordered_specs = [
        ("Stack 1: Vertex AI Anthropic", "anthropic/claude-haiku-5.5"),
        ("Stack 1: Vertex AI Anthropic", "anthropic/claude-sonnet-5.5"),
        ("Stack 2: Local Ollama GBNF", "Gemma4-26B-PhenoX:latest"),
        ("Stack 3: Google Gemini API", "gemini-3.5-flash-lite"),
        ("Stack 4: OpenAI via OpenRouter", "openai/gpt-6-luna"),
        ("Stack 5: DeepSeek via OpenRouter", "deepseek/deepseek-v4.1-flash-1214"),
        ("Stack 6: Qwen via OpenRouter", add1["selected_model"]),
        ("Stack 7: Mistral via OpenRouter", add2["selected_model"]),
    ]
    matrix: List[Dict[str, Any]] = []
    for stack_name, mid in ordered_specs:
        cells = by_model_items.get(mid, {})
        matrix.append({
            "stack": stack_name,
            "model_id": mid,
            "points": {str(k): cells.get(k) for k in (384, 387, 429, 768)},
        })
    return matrix


def main() -> int:
    base_path = ROOT / "lexicon" / "base_128.json"
    pack_path = ROOT / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json"
    base_symbols = list(compile_ollama_schema(base_path, pack_path)["properties"]["src_op"]["enum"])
    if len(base_symbols) != 143:
        raise RuntimeError(f"Expected 143 symbols, got {len(base_symbols)}")

    or_key = resolve_openrouter_api_key()
    or_base = resolve_openrouter_base_url()
    or_chat_url = f"{or_base}/chat/completions"
    or_headers = {
        "Authorization": f"Bearer {or_key}",
        "HTTP-Referer": "https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang",
        "X-Title": "TOAI-SCAP-CFG-Sweep-Rev7",
    }
    gemini_key = resolve_gemini_api_key()
    gemini_base = resolve_gemini_base_url()

    # $0 GET /v1/models catalog
    catalog = fetch_openrouter_catalog(or_base, or_key)
    qwen_cands = select_provider_candidates(catalog, ("qwen/",))
    mistral_cands = select_provider_candidates(catalog, ("mistralai/",))
    fallback_cands = select_provider_candidates(catalog, ("meta-llama/", "cohere/", "x-ai/"))
    if not qwen_cands:
        qwen_cands = fallback_cands
    if not mistral_cands:
        mistral_cands = fallback_cands

    supported_map: Dict[str, Optional[frozenset[str]]] = {}
    for mid in ("openai/gpt-6-luna", "deepseek/deepseek-v4.1-flash-1214"):
        supported_map[mid] = fetch_openrouter_supported_parameters(
            model=mid, base_url=or_base, headers=or_headers
        )

    tracker = SweepBudgetTracker(max_calls=MAX_EXTERNAL_CALLS_REV7, max_cost_usd=MAX_COST_USD_REV7)

    # (a) Additional 2 independent providers at 384, 387, 429, 768
    add_qwen = _probe_provider_group(
        group_label="qwen",
        candidates=qwen_cands + fallback_cands,
        tracker=tracker,
        openrouter_url=or_chat_url,
        headers=or_headers,
        base_symbols=base_symbols,
    )
    add_mistral = _probe_provider_group(
        group_label="mistral",
        candidates=mistral_cands + fallback_cands,
        tracker=tracker,
        openrouter_url=or_chat_url,
        headers=or_headers,
        base_symbols=base_symbols,
    )

    # (b) Complement existing 4 comparison stacks at 384 (128x3) and 387 (129x3)
    complement_probes: List[Dict[str, Any]] = []
    ollama_url = "http://localhost:11434"
    for enum_n in REV7_BOUNDARY_ENUM_NS:
        complement_probes.append(
            probe_local_ollama_schema(
                tracker=tracker,
                ollama_base_url=ollama_url,
                model="Gemma4-26B-PhenoX:latest",
                base_symbols=base_symbols,
                enum_n=enum_n,
                num_enum_fields=3,
                experiment_tag="rev7_complement_384_387",
            )
        )
        complement_probes.append(
            probe_gemini_schema(
                tracker=tracker,
                gemini_base_url=gemini_base,
                api_key=gemini_key,
                model="gemini-3.5-flash-lite",
                base_symbols=base_symbols,
                enum_n=enum_n,
                num_enum_fields=3,
                experiment_tag="rev7_complement_384_387",
            )
        )
        for or_model in ("openai/gpt-6-luna", "deepseek/deepseek-v4.1-flash-1214"):
            complement_probes.append(
                probe_openrouter_schema(
                    tracker=tracker,
                    openrouter_url=or_chat_url,
                    headers=or_headers,
                    model=or_model,
                    reasoning_effort="none",
                    supported_params=supported_map.get(or_model),
                    base_symbols=base_symbols,
                    enum_n=enum_n,
                    use_defs=False,
                    num_enum_fields=3,
                    payload_depth=1,
                    experiment_tag="rev7_complement_384_387",
                )
            )

    rev5_path = RESULTS_DIR / "rev5_cfg_compiler_sweep.json"
    rev5_doc = json.loads(rev5_path.read_text(encoding="utf-8"))
    matrix = _build_full_7_stack_matrix(rev5_doc, complement_probes, add_qwen, add_mistral)

    payload = {
        "schema_version": "rev7_cfg_extended_sweep_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "budget_and_call_summary": {
            "max_external_calls_allowed": MAX_EXTERNAL_CALLS_REV7,
            "external_calls_executed": tracker.external_calls,
            "local_ollama_calls_executed": sum(
                1 for e in tracker.probe_log if e["provider"] == "ollama_local"
            ),
            "max_cost_usd_allowed": MAX_COST_USD_REV7,
            "total_external_cost_usd": tracker.total_cost_usd,
            "max_tokens_probe": MAX_TOKENS_PROBE,
        },
        "additional_providers": {
            "provider_1": {
                "group": add_qwen["group"],
                "selected_model": add_qwen["selected_model"],
                "pricing": add_qwen["pricing"],
                "probes": add_qwen["probes"],
            },
            "provider_2": {
                "group": add_mistral["group"],
                "selected_model": add_mistral["selected_model"],
                "pricing": add_mistral["pricing"],
                "probes": add_mistral["probes"],
            },
        },
        "existing_stack_boundary_complements_384_387": complement_probes,
        "full_7_stack_8_model_matrix": matrix,
        "vertex_ai_deterministic_trials_summary": {
            "haiku_inline_trials": len(rev5_doc["haiku_5_5_enum_cardinality_sweep"]["inline"]["probes"]),
            "haiku_defs_ref_trials": len(rev5_doc["haiku_5_5_enum_cardinality_sweep"]["defs_ref"]["probes"]),
            "haiku_field_count_trials": len(rev5_doc["haiku_5_5_enum_field_count_sweep_n143"]),
            "haiku_payload_depth_trials": len(rev5_doc["haiku_5_5_payload_depth_sweep"]["probes"]),
            "sonnet_boundary_trials": len(rev5_doc["sonnet_5_5_boundary_confirmation"]),
        },
        "all_rev7_probes_chronological": tracker.probe_log,
    }

    out_path = RESULTS_DIR / "rev7_cfg_extended_sweep.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    print(json.dumps(payload["budget_and_call_summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
