#!/usr/bin/env python3
"""
TOAI-elegant-lang v6.0 (SCAP) Cross-Provider CFG Compiler Complexity Threshold Sweep.

Probes HTTP 200 vs HTTP 400 ("Schema is too complex for compilation") boundaries
using minimal tokens (max_tokens=32, ultra-short prompt) under a strict budget cap
(<= 35 external API calls, <= $0.10 USD total cost).

Outputs:
  - benchmarks/results/rev5_cfg_compiler_sweep.json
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
    _extract_gemini_usage,
    _format_http_exception,
    fetch_openrouter_supported_parameters,
    filter_openrouter_fixed_options,
    normalize_gemini_model_id,
    resolve_gemini_api_key,
    resolve_gemini_base_url,
    resolve_openrouter_api_key,
    resolve_openrouter_base_url,
)

MAX_EXTERNAL_CALLS = 35
MAX_COST_USD = 0.10
MAX_TOKENS_PROBE = 32
ULTRA_SHORT_PROMPT = (
    'Return minimal JSON: {"thought":"ok","pack_id":"@PACK:toai_v2_pipeline:8497debc",'
    '"src_op":"DEV","payload":{},"confidence_p":0.9,"dst_op":"QA_VERIFY","fallback_op":null}'
)


def build_symbol_pool(count: int, base_symbols: List[str]) -> List[str]:
    """Return `count` deterministic ASCII UPPER_SNAKE_CASE symbols."""
    if count <= len(base_symbols):
        return list(base_symbols[:count])
    pool = list(base_symbols)
    idx = len(pool)
    while len(pool) < count:
        pool.append(f"SYNTH_OP_{idx:03d}")
        idx += 1
    return pool


def build_nested_payload_schema(depth: int) -> Dict[str, Any]:
    """Build payload schema with object nesting depth in {1, 2, 4, 6}."""
    if depth <= 1:
        return {"type": "object"}
    node: Dict[str, Any] = {
        "type": "object",
        "properties": {"leaf": {"type": "string"}},
        "required": ["leaf"],
        "additionalProperties": False,
    }
    for level in range(depth - 1, 0, -1):
        node = {
            "type": "object",
            "properties": {f"lvl_{level}": node},
            "required": [f"lvl_{level}"],
            "additionalProperties": False,
        }
    return node


def build_scap_probe_schema(
    symbols: List[str],
    *,
    use_defs: bool = False,
    num_enum_fields: int = 3,
    payload_depth: int = 1,
) -> Tuple[Dict[str, Any], int, int]:
    """
    Construct a SCAP-equivalent JSON Schema with configurable enum count,
    inline vs $defs/$ref encoding, active enum fields (1/2/3), and payload depth.
    Returns (schema_dict, total_enum_items, compact_bytes).
    """
    if num_enum_fields not in (1, 2, 3):
        raise ValueError(f"num_enum_fields must be 1, 2, or 3, got {num_enum_fields}")

    pack_id = "@PACK:toai_v2_pipeline:8497debc"
    n_syms = len(symbols)
    enum_ref = {"$ref": "#/$defs/OpcodeSymbol"}

    src_schema: Dict[str, Any] = (
        dict(enum_ref) if use_defs else {"type": "string", "enum": list(symbols)}
    )
    if num_enum_fields >= 2:
        dst_schema: Dict[str, Any] = (
            dict(enum_ref) if use_defs else {"type": "string", "enum": list(symbols)}
        )
    else:
        dst_schema = {"type": "string"}

    if num_enum_fields >= 3:
        fb_str_schema: Dict[str, Any] = (
            dict(enum_ref) if use_defs else {"type": "string", "enum": list(symbols)}
        )
    else:
        fb_str_schema = {"type": "string"}

    schema: Dict[str, Any] = {
        "type": "object",
        "title": f"TOAI_SCAP_PROBE_{n_syms}x{num_enum_fields}",
        "properties": {
            "thought": {"type": "string"},
            "pack_id": {"type": "string", "const": pack_id},
            "src_op": src_schema,
            "payload": build_nested_payload_schema(payload_depth),
            "confidence_p": {"type": "number", "minimum": 0.0, "maximum": 1.0},
            "dst_op": dst_schema,
            "fallback_op": {"anyOf": [fb_str_schema, {"type": "null"}]},
        },
        "required": [
            "thought",
            "pack_id",
            "src_op",
            "payload",
            "confidence_p",
            "dst_op",
            "fallback_op",
        ],
        "additionalProperties": False,
    }
    if use_defs:
        schema["$defs"] = {
            "OpcodeSymbol": {
                "type": "string",
                "enum": list(symbols),
            }
        }

    total_enum_items = n_syms * num_enum_fields
    compact_bytes = len(
        json.dumps(schema, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    )
    return schema, total_enum_items, compact_bytes


class SweepBudgetTracker:
    """Enforce strict external API call count and USD spend caps."""

    def __init__(self, max_calls: int = MAX_EXTERNAL_CALLS, max_cost_usd: float = MAX_COST_USD):
        self.max_calls = max_calls
        self.max_cost_usd = max_cost_usd
        self.external_calls = 0
        self.total_cost_usd = 0.0
        self.probe_log: List[Dict[str, Any]] = []

    def check_can_call(self, is_external: bool = True) -> None:
        if not is_external:
            return
        if self.external_calls >= self.max_calls:
            raise RuntimeError(
                f"External API call cap reached ({self.external_calls} >= {self.max_calls})"
            )
        if self.total_cost_usd >= self.max_cost_usd:
            raise RuntimeError(
                f"Budget cap reached (${self.total_cost_usd} >= ${self.max_cost_usd})"
            )

    def record(self, entry: Dict[str, Any], is_external: bool = True) -> None:
        if is_external:
            self.external_calls += 1
            c = entry.get("cost_usd")
            if isinstance(c, (int, float)):
                self.total_cost_usd += float(c)
        self.probe_log.append(entry)


def _extract_openrouter_error_detail(http_code: int, raw_body: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract (provider_error_message, routed_provider) from OpenRouter error JSON."""
    try:
        body = json.loads(raw_body)
        err = body.get("error") or {}
        meta = err.get("metadata") or {}
        routed = meta.get("provider_name")
        raw_str = meta.get("raw")
        if raw_str:
            try:
                raw_obj = json.loads(raw_str)
                msg = (raw_obj.get("error") or {}).get("message")
                if msg:
                    return str(msg), (str(routed) if routed else None)
            except Exception:
                pass
        if err.get("message"):
            return str(err["message"]), (str(routed) if routed else None)
    except Exception:
        pass
    return f"HTTP {http_code}: {raw_body[:300]}", None


