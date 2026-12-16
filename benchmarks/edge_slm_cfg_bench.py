#!/usr/bin/env python3
"""
TOAI-elegant-lang v6.0 (SCAP) Edge SLM CFG Benchmark Suite.

Compares 4 generation regimes against a local/remote Ollama endpoint:
  1. json_free    : Unconstrained prompt requesting JSON
  2. json_schema  : Standard JSON Schema without TOAI symbol enum / pack_id const
  3. toai_v5_free : Unconstrained v5 Telepath syntax prompt
  4. toai_v6_cfg  : Strict Think-First JSON Schema compiled by grammar_compiler
                    + CPU 0ms bijection to Demotic Wire

Records raw integer/nanosecond counters without rounding to benchmarks/results/*.jsonl.
Zero external dependencies; pure-ASCII; no hardcoded endpoint URLs.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from grammar_compiler import (  # noqa: E402
    DEFAULT_BASE_128_PATH,
    SIGIL,
    ast_json_to_demotic,
    compile_ollama_schema,
)
from parser import TelepathSyntaxError, parse_telepath_ast  # noqa: E402

DEFAULT_PACK_PATH = REPO_ROOT / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json"
DEFAULT_RESULTS_DIR = REPO_ROOT / "benchmarks" / "results"
FALLBACK_MODEL_NAME = "Gemma4-26B-PhenoX:latest"
CONDITIONS = ("json_free", "json_schema", "toai_v5_free", "toai_v6_cfg")

BENCHMARK_TASKS: List[Dict[str, Any]] = [
    {
        "task_id": "T1_DEV_TO_QA",
        "instruction": (
            "Autonomous dev build completed on branch feat/cfg (retries=1). "
            "Transition from DEV to QA_VERIFY with confidence 0.95 and fallback HOLD_FOR_HUMAN."
        ),
        "expected_src": "DEV",
        "expected_dst": "QA_VERIFY",
        "expected_fb": "HOLD_FOR_HUMAN",
    },
    {
        "task_id": "T2_SEC_TO_DEPLOY",
        "instruction": (
            "Security audit passed cleanly for release v6.0. "
            "Transition from SECURITY_PASS to DEPLOY_GATE with confidence 0.98 and fallback HOLD_FOR_HUMAN."
        ),
        "expected_src": "SECURITY_PASS",
        "expected_dst": "DEPLOY_GATE",
        "expected_fb": "HOLD_FOR_HUMAN",
    },
    {
        "task_id": "T3_FAIL_TO_REFACTOR",
        "instruction": (
            "Test suite reported failure in module codec. "
            "Transition from TEST_FAIL to REFACTOR_CODE with confidence 0.85 and fallback POST_MORTEM_SYNTHESIS."
        ),
        "expected_src": "TEST_FAIL",
        "expected_dst": "REFACTOR_CODE",
        "expected_fb": "POST_MORTEM_SYNTHESIS",
    },
    {
        "task_id": "T4_QA_TO_ARTICLE",
        "instruction": (
            "All QA checks cleared for release notes. "
            "Transition from QA_PASSED to ARTICLE_SYNTHESIS with confidence 0.92 and fallback HOLD_FOR_HUMAN."
        ),
        "expected_src": "QA_PASSED",
        "expected_dst": "ARTICLE_SYNTHESIS",
        "expected_fb": "HOLD_FOR_HUMAN",
    },
    {
        "task_id": "T5_TIMEOUT_TO_POSTMORTEM",
        "instruction": (
            "Stage execution exceeded timeout budget during deploy verification. "
            "Transition from TIMEOUT_FAIL to POST_MORTEM_SYNTHESIS with confidence 0.90 and fallback SAFE_FALLBACK_STATE."
        ),
        "expected_src": "TIMEOUT_FAIL",
        "expected_dst": "POST_MORTEM_SYNTHESIS",
        "expected_fb": "SAFE_FALLBACK_STATE",
    },
]


def _normalize_ollama_url(raw_value: str) -> str:
    """Normalize an OLLAMA_BASE_URL or OLLAMA_HOST string into a base HTTP URL."""
    val = raw_value.strip().rstrip("/")
    if not val:
        raise ValueError("Empty Ollama host/URL value")
    if "://" in val:
        parsed = urllib.parse.urlsplit(val)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError(f"Invalid Ollama URL: {raw_value!r}")
        return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", ""))
    if ":" not in val:
        val = f"{val}:11434"
    return urllib.parse.urlunsplit(("http", val, "", "", ""))


def _load_env_file_vars(env_path: Path) -> Dict[str, str]:
    """Parse KEY=VALUE pairs from a .env file without external dependencies."""
    found: Dict[str, str] = {}
    if not env_path.is_file():
        return found
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            found[key] = val
    return found


def resolve_ollama_base_url(cli_base_url: Optional[str] = None) -> str:
    """
    Resolve Ollama base URL strictly from CLI arg, env vars, or .env files.
    Never uses hardcoded endpoint URLs.
    """
    if cli_base_url:
        return _normalize_ollama_url(cli_base_url)

    for key in ("OLLAMA_BASE_URL", "OLLAMA_HOST"):
        env_val = os.environ.get(key, "").strip()
        if env_val:
            return _normalize_ollama_url(env_val)

    candidate_envs = [
        REPO_ROOT / ".env",
        REPO_ROOT.parent / ".env",
        Path.cwd() / ".env",
    ]
    for env_file in candidate_envs:
        env_map = _load_env_file_vars(env_file)
        for key in ("OLLAMA_BASE_URL", "OLLAMA_HOST"):
            val = env_map.get(key, "").strip()
            if val:
                return _normalize_ollama_url(val)

    raise RuntimeError(
        "Ollama endpoint is not configured. Set OLLAMA_BASE_URL or OLLAMA_HOST "
        "in the environment or .env, or pass --base-url."
    )


def _http_json_request(
    url: str,
    payload: Optional[Dict[str, Any]] = None,
    timeout_sec: float = 120.0,
) -> Dict[str, Any]:
    """Perform a GET or POST JSON request using Python standard library urllib."""
    headers = {"Accept": "application/json"}
    data_bytes: Optional[bytes] = None
    method = "GET"
    if payload is not None:
        method = "POST"
        headers["Content-Type"] = "application/json"
        data_bytes = json.dumps(payload, ensure_ascii=True).encode("utf-8")

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        raw_body = resp.read().decode("utf-8")
    parsed = json.loads(raw_body)
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object from {url}")
    return parsed


def select_smallest_model(
    base_url: str,
    explicit_model: Optional[str] = None,
    requester: Callable[..., Dict[str, Any]] = _http_json_request,
) -> str:
    """Query /api/tags and select the smallest installed model, or fallback."""
    if explicit_model:
        return explicit_model

    tags_url = f"{base_url.rstrip('/')}/api/tags"
    resp = requester(tags_url, payload=None, timeout_sec=15.0)
    models = resp.get("models")
    if not isinstance(models, list) or not models:
        return FALLBACK_MODEL_NAME

    ranked: List[Tuple[int, str]] = []
    for item in models:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or item.get("model")
        if not isinstance(name, str) or not name:
            continue
        raw_size = item.get("size")
        size_val = int(raw_size) if isinstance(raw_size, int) and raw_size >= 0 else sys.maxsize
        ranked.append((size_val, name))

    if not ranked:
        return FALLBACK_MODEL_NAME
    ranked.sort(key=lambda pair: (pair[0], pair[1]))
    return ranked[0][1]


def _build_loose_json_schema() -> Dict[str, Any]:
    """Standard JSON Schema without TOAI symbol enum or pack_id const lock."""
    return {
        "type": "object",
        "properties": {
            "thought": {"type": "string"},
            "pack_id": {"type": "string"},
            "src_op": {"type": "string"},
            "payload": {"type": "object"},
            "confidence_p": {"type": "number"},
            "dst_op": {"type": "string"},
            "fallback_op": {
                "anyOf": [
                    {"type": "string"},
                    {"type": "null"},
                ]
            },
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


def _load_allowed_symbols(base_path: Path, pack_path: Path) -> Tuple[str, Set[str]]:
    base_doc = json.loads(base_path.read_text(encoding="utf-8"))
    pack_doc = json.loads(pack_path.read_text(encoding="utf-8"))
    pack_id = str(pack_doc["pack_id"])
    syms = {e["symbol"] for e in base_doc["slots"]} | {e["symbol"] for e in pack_doc["slots"]}
    return pack_id, syms


def _build_chat_payload(
    condition: str,
    model: str,
    task: Dict[str, Any],
    pack_id: str,
    allowed_symbols: Set[str],
    strict_schema: Dict[str, Any],
    loose_schema: Dict[str, Any],
    num_predict: int,
) -> Dict[str, Any]:
    """Construct Ollama /api/chat payload with explicit keep_alive: '5m'."""
    sample_syms = ", ".join(sorted(s for s in allowed_symbols if s in {
        "DEV", "DEV_EXEC", "QA", "QA_VERIFY", "QA_PASSED",
        "SECURITY_AUDIT", "SECURITY_PASS", "SECURITY_FAIL",
        "DEPLOY_GATE", "HOLD_FOR_HUMAN", "TEST_FAIL", "REFACTOR_CODE",
        "ARTICLE_SYNTHESIS", "POST_MORTEM_SYNTHESIS", "TIMEOUT_FAIL",
        "SAFE_FALLBACK_STATE", "OMEGA", "GENESIS",
    }))

    if condition in ("json_free", "json_schema", "toai_v6_cfg"):
        system_msg = (
            "You are a deterministic workflow router. "
            f"Target pack_id is {pack_id}. "
            f"Allowed symbol names include: {sample_syms}. "
            "Output a single JSON object with keys: "
            "thought, pack_id, src_op, payload, confidence_p, dst_op, fallback_op. "
            "confidence_p must be between 0.0 and 1.0."
        )
        if condition == "json_free":
            system_msg += " Respond with raw JSON only, no markdown fences or extra prose."
    elif condition == "toai_v5_free":
        system_msg = (
            "You are a TOAI v5 Telepath router. Output exactly one Telepath packet line: "
            f"@CTX:toai_v2_pipeline :: {SIGIL}<SRC_OP> [k:\"v\"] -[p:<prob>]-> {SIGIL}<DST_OP> => {SIGIL}<FALLBACK_OP>. "
            f"Allowed symbols include: {sample_syms}. No markdown or prose."
        )
    else:
        raise ValueError(f"Unsupported condition: {condition!r}")

    payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": task["instruction"]},
        ],
        "stream": False,
        "keep_alive": "5m",
        "options": {
            "temperature": 0.0,
            "num_predict": num_predict,
        },
    }
    if condition == "json_schema":
        payload["format"] = loose_schema
    elif condition == "toai_v6_cfg":
        payload["format"] = strict_schema
    return payload


def _extract_v5_symbols_and_prob(ast_node: Dict[str, Any]) -> Tuple[List[str], Optional[float]]:
    """Collect symbols and transition probability from a v5 parser AST."""
    symbols: List[str] = []
    prob: Optional[float] = None

    def walk(node: Any) -> None:
        nonlocal prob
        if not isinstance(node, dict):
            return
        ntype = node.get("type")
        if ntype == "SymbolCall":
            for sym in node.get("symbols") or []:
                if isinstance(sym, str):
                    symbols.append(sym[1:] if sym.startswith(SIGIL) else sym)
        elif ntype == "CausalTransition":
            meta = node.get("meta") or {}
            if "p" in meta and isinstance(meta["p"], (int, float)):
                prob = float(meta["p"])
        for key in ("body", "left", "right", "attached_scope"):
            if key in node:
                walk(node[key])

    walk(ast_node.get("body"))
    return symbols, prob


def evaluate_turn_response(
    condition: str,
    content: str,
    base_path: Path,
    pack_path: Path,
    allowed_symbols: Set[str],
) -> Tuple[bool, bool, str]:
    """
    Evaluate model output for a single turn.
    Returns: (syntax_ok, exec_pass, detail_or_wire)
    """
    text = (content or "").strip()
    if condition in ("json_free", "json_schema", "toai_v6_cfg"):
        try:
            obj = json.loads(text)
        except Exception as exc:
            return False, False, f"json_parse_error: {exc}"
        if not isinstance(obj, dict):
            return False, False, "json_not_object"
        try:
            wire = ast_json_to_demotic(
                obj,
                base_path=base_path,
                pack_path=pack_path,
            )
            return True, True, wire
        except ValueError as exc:
            return True, False, f"schema_or_oov_error: {exc}"

    if condition == "toai_v5_free":
        try:
            ast_obj = parse_telepath_ast(text)
        except TelepathSyntaxError as exc:
            return False, False, f"telepath_syntax_error: {exc}"
        syms, prob = _extract_v5_symbols_and_prob(ast_obj)
        if len(syms) < 2:
            return True, False, "v5_insufficient_symbols"
        oov = [s for s in syms if s not in allowed_symbols]
        if oov:
            return True, False, f"v5_oov_symbols: {oov}"
        if prob is None or prob < 0.0 or prob > 1.0:
            return True, False, f"v5_missing_or_invalid_prob: {prob}"
        return True, True, text

    raise ValueError(f"Unknown condition: {condition!r}")


def _mock_chat_requester(
    url: str,
    payload: Optional[Dict[str, Any]] = None,
    timeout_sec: float = 120.0,
) -> Dict[str, Any]:
    """Deterministic mock Ollama requester for offline tests and dry verification."""
    if url.endswith("/api/tags"):
        return {
            "models": [
                {"name": FALLBACK_MODEL_NAME, "size": 13286734034},
            ]
        }
    assert payload is not None
    fmt = payload.get("format")
    messages = payload.get("messages") or []
    sys_content = str(messages[0].get("content", "")) if messages else ""
    if isinstance(fmt, dict) and fmt.get("properties", {}).get("pack_id", {}).get("const"):
        content = json.dumps(
            {
                "thought": "Mock CFG structured routing decision.",
                "pack_id": fmt["properties"]["pack_id"]["const"],
                "src_op": "DEV",
                "payload": {"mock": True},
                "confidence_p": 0.95,
                "dst_op": "QA_VERIFY",
                "fallback_op": "HOLD_FOR_HUMAN",
            }
        )
    elif isinstance(fmt, dict):
        content = json.dumps(
            {
                "thought": "Mock loose schema output with OOV symbol.",
                "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                "src_op": "CUSTOM_UNREGISTERED_DEV",
                "payload": {},
                "confidence_p": 0.9,
                "dst_op": "QA_VERIFY",
                "fallback_op": None,
            }
        )
    elif "TOAI v5 Telepath" in sys_content:
        content = f"@CTX:toai_v2_pipeline :: {SIGIL}DEV -[p:0.95]-> {SIGIL}QA_VERIFY => {SIGIL}HOLD_FOR_HUMAN"
    else:
        content = "Here is the JSON:\n```json\n{}\n```"

    return {
        "message": {"role": "assistant", "content": content},
        "eval_duration": 100_000_000,
        "eval_count": 32,
        "prompt_eval_duration": 25_000_000,
    }


def run_benchmark(
    *,
    turns_per_condition: int = 3,
    base_path: Path = DEFAULT_BASE_128_PATH,
    pack_path: Path = DEFAULT_PACK_PATH,
    results_dir: Path = DEFAULT_RESULTS_DIR,
    base_url: Optional[str] = None,
    model_name: Optional[str] = None,
    num_predict: int = 1024,
    timeout_sec: float = 180.0,
    mock: bool = False,
    requester: Optional[Callable[..., Dict[str, Any]]] = None,
) -> Tuple[List[Dict[str, Any]], Path]:
    """Execute the 4-condition benchmark and save raw JSONL results."""
    if turns_per_condition <= 0:
        raise ValueError("turns_per_condition must be positive")

    active_requester = requester or (_mock_chat_requester if mock else _http_json_request)
    if mock and not base_url:
        resolved_url = "mock://ollama"
    else:
        resolved_url = resolve_ollama_base_url(base_url)

    selected_model = select_smallest_model(
        resolved_url,
        explicit_model=model_name,
        requester=active_requester,
    )
    chat_url = f"{resolved_url.rstrip('/')}/api/chat"

    pack_id, allowed_symbols = _load_allowed_symbols(base_path, pack_path)
    strict_schema = compile_ollama_schema(base_path, pack_path)
    loose_schema = _build_loose_json_schema()

    results_dir.mkdir(parents=True, exist_ok=True)
    ts_tag = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    summary_path = results_dir / f"edge_slm_cfg_bench_{ts_tag}.jsonl"
    turns_path = results_dir / f"edge_slm_cfg_bench_{ts_tag}_turns.jsonl"

    summaries: List[Dict[str, Any]] = []
    turn_records: List[Dict[str, Any]] = []

    for condition in CONDITIONS:
        syntax_error_count = 0
        exec_pass_count = 0
        eval_duration_ns = 0
        eval_count = 0
        prompt_eval_duration_ns = 0

        for turn_idx in range(turns_per_condition):
            task = BENCHMARK_TASKS[turn_idx % len(BENCHMARK_TASKS)]
            req_payload = _build_chat_payload(
                condition=condition,
                model=selected_model,
                task=task,
                pack_id=pack_id,
                allowed_symbols=allowed_symbols,
                strict_schema=strict_schema,
                loose_schema=loose_schema,
                num_predict=num_predict,
            )
            resp = active_requester(chat_url, payload=req_payload, timeout_sec=timeout_sec)

            turn_eval_ns = int(resp.get("eval_duration") or 0)
            turn_eval_cnt = int(resp.get("eval_count") or 0)
            turn_prompt_ns = int(resp.get("prompt_eval_duration") or 0)
            eval_duration_ns += turn_eval_ns
            eval_count += turn_eval_cnt
            prompt_eval_duration_ns += turn_prompt_ns

            msg = resp.get("message") or {}
            content = str(msg.get("content") or "")
            syntax_ok, exec_pass, detail = evaluate_turn_response(
                condition=condition,
                content=content,
                base_path=base_path,
                pack_path=pack_path,
                allowed_symbols=allowed_symbols,
            )
            if not syntax_ok:
                syntax_error_count += 1
            if exec_pass:
                exec_pass_count += 1

            turn_records.append(
                {
                    "record_type": "turn",
                    "condition": condition,
                    "model": selected_model,
                    "turn_index": turn_idx,
                    "task_id": task["task_id"],
                    "syntax_ok": syntax_ok,
                    "exec_pass": exec_pass,
                    "eval_duration_ns": turn_eval_ns,
                    "eval_count": turn_eval_cnt,
                    "prompt_eval_duration_ns": turn_prompt_ns,
                    "detail": detail,
                    "raw_content": content,
                }
            )

        summaries.append(
            {
                "record_type": "summary",
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "pack_id": pack_id,
                "model": selected_model,
                "condition": condition,
                "syntax_error_count": syntax_error_count,
                "total_turns": turns_per_condition,
                "eval_duration_ns": eval_duration_ns,
                "eval_count": eval_count,
                "prompt_eval_duration_ns": prompt_eval_duration_ns,
                "exec_pass_count": exec_pass_count,
            }
        )

    with summary_path.open("w", encoding="utf-8") as handle:
        for row in summaries:
            handle.write(json.dumps(row, ensure_ascii=True) + "\n")

    with turns_path.open("w", encoding="utf-8") as handle:
        for row in turn_records:
            handle.write(json.dumps(row, ensure_ascii=True) + "\n")

    return summaries, summary_path


def _build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run 4-condition Ollama CFG smoke/full benchmark for TOAI-elegant-lang v6.0."
    )
    parser.add_argument("--turns", type=int, default=3, help="Turns per condition (default: 3).")
    parser.add_argument("--base-url", default=None, help="Ollama base URL override.")
    parser.add_argument("--model", default=None, help="Explicit model name override.")
    parser.add_argument("--base-128", default=str(DEFAULT_BASE_128_PATH), help="Path to base_128.json.")
    parser.add_argument("--pack", default=str(DEFAULT_PACK_PATH), help="Path to Domain-128 pack JSON.")
    parser.add_argument("--results-dir", default=str(DEFAULT_RESULTS_DIR), help="Output JSONL directory.")
    parser.add_argument("--num-predict", type=int, default=1024, help="Max predicted tokens per turn.")
    parser.add_argument("--timeout", type=float, default=180.0, help="HTTP timeout in seconds.")
    parser.add_argument("--mock", action="store_true", help="Run using deterministic mock requester.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_cli_parser()
    args = parser.parse_args(argv)
    try:
        summaries, out_path = run_benchmark(
            turns_per_condition=args.turns,
            base_path=Path(args.base_128),
            pack_path=Path(args.pack),
            results_dir=Path(args.results_dir),
            base_url=args.base_url,
            model_name=args.model,
            num_predict=args.num_predict,
            timeout_sec=args.timeout,
            mock=args.mock,
        )
    except (RuntimeError, ValueError, urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({"results_path": str(out_path), "summaries": summaries}, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