def probe_openrouter_schema(
    *,
    tracker: SweepBudgetTracker,
    openrouter_url: str,
    headers: Dict[str, str],
    model: str,
    reasoning_effort: str,
    supported_params: Optional[frozenset[str]],
    base_symbols: List[str],
    enum_n: int,
    use_defs: bool,
    num_enum_fields: int,
    payload_depth: int,
    experiment_tag: str,
) -> Dict[str, Any]:
    tracker.check_can_call(is_external=True)
    symbols = build_symbol_pool(enum_n, base_symbols)
    schema, total_enum_items, compact_bytes = build_scap_probe_schema(
        symbols,
        use_defs=use_defs,
        num_enum_fields=num_enum_fields,
        payload_depth=payload_depth,
    )

    fixed_opts, _ = filter_openrouter_fixed_options(
        {"temperature": 0.0, "seed": 42, "max_tokens": MAX_TOKENS_PROBE},
        supported_params,
    )
    req_body: Dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": ULTRA_SHORT_PROMPT}],
        **fixed_opts,
        "reasoning": {"effort": reasoning_effort},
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

    data = json.dumps(req_body).encode("utf-8")
    req = urllib.request.Request(
        openrouter_url,
        data=data,
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )

    http_status = 0
    error_msg: Optional[str] = None
    routed_provider: Optional[str] = None
    cost_usd: Optional[float] = None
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
        cost_usd = 0.0
    except Exception as exc:
        http_status = -1
        error_msg = _format_http_exception(exc)
        cost_usd = 0.0
    wall_ms = (time.perf_counter_ns() - t0) / 1_000_000.0

    entry = {
        "experiment": experiment_tag,
        "provider": "openrouter",
        "model": model,
        "reasoning_effort": reasoning_effort,
        "schema_format": "defs_ref" if use_defs else "inline",
        "enum_n": enum_n,
        "num_enum_fields": num_enum_fields,
        "total_enum_items": total_enum_items,
        "payload_depth": payload_depth,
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


def probe_gemini_schema(
    *,
    tracker: SweepBudgetTracker,
    gemini_base_url: str,
    api_key: str,
    model: str,
    base_symbols: List[str],
    enum_n: int,
    num_enum_fields: int,
    experiment_tag: str,
) -> Dict[str, Any]:
    tracker.check_can_call(is_external=True)
    symbols = build_symbol_pool(enum_n, base_symbols)
    schema, total_enum_items, compact_bytes = build_scap_probe_schema(
        symbols,
        use_defs=False,
        num_enum_fields=num_enum_fields,
        payload_depth=1,
    )
    norm_model = normalize_gemini_model_id(model)
    url = f"{gemini_base_url}/models/{norm_model}:generateContent"
    req_body = {
        "contents": [{"role": "user", "parts": [{"text": ULTRA_SHORT_PROMPT}]}],
        "generationConfig": {
            "temperature": 0.0,
            "seed": 42,
            "maxOutputTokens": MAX_TOKENS_PROBE,
            "thinkingConfig": {"thinkingLevel": "low"},
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(req_body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )

    http_status = 0
    error_msg: Optional[str] = None
    cost_usd: Optional[float] = 0.0
    prompt_tokens = 0
    completion_tokens = 0
    t0 = time.perf_counter_ns()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            http_status = int(resp.status)
            res = json.loads(resp.read().decode("utf-8"))
        pt, ct, tt, _cached, bill_out, c_usd = _extract_gemini_usage(res, model=model)
        prompt_tokens = pt
        completion_tokens = bill_out
        cost_usd = c_usd if c_usd is not None else 0.0
    except urllib.error.HTTPError as exc:
        http_status = int(exc.code)
        raw_err = exc.read().decode("utf-8", errors="replace")
        error_msg = _format_http_exception(exc) if not raw_err else raw_err[:400]
        cost_usd = 0.0
    except Exception as exc:
        http_status = -1
        error_msg = _format_http_exception(exc)
        cost_usd = 0.0
    wall_ms = (time.perf_counter_ns() - t0) / 1_000_000.0

    entry = {
        "experiment": experiment_tag,
        "provider": "gemini",
        "model": norm_model,
        "reasoning_effort": "low",
        "schema_format": "inline",
        "enum_n": enum_n,
        "num_enum_fields": num_enum_fields,
        "total_enum_items": total_enum_items,
        "payload_depth": 1,
        "schema_compact_bytes": compact_bytes,
        "http_status": http_status,
        "compiled_ok": http_status == 200,
        "routed_provider": "google_gemini_api",
        "error_message": error_msg,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": cost_usd,
        "wall_ms": wall_ms,
    }
    tracker.record(entry, is_external=True)
    return entry


def probe_local_ollama_schema(
    *,
    tracker: SweepBudgetTracker,
    ollama_base_url: str,
    model: str,
    base_symbols: List[str],
    enum_n: int,
    num_enum_fields: int,
    experiment_tag: str,
) -> Dict[str, Any]:
    symbols = build_symbol_pool(enum_n, base_symbols)
    schema, total_enum_items, compact_bytes = build_scap_probe_schema(
        symbols,
        use_defs=False,
        num_enum_fields=num_enum_fields,
        payload_depth=1,
    )
    req_body = {
        "model": model,
        "messages": [{"role": "user", "content": ULTRA_SHORT_PROMPT}],
        "stream": False,
        "keep_alive": "5m",
        "think": False,
        "options": {"temperature": 0.0, "seed": 42, "num_predict": MAX_TOKENS_PROBE},
        "format": schema,
    }
    req = urllib.request.Request(
        f"{ollama_base_url.rstrip('/')}/api/chat",
        data=json.dumps(req_body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    http_status = 0
    error_msg: Optional[str] = None
    prompt_tokens = 0
    completion_tokens = 0
    t0 = time.perf_counter_ns()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            http_status = int(resp.status)
            res = json.loads(resp.read().decode("utf-8"))
        prompt_tokens = int(res.get("prompt_eval_count", 0) or 0)
        completion_tokens = int(res.get("eval_count", 0) or 0)
    except urllib.error.HTTPError as exc:
        http_status = int(exc.code)
        error_msg = exc.read().decode("utf-8", errors="replace")[:400]
    except Exception as exc:
        http_status = -1
        error_msg = str(exc)
    wall_ms = (time.perf_counter_ns() - t0) / 1_000_000.0

    entry = {
        "experiment": experiment_tag,
        "provider": "ollama_local",
        "model": model,
        "reasoning_effort": "think=false",
        "schema_format": "inline",
        "enum_n": enum_n,
        "num_enum_fields": num_enum_fields,
        "total_enum_items": total_enum_items,
        "payload_depth": 1,
        "schema_compact_bytes": compact_bytes,
        "http_status": http_status,
        "compiled_ok": http_status == 200,
        "routed_provider": "local_llamacpp_gbnf",
        "error_message": error_msg,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": 0.0,
        "wall_ms": wall_ms,
    }
    tracker.record(entry, is_external=False)
    return entry


def binary_search_enum_boundary(
    *,
    tracker: SweepBudgetTracker,
    openrouter_url: str,
    headers: Dict[str, str],
    model: str,
    reasoning_effort: str,
    supported_params: Optional[frozenset[str]],
    base_symbols: List[str],
    use_defs: bool,
    max_calls_for_search: int = 8,
) -> Dict[str, Any]:
    """
    Bracket across landmarks [8, 16, 32, 64, 96, 128, 143] and binary search
    the exact integer boundary (max passing enum_n vs min failing enum_n).
    """
    fmt_tag = "defs_ref" if use_defs else "inline"
    cache: Dict[int, Dict[str, Any]] = {}
    calls_used = 0

    def _test(n_val: int) -> Dict[str, Any]:
        nonlocal calls_used
        if n_val in cache:
            return cache[n_val]
        calls_used += 1
        res = probe_openrouter_schema(
            tracker=tracker,
            openrouter_url=openrouter_url,
            headers=headers,
            model=model,
            reasoning_effort=reasoning_effort,
            supported_params=supported_params,
            base_symbols=base_symbols,
            enum_n=n_val,
            use_defs=use_defs,
            num_enum_fields=3,
            payload_depth=1,
            experiment_tag=f"enum_sweep_{fmt_tag}",
        )
        cache[n_val] = res
        return res

    # Anchor bracketing using N=32 first, then ascending/descending landmarks
    landmarks = [8, 16, 32, 64, 96, 128, 143]
    lo_pass: Optional[int] = None
    hi_fail: Optional[int] = None

    r32 = _test(32)
    if r32["compiled_ok"]:
        lo_pass = 32
        for lm in (64, 96, 128, 143):
            if calls_used >= max_calls_for_search:
                break
            rl = _test(lm)
            if rl["compiled_ok"]:
                lo_pass = lm
            else:
                hi_fail = lm
                break
    else:
        hi_fail = 32
        for lm in (16, 8):
            if calls_used >= max_calls_for_search:
                break
            rl = _test(lm)
            if rl["compiled_ok"]:
                lo_pass = lm
                break
            hi_fail = lm

    # Exact integer binary search within (lo_pass, hi_fail)
    if lo_pass is None and hi_fail is not None:
        lo_bound = 1
        r1 = _test(1)
        if r1["compiled_ok"]:
            lo_pass = 1
    if lo_pass is not None and hi_fail is not None:
        while lo_pass + 1 < hi_fail and calls_used < max_calls_for_search:
            mid = (lo_pass + hi_fail) // 2
            rm = _test(mid)
            if rm["compiled_ok"]:
                lo_pass = mid
            else:
                hi_fail = mid

    ordered = [cache[k] for k in sorted(cache.keys())]
    pass_entries = [e for e in ordered if e["compiled_ok"]]
    fail_entries = [e for e in ordered if not e["compiled_ok"]]
    max_pass = max(pass_entries, key=lambda e: e["enum_n"]) if pass_entries else None
    min_fail = min(fail_entries, key=lambda e: e["enum_n"]) if fail_entries else None

    return {
        "schema_format": fmt_tag,
        "landmarks_checked": landmarks,
        "calls_executed": calls_used,
        "exact_boundary_resolved": (
            max_pass is not None
            and min_fail is not None
            and max_pass["enum_n"] + 1 == min_fail["enum_n"]
        ),
        "max_passing": max_pass,
        "min_failing": min_fail,
        "probes": ordered,
    }


def main() -> int:
    base_path = ROOT / "lexicon" / "base_128.json"
    pack_path = ROOT / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json"
    base_symbols = list(compile_ollama_schema(base_path, pack_path)["properties"]["src_op"]["enum"])
    if len(base_symbols) != 143:
        raise RuntimeError(f"Expected 143 Base-128+Domain-128 symbols, got {len(base_symbols)}")

    or_key = resolve_openrouter_api_key()
    or_base = resolve_openrouter_base_url()
    or_chat_url = f"{or_base}/chat/completions"
    or_headers = {
        "Authorization": f"Bearer {or_key}",
        "HTTP-Referer": "https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang",
        "X-Title": "TOAI-SCAP-CFG-Sweep",
    }

    gemini_key = resolve_gemini_api_key()
    gemini_base = resolve_gemini_base_url()

    # Fetch supported_parameters once ($0 GET)
    models_to_inspect = [
        "anthropic/claude-haiku-5.5",
        "anthropic/claude-sonnet-5.5",
        "openai/gpt-6-luna",
        "deepseek/deepseek-v4.1-flash-1214",
    ]
    supported_map: Dict[str, Optional[frozenset[str]]] = {}
    for mid in models_to_inspect:
        try:
            supported_map[mid] = fetch_openrouter_supported_parameters(
                model=mid, base_url=or_base, headers=or_headers
            )
        except Exception:
            supported_map[mid] = None

    # Check local Ollama installed models ($0 local GET)
    ollama_url = "http://localhost:11434"
    local_ollama_models: List[str] = []
    try:
        with urllib.request.urlopen(f"{ollama_url}/api/tags", timeout=5) as resp:
            tags_doc = json.loads(resp.read().decode("utf-8"))
            local_ollama_models = [str(m.get("name")) for m in (tags_doc.get("models") or [])]
    except Exception:
        local_ollama_models = []

    if "gemma4:e4b" in local_ollama_models:
        ollama_probe_model = "gemma4:e4b"
        ollama_note = "Local gemma4:e4b probed directly."
    elif "Gemma4-26B-PhenoX:latest" in local_ollama_models:
        ollama_probe_model = "Gemma4-26B-PhenoX:latest"
        ollama_note = (
            "gemma4:e4b is not currently installed in local Ollama (installed models: "
            + ", ".join(local_ollama_models)
            + "); probed Gemma4-26B-PhenoX:latest on the identical local Ollama/llama.cpp GBNF engine, "
            "while frozen N=200 logs already establish gemma4:e4b passed 143x3 (200/200 syntax_valid)."
        )
    else:
        ollama_probe_model = ""
        ollama_note = "No Gemma4 model available in local Ollama."

    tracker = SweepBudgetTracker(max_calls=MAX_EXTERNAL_CALLS, max_cost_usd=MAX_COST_USD)

    # (a) Haiku 5.5: inline & $defs/$ref binary search (up to 9 calls each, capped well within 35 total)
    inline_res = binary_search_enum_boundary(
        tracker=tracker,
        openrouter_url=or_chat_url,
        headers=or_headers,
        model="anthropic/claude-haiku-5.5",
        reasoning_effort="none",
        supported_params=supported_map.get("anthropic/claude-haiku-5.5"),
        base_symbols=base_symbols,
        use_defs=False,
        max_calls_for_search=9,
    )
    defs_res = binary_search_enum_boundary(
        tracker=tracker,
        openrouter_url=or_chat_url,
        headers=or_headers,
        model="anthropic/claude-haiku-5.5",
        reasoning_effort="none",
        supported_params=supported_map.get("anthropic/claude-haiku-5.5"),
        base_symbols=base_symbols,
        use_defs=True,
        max_calls_for_search=9,
    )

    # (b) Haiku 5.5: 143 items fixed, sweep num_enum_fields in {1, 2, 3}
    field_count_probes: List[Dict[str, Any]] = []
    for n_fields in (1, 2, 3):
        if n_fields == 3:
            existing_143 = [
                p for p in inline_res["probes"] if p["enum_n"] == 143 and p["num_enum_fields"] == 3
            ]
            if existing_143:
                copied = dict(existing_143[0])
                copied["reused_from_enum_sweep"] = True
                field_count_probes.append(copied)
                continue
        field_count_probes.append(
            probe_openrouter_schema(
                tracker=tracker,
                openrouter_url=or_chat_url,
                headers=or_headers,
                model="anthropic/claude-haiku-5.5",
                reasoning_effort="none",
                supported_params=supported_map.get("anthropic/claude-haiku-5.5"),
                base_symbols=base_symbols,
                enum_n=143,
                use_defs=False,
                num_enum_fields=n_fields,
                payload_depth=1,
                experiment_tag="field_count_sweep_143",
            )
        )

    # (c) Haiku 5.5: payload nesting depth sweep (1, 2, 4, 6) at safe passing enum_n
    max_pass_inline_n = (
        int(inline_res["max_passing"]["enum_n"]) if inline_res["max_passing"] else 8
    )
    safe_depth_enum_n = max(4, min(16, max_pass_inline_n // 2 if max_pass_inline_n > 8 else max_pass_inline_n))
    depth_probes: List[Dict[str, Any]] = []
    for depth in (1, 2, 4, 6):
        depth_probes.append(
            probe_openrouter_schema(
                tracker=tracker,
                openrouter_url=or_chat_url,
                headers=or_headers,
                model="anthropic/claude-haiku-5.5",
                reasoning_effort="none",
                supported_params=supported_map.get("anthropic/claude-haiku-5.5"),
                base_symbols=base_symbols,
                enum_n=safe_depth_enum_n,
                use_defs=False,
                num_enum_fields=3,
                payload_depth=depth,
                experiment_tag="payload_depth_sweep",
            )
        )

    # Sonnet 5.5 boundary confirmation (max 3 calls, reasoning effort="low")
    sonnet_probes: List[Dict[str, Any]] = []
    sonnet_targets: List[Tuple[bool, int]] = []
    if inline_res["max_passing"]:
        sonnet_targets.append((False, int(inline_res["max_passing"]["enum_n"])))
    if inline_res["min_failing"]:
        sonnet_targets.append((False, int(inline_res["min_failing"]["enum_n"])))
    if defs_res["max_passing"]:
        sonnet_targets.append((True, int(defs_res["max_passing"]["enum_n"])))
    elif defs_res["min_failing"]:
        sonnet_targets.append((True, int(defs_res["min_failing"]["enum_n"])))

    for use_defs_s, n_s in sonnet_targets[:3]:
        sonnet_probes.append(
            probe_openrouter_schema(
                tracker=tracker,
                openrouter_url=or_chat_url,
                headers=or_headers,
                model="anthropic/claude-sonnet-5.5",
                reasoning_effort="low",
                supported_params=supported_map.get("anthropic/claude-sonnet-5.5"),
                base_symbols=base_symbols,
                enum_n=n_s,
                use_defs=use_defs_s,
                num_enum_fields=3,
                payload_depth=1,
                experiment_tag="sonnet_boundary_check",
            )
        )

    # (d) Cross-provider comparison: 143x3 and 256x3
    cross_provider_probes: List[Dict[str, Any]] = []
    for n_cmp in (143, 256):
        if ollama_probe_model:
            cross_provider_probes.append(
                probe_local_ollama_schema(
                    tracker=tracker,
                    ollama_base_url=ollama_url,
                    model=ollama_probe_model,
                    base_symbols=base_symbols,
                    enum_n=n_cmp,
                    num_enum_fields=3,
                    experiment_tag="cross_provider_comparison",
                )
            )
        cross_provider_probes.append(
            probe_gemini_schema(
                tracker=tracker,
                gemini_base_url=gemini_base,
                api_key=gemini_key,
                model="gemini-3.5-flash-lite",
                base_symbols=base_symbols,
                enum_n=n_cmp,
                num_enum_fields=3,
                experiment_tag="cross_provider_comparison",
            )
        )
        for or_model in ("openai/gpt-6-luna", "deepseek/deepseek-v4.1-flash-1214"):
            cross_provider_probes.append(
                probe_openrouter_schema(
                    tracker=tracker,
                    openrouter_url=or_chat_url,
                    headers=or_headers,
                    model=or_model,
                    reasoning_effort="none",
                    supported_params=supported_map.get(or_model),
                    base_symbols=base_symbols,
                    enum_n=n_cmp,
                    use_defs=False,
                    num_enum_fields=3,
                    payload_depth=1,
                    experiment_tag="cross_provider_comparison",
                )
            )

    payload = {
        "schema_version": "rev5_cfg_compiler_sweep_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "budget_and_call_summary": {
            "max_external_calls_allowed": MAX_EXTERNAL_CALLS,
            "external_calls_executed": tracker.external_calls,
            "local_ollama_calls_executed": sum(
                1 for e in tracker.probe_log if e["provider"] == "ollama_local"
            ),
            "max_cost_usd_allowed": MAX_COST_USD,
            "total_external_cost_usd": tracker.total_cost_usd,
            "max_tokens_probe": MAX_TOKENS_PROBE,
        },
        "haiku_5_5_enum_cardinality_sweep": {
            "inline": inline_res,
            "defs_ref": defs_res,
        },
        "haiku_5_5_enum_field_count_sweep_n143": field_count_probes,
        "haiku_5_5_payload_depth_sweep": {
            "fixed_enum_n": safe_depth_enum_n,
            "fixed_num_enum_fields": 3,
            "probes": depth_probes,
        },
        "sonnet_5_5_boundary_confirmation": sonnet_probes,
        "cross_provider_comparison_143x3_and_256x3": {
            "local_ollama_models_installed": local_ollama_models,
            "ollama_note": ollama_note,
            "probes": cross_provider_probes,
        },
        "all_probes_chronological": tracker.probe_log,
    }

    out_path = RESULTS_DIR / "rev5_cfg_compiler_sweep.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    print(json.dumps(payload["budget_and_call_summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
