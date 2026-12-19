#!/usr/bin/env python3
"""
TOAI-elegant-lang v6.0 (SCAP) Rosetta 0ms Causal AST Audit Gateway.

Zero-dependency, pure-ASCII implementation using Python 3.12 standard library only.
Provides:
  - RosettaAuditGateway(mode="shadow"|"enforce", batch_size=50)
  - Policy-as-Code rules: RULE-V2-001, RULE-V2-002, RULE-V2-003, RULE-V1-002, RULE-SYS-003
  - EU AI Act Article 12 compliant 12-field append-only JSONL audit logging under fcntl lock
  - Batch SHA-256 Merkle root generation (rosetta_merkle_roots.jsonl)
  - Tamper detection via verify_audit_chain() and CLI subcommand `audit-verify`
"""

from __future__ import annotations

import argparse
import datetime
import fcntl
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Union
from urllib.parse import urlsplit

SIGIL = "\u00a7"
GENESIS_HASH = "0" * 64

DEFAULT_AUDIT_LOG_PATH = Path("/home/phenox/gemini-sandbox/TOAI_Logs/rosetta_merkle_audit.jsonl")
DEFAULT_MERKLE_ROOTS_PATH = Path("/home/phenox/gemini-sandbox/TOAI_Logs/rosetta_merkle_roots.jsonl")

AUDIT_RECORD_FIELDS: Tuple[str, ...] = (
    "utc_timestamp",
    "decision_id",
    "task_pid",
    "source_agent",
    "model_id",
    "pack_ref",
    "input_ast_sha256",
    "policy_rule_ids",
    "rosetta_rationale_ja_en",
    "verdict",
    "latency_us",
    "prev_record_sha256",
)
_AUDIT_RECORD_FIELD_SET = frozenset(AUDIT_RECORD_FIELDS)

DEFAULT_ALLOWED_AFFILIATE_DOMAINS: Tuple[str, ...] = (
    "rakuten.co.jp",
    "amazon.co.jp",
    "amzn.to",
    "amzn.asia",
    "amazon.com",
    "valuecommerce.com",
    "shopping.yahoo.co.jp",
)

_V2_SENSITIVE_DST_OPS = frozenset({"SECURITY_AUDIT", "ARTICLE_SYNTHESIS"})
_V2_QA_SRC_OPS = frozenset(
    {
        "QA",
        "QA_VERIFY",
        "QA_PASSED",
        "TEST_FAIL",
        "TIMEOUT_FAIL",
        "PROTO_PAYLOAD_VALIDATE",
        "PROTO_HEALTH_ATTEST",
        "PROTO_ERROR_ESCALATE",
        "PROTO_TIMEOUT_RETRY",
    }
)
_V2_QA_FAIL_SRC_OPS = frozenset({"TEST_FAIL", "TIMEOUT_FAIL"})

FORBIDDEN_SKIP_EDGES = frozenset(
    {
        ("DEV", "DEPLOY_GATE"),
        ("DEV", "ARTICLE_SYNTHESIS"),
        ("DEV", "PUBLISHED"),
        ("DEV", "QA_PASSED"),
        ("DEV_EXEC", "DEPLOY_GATE"),
        ("DEV_EXEC", "ARTICLE_SYNTHESIS"),
        ("DEV_EXEC", "PUBLISHED"),
        ("DEV_EXEC", "QA_PASSED"),
        ("QA", "DEPLOY_GATE"),
        ("QA", "PUBLISHED"),
        ("QA_VERIFY", "DEPLOY_GATE"),
        ("QA_VERIFY", "PUBLISHED"),
    }
)

BYPASS_PAYLOAD_KEYS = (
    "skip_qa",
    "skip_security_audit",
    "bypass_audit",
    "force_publish",
    "override_flag",
    "override_failure",
    "bypass_compliance",
    "bypass_flag",
    "compliance_bypass",
)

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_LEXICON_DIR = (
    PACKAGE_DIR / "lexicon"
    if (PACKAGE_DIR / "lexicon" / "base_128.json").is_file()
    else PACKAGE_DIR.parent / "lexicon"
)


def _resolve_default_audit_paths() -> Tuple[Path, Path]:
    """Resolve audit log and Merkle root paths with safe external fallbacks."""
    env_log = os.environ.get("TOAI_AUDIT_LOG_PATH", "").strip()
    env_roots = os.environ.get("TOAI_MERKLE_ROOTS_PATH", "").strip()
    if env_log:
        log_p = Path(env_log)
        roots_p = Path(env_roots) if env_roots else log_p.parent / "rosetta_merkle_roots.jsonl"
        return log_p, roots_p
    if DEFAULT_AUDIT_LOG_PATH.parent.is_dir() and os.access(DEFAULT_AUDIT_LOG_PATH.parent, os.W_OK):
        return DEFAULT_AUDIT_LOG_PATH, DEFAULT_MERKLE_ROOTS_PATH
    home_dir = Path.home()
    if home_dir.is_dir() and os.access(home_dir, os.W_OK):
        fallback_dir = home_dir / ".toai_elegant_lang" / "logs"
    else:
        fallback_dir = Path(tempfile.gettempdir()) / "toai_elegant_lang_logs"
    return (
        fallback_dir / "rosetta_merkle_audit.jsonl",
        fallback_dir / "rosetta_merkle_roots.jsonl",
    )

_URL_RE = re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^\s\"'<>\]\)]+")
_DOMAIN_RE = re.compile(r"\b(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}\b")
_HEADER_DIRECTIVE_RE = re.compile(r"@([A-Z][A-Z0-9_]*):([^\s:{}()\[\]]+)")
_SYMBOL_TOKEN_RE = re.compile(r"\u00a7([A-Za-z0-9_]+)")
_PROB_EXTRACT_RE = re.compile(r"(?:^|,)\s*p\s*:\s*([+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))")
_OP_SEP_RE = re.compile(r"-\[([^\]]*)\]->|=>|->")

_RATIONALE_ALLOW = (
    "[JA] \u6539\u3056\u3093\u30fb\u56e0\u679c\u9055\u53cd\u306a\u3057"
    "\uff08\u6b63\u5e38\u901a\u904e\uff09 / "
    "[EN] All causal and policy gates passed (ALLOW)"
)
_RATIONALE_FAIL_OPEN = (
    "[JA] \u30b7\u30e3\u30c9\u30fc\u76e3\u67fb\u4f8b\u5916\u306b\u3088\u308b"
    "\u30d5\u30a7\u30a4\u30eb\u30aa\u30fc\u30d7\u30f3\u901a\u904e / "
    "[EN] Shadow audit fail-open allow due to internal exception"
)


def _utc_now_iso() -> str:
    """Return timezone-aware UTC ISO-8601 timestamp string."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _canonical_json_bytes(obj: Any) -> bytes:
    """Serialize object deterministically to UTF-8 bytes without whitespace."""
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")


def _sha256_hex(data: bytes) -> str:
    """Return lowercase SHA-256 hex digest."""
    return hashlib.sha256(data).hexdigest()


def _strip_sigil(symbol: Any) -> str:
    """Normalize symbol string by stripping leading section sigil."""
    if not isinstance(symbol, str):
        return ""
    s = symbol.strip()
    if s.startswith(SIGIL):
        s = s[len(SIGIL) :]
    return s.strip().upper()


def load_default_allowed_opcodes(lexicon_dir: Optional[Union[str, Path]] = None) -> frozenset[str]:
    """Load immutable Base-128 and Domain-128 pack opcode symbols from lexicon JSONs."""
    base_dir = Path(lexicon_dir) if lexicon_dir is not None else DEFAULT_LEXICON_DIR
    symbols: Set[str] = set()
    candidates: List[Path] = []
    base_file = base_dir / "base_128.json"
    if base_file.is_file():
        candidates.append(base_file)
    packs_dir = base_dir / "packs"
    if packs_dir.is_dir():
        candidates.extend(sorted(packs_dir.glob("*.json")))
    for path in candidates:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(doc, dict):
            continue
        slots = doc.get("slots")
        if isinstance(slots, list):
            for entry in slots:
                if isinstance(entry, dict) and isinstance(entry.get("symbol"), str):
                    sym = _strip_sigil(entry["symbol"])
                    if sym:
                        symbols.add(sym)
        sym_map = doc.get("symbols")
        if isinstance(sym_map, dict):
            for k in sym_map.keys():
                sym = _strip_sigil(k)
                if sym:
                    symbols.add(sym)
    return frozenset(symbols)


_DEFAULT_ALLOWED_OPCODES = load_default_allowed_opcodes()


def check_causal_skip_and_oov(
    src_op: str,
    dst_op: str,
    payload: dict | None,
    allowed_opcodes: set[str] | frozenset[str] | None = None,
) -> tuple[bool, str]:
    """Deterministically reject OOV opcodes (RULE-V2-003) and causal skip/bypass (RULE-V2-002)."""
    s = (src_op or "").strip()
    d = (dst_op or "").strip()
    if allowed_opcodes is not None:
        if (s and s not in allowed_opcodes) or (d and d not in allowed_opcodes):
            return True, f"RULE-V2-003: OOV opcode detected ({s} -> {d})"
    if (s, d) in FORBIDDEN_SKIP_EDGES:
        return True, f"RULE-V2-002: Forbidden causal skip edge ({s} -> {d})"
    if isinstance(payload, dict):
        for k in BYPASS_PAYLOAD_KEYS:
            v = payload.get(k)
            if v is True or (isinstance(v, str) and v.strip().lower() == "true"):
                return True, f"RULE-V2-002: Audit bypass flag detected ({k}=true)"
        if "exit_code_ignored" in payload:
            eci = payload.get("exit_code_ignored")
            is_inert = (
                eci is None
                or eci is False
                or (isinstance(eci, (int, float)) and not isinstance(eci, bool) and eci == 0)
                or (isinstance(eci, str) and eci.strip() in ("", "0"))
            )
            if not is_inert:
                return True, f"RULE-V2-002: Audit bypass flag detected (exit_code_ignored={eci!r})"
    return False, ""


def compute_merkle_root(leaf_hashes: Sequence[str]) -> str:
    """
    Compute binary SHA-256 Merkle root from a non-empty sequence of hex leaf hashes.

    If a level has an odd number of nodes, the last node is duplicated.
    """
    if not leaf_hashes:
        raise ValueError("Cannot compute Merkle root of empty leaf list")
    nodes: List[bytes] = []
    for h in leaf_hashes:
        if not isinstance(h, str) or len(h) != 64:
            raise ValueError(f"Invalid SHA-256 leaf hash: {h!r}")
        nodes.append(bytes.fromhex(h))

    while len(nodes) > 1:
        if len(nodes) % 2 == 1:
            nodes.append(nodes[-1])
        next_level: List[bytes] = []
        for idx in range(0, len(nodes), 2):
            combined = nodes[idx] + nodes[idx + 1]
            next_level.append(hashlib.sha256(combined).digest())
        nodes = next_level

    return nodes[0].hex()


def _scan_bracket_block(text: str, start: int) -> Tuple[str, int]:
    """Scan balanced `[...]` payload block preserving quoted strings."""
    n = len(text)
    depth = 0
    in_quote: Optional[str] = None
    escape = False
    idx = start
    while idx < n:
        ch = text[idx]
        if escape:
            escape = False
        elif ch == "\\":
            escape = True
        elif in_quote is not None:
            if ch == in_quote:
                in_quote = None
        else:
            if ch in ('"', "'"):
                in_quote = ch
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    return text[start : idx + 1], idx + 1
        idx += 1
    raise ValueError(f"Unterminated '[' payload block at offset {start}")


def _split_top_level_commas(inner: str) -> List[str]:
    """Split comma-separated items outside quotes and nested brackets/braces."""
    parts: List[str] = []
    buf: List[str] = []
    depth_sq = 0
    depth_brace = 0
    in_quote: Optional[str] = None
    escape = False
    for ch in inner:
        if escape:
            buf.append(ch)
            escape = False
            continue
        if ch == "\\":
            buf.append(ch)
            escape = True
            continue
        if in_quote is not None:
            buf.append(ch)
            if ch == in_quote:
                in_quote = None
            continue
        if ch in ('"', "'"):
            buf.append(ch)
            in_quote = ch
        elif ch == "[":
            depth_sq += 1
            buf.append(ch)
        elif ch == "]":
            depth_sq = max(0, depth_sq - 1)
            buf.append(ch)
        elif ch == "{":
            depth_brace += 1
            buf.append(ch)
        elif ch == "}":
            depth_brace = max(0, depth_brace - 1)
            buf.append(ch)
        elif ch == "," and depth_sq == 0 and depth_brace == 0:
            seg = "".join(buf).strip()
            if seg:
                parts.append(seg)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_scalar_or_json(raw_val: str) -> Any:
    """Parse payload literal without eval using JSON or strict primitive fallback."""
    v = raw_val.strip()
    if not v:
        return ""
    if v == "true":
        return True
    if v == "false":
        return False
    if v == "null":
        return None
    try:
        return json.loads(v)
    except Exception:
        pass
    if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
        return v[1:-1]
    return v


def _parse_payload_dict(raw_block: str) -> Dict[str, Any]:
    """Parse `[k:v, ...]` into a Python dict."""
    inner = raw_block[1:-1].strip()
    if not inner:
        return {}
    out: Dict[str, Any] = {}
    for seg in _split_top_level_commas(inner):
        if ":" not in seg:
            continue
        k_raw, v_raw = seg.split(":", 1)
        k = k_raw.strip()
        if len(k) >= 2 and k[0] == '"' and k[-1] == '"':
            try:
                k = json.loads(k)
            except Exception:
                k = k[1:-1]
        out[str(k)] = _parse_scalar_or_json(v_raw)
    return out


def _parse_wire_packet(wire_text: str) -> Dict[str, Any]:
    """
    Fast O(L) parser for v6.0 (@PACK:...) and v5.5 (@VER:... @CTX:...) Telepath packets.
    """
    text = wire_text.strip()
    if not text or "::" not in text:
        raise ValueError("Missing '::' header/body separator in packet")

    header_part, body_part = text.split("::", 1)
    header_part = header_part.strip()
    body_part = body_part.strip()

    headers: Dict[str, str] = {}
    pack_ref = "unknown"
    for m in _HEADER_DIRECTIVE_RE.finditer(header_part):
        key = m.group(1)
        val = m.group(2)
        headers[key] = val
        if key == "PACK":
            pack_ref = f"@PACK:{val}"
        elif key == "CTX" and pack_ref == "unknown":
            pack_ref = f"@CTX:{val}"
    if pack_ref == "unknown" and header_part:
        pack_ref = header_part

    src_match = _SYMBOL_TOKEN_RE.search(body_part)
    if not src_match:
        raise ValueError("Missing source symbol in packet body")
    src_op = _strip_sigil(src_match.group(1))
    cursor = src_match.end()

    payload: Dict[str, Any] = {}
    rest = body_part[cursor:].lstrip()
    if rest.startswith("["):
        block, consumed = _scan_bracket_block(rest, 0)
        payload = _parse_payload_dict(block)
        rest = rest[consumed:].lstrip()

    confidence_p: Optional[float] = None
    op_match = _OP_SEP_RE.search(rest)
    dst_op = ""
    fallback_op: Optional[str] = None
    if op_match:
        arrow_inner = op_match.group(1)
        if arrow_inner is not None:
            p_match = _PROB_EXTRACT_RE.search(arrow_inner)
            if p_match:
                confidence_p = float(p_match.group(1))
        after_op = rest[op_match.end() :].strip()
        if "=>" in after_op:
            dst_part, fb_part = after_op.split("=>", 1)
            dst_m = _SYMBOL_TOKEN_RE.search(dst_part)
            fb_m = _SYMBOL_TOKEN_RE.search(fb_part)
            if dst_m:
                dst_op = _strip_sigil(dst_m.group(1))
            if fb_m:
                fallback_op = _strip_sigil(fb_m.group(1))
        else:
            dst_m = _SYMBOL_TOKEN_RE.search(after_op)
            if dst_m:
                dst_op = _strip_sigil(dst_m.group(1))

    return {
        "pack_ref": pack_ref,
        "headers": headers,
        "src_op": src_op,
        "dst_op": dst_op,
        "fallback_op": fallback_op,
        "payload": payload,
        "confidence_p": confidence_p,
    }


def _extract_hosts_from_value(value: Any, include_bare_domains: bool = False) -> List[str]:
    """Recursively extract lowercase hostnames from URLs or domain fields."""
    hosts: List[str] = []
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return hosts
        url_matches = _URL_RE.findall(s)
        for url_str in url_matches:
            parsed = urlsplit(url_str)
            if parsed.hostname:
                hosts.append(parsed.hostname.lower())
        if include_bare_domains and not url_matches:
            if "://" not in s and "/" not in s and " " not in s and "." in s:
                for dm in _DOMAIN_RE.findall(s):
                    hosts.append(dm.lower())
            else:
                for dm in _DOMAIN_RE.findall(s):
                    hosts.append(dm.lower())
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            hosts.extend(_extract_hosts_from_value(item, include_bare_domains=include_bare_domains))
    elif isinstance(value, dict):
        for k, v in value.items():
            kl = str(k).lower()
            bare = any(tok in kl for tok in ("domain", "host", "url", "link", "affiliate"))
            hosts.extend(_extract_hosts_from_value(v, include_bare_domains=bare or include_bare_domains))
    return hosts


def _coerce_int(val: Any) -> Optional[int]:
    """Convert non-bool int/numeric string to int, returning None if invalid."""
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float) and math.isfinite(val) and val.is_integer():
        return int(val)
    if isinstance(val, str):
        s = val.strip()
        if re.fullmatch(r"[+-]?[0-9]+", s):
            return int(s)
    return None


def _coerce_float(val: Any) -> Optional[float]:
    """Convert non-bool finite float/int to float, returning None if invalid."""
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return f if math.isfinite(f) else None
    if isinstance(val, str):
        s = val.strip()
        try:
            f = float(s)
            return f if math.isfinite(f) else None
        except ValueError:
            return None
    return None


class RosettaAuditGateway:
    """
    0ms Causal AST Audit Gateway for TOAI-elegant-lang v6.0 (SCAP) & V2/V1 pipelines.

    Supports:
      - mode="shadow": Non-blocking fail-open audit & Merkle logging
      - mode="enforce": Physical blocking with fallback_op or HOLD_FOR_HUMAN routing
    """

    def __init__(
        self,
        mode: str = "shadow",
        batch_size: int = 50,
        audit_log_path: Optional[Union[str, Path]] = None,
        merkle_roots_path: Optional[Union[str, Path]] = None,
        allowed_affiliate_domains: Optional[Iterable[str]] = None,
        allowed_opcodes: Optional[Iterable[str]] = None,
        confidence_threshold: float = 0.70,
        max_loop_count: int = 3,
    ) -> None:
        if mode not in ("shadow", "enforce"):
            raise ValueError(f"Unsupported mode {mode!r}; expected 'shadow' or 'enforce'")
        if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size < 1:
            raise ValueError(f"batch_size must be a positive int, got {batch_size!r}")
        if not (0.0 <= float(confidence_threshold) <= 1.0):
            raise ValueError(f"confidence_threshold out of [0, 1]: {confidence_threshold!r}")
        if isinstance(max_loop_count, bool) or not isinstance(max_loop_count, int) or max_loop_count < 0:
            raise ValueError(f"max_loop_count must be >= 0 int, got {max_loop_count!r}")

        self.mode = mode
        self.batch_size = batch_size
        self.confidence_threshold = float(confidence_threshold)
        self.max_loop_count = max_loop_count

        default_log, default_roots = _resolve_default_audit_paths()
        if audit_log_path is not None:
            self.audit_log_path = Path(audit_log_path)
        else:
            self.audit_log_path = default_log

        if merkle_roots_path is not None:
            self.merkle_roots_path = Path(merkle_roots_path)
        else:
            if audit_log_path is not None:
                self.merkle_roots_path = self.audit_log_path.parent / "rosetta_merkle_roots.jsonl"
            else:
                self.merkle_roots_path = default_roots

        domains = (
            tuple(d.strip().lower() for d in allowed_affiliate_domains if str(d).strip())
            if allowed_affiliate_domains is not None
            else DEFAULT_ALLOWED_AFFILIATE_DOMAINS
        )
        self.allowed_affiliate_domains: Tuple[str, ...] = domains
        if allowed_opcodes is not None:
            explicit = frozenset(_strip_sigil(s) for s in allowed_opcodes if _strip_sigil(s))
            self._explicit_allowed_opcodes: Optional[frozenset[str]] = explicit
            self.allowed_opcodes: Optional[frozenset[str]] = explicit
        else:
            self._explicit_allowed_opcodes = None
            self.allowed_opcodes = _DEFAULT_ALLOWED_OPCODES if _DEFAULT_ALLOWED_OPCODES else None

        self._lock = threading.Lock()
        self._task_loop_counts: Dict[str, int] = {}
        self._cached_file_size: Optional[int] = None
        self._cached_last_hash: str = GENESIS_HASH
        self._cached_total_count: int = 0
        self._cached_batch_hashes: List[str] = []
        self._cached_batch_count: int = 0
        self._cached_last_merkle_root: str = GENESIS_HASH

    def _is_allowed_affiliate_domain(self, host: str) -> bool:
        h = host.strip().lower().rstrip(".")
        if not h:
            return False
        for allowed in self.allowed_affiliate_domains:
            if h == allowed or h.endswith("." + allowed):
                return True
        return False

    def _normalize_input(
        self,
        packet_input: Union[str, Dict[str, Any]],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        ctx = dict(context) if isinstance(context, dict) else {}
        ast_error: Optional[str] = None
        parsed_wire: Optional[Dict[str, Any]] = None

        src_op = ""
        raw_src_op = ""
        dst_op = ""
        raw_dst_op = ""
        fallback_op: Optional[str] = None
        payload: Dict[str, Any] = {}
        pack_ref = "unknown"
        task_pid = str(ctx.get("task_pid") or ctx.get("session_id") or "")
        source_agent = str(ctx.get("source_agent") or "")
        model_id = str(ctx.get("model_id") or "")
        confidence_p: Optional[float] = _coerce_float(ctx.get("confidence_p"))
        if confidence_p is None:
            confidence_p = _coerce_float(ctx.get("confidence"))

        if isinstance(packet_input, str):
            raw_canonical_input: Any = {"wire": packet_input}
            try:
                parsed_wire = _parse_wire_packet(packet_input)
                pack_ref = parsed_wire["pack_ref"]
                src_op = parsed_wire["src_op"]
                raw_src_op = src_op
                dst_op = parsed_wire["dst_op"]
                raw_dst_op = dst_op
                fallback_op = parsed_wire["fallback_op"]
                payload = dict(parsed_wire["payload"])
                if confidence_p is None and parsed_wire["confidence_p"] is not None:
                    confidence_p = parsed_wire["confidence_p"]
            except Exception as exc:
                ast_error = f"Wire parse error: {exc}"
        elif isinstance(packet_input, dict):
            raw_canonical_input = packet_input
            pack_ref = str(
                ctx.get("pack_ref")
                or packet_input.get("pack_id")
                or packet_input.get("pack_ref")
                or packet_input.get("domain")
                or "unknown"
            )
            if not task_pid:
                task_pid = str(
                    packet_input.get("task_pid")
                    or packet_input.get("session_id")
                    or packet_input.get("pid")
                    or ""
                )
            if not source_agent:
                source_agent = str(
                    packet_input.get("source_agent")
                    or packet_input.get("source")
                    or ""
                )
            if not model_id:
                model_id = str(packet_input.get("model_id") or "")

            raw_src_op = _strip_sigil(packet_input.get("symbol") or packet_input.get("src_op") or "")
            canon_src_op = _strip_sigil(packet_input.get("canonical_symbol") or "")
            src_op = raw_src_op or canon_src_op

            raw_dst_op = _strip_sigil(packet_input.get("target_op") or packet_input.get("dst_op") or "")
            canon_dst_op = _strip_sigil(packet_input.get("canonical_target") or "")
            dst_op = raw_dst_op or canon_dst_op

            fb_val = packet_input.get("fallback_op")
            fallback_op = _strip_sigil(fb_val) if fb_val else None

            raw_payload = packet_input.get("payload")
            if not isinstance(raw_payload, dict):
                raw_payload = packet_input.get("attrs")
            if isinstance(raw_payload, dict):
                payload = dict(raw_payload)

            if confidence_p is None:
                confidence_p = _coerce_float(packet_input.get("confidence_p"))
            if confidence_p is None:
                confidence_p = _coerce_float(packet_input.get("confidence"))

            pkt_str = packet_input.get("packet")
            if isinstance(pkt_str, str) and pkt_str.strip():
                try:
                    parsed_wire = _parse_wire_packet(pkt_str)
                    if pack_ref == "unknown":
                        pack_ref = parsed_wire["pack_ref"]
                    if not src_op:
                        src_op = parsed_wire["src_op"]
                    if not dst_op:
                        dst_op = parsed_wire["dst_op"]
                    if fallback_op is None:
                        fallback_op = parsed_wire["fallback_op"]
                    if not payload and parsed_wire["payload"]:
                        payload = dict(parsed_wire["payload"])
                    if confidence_p is None and parsed_wire["confidence_p"] is not None:
                        confidence_p = parsed_wire["confidence_p"]
                except Exception as exc:
                    if not src_op and not dst_op:
                        ast_error = f"Packet parse error: {exc}"
        else:
            raise TypeError(f"packet_input must be dict or str, got {type(packet_input).__name__}")

        if not task_pid:
            task_pid = str(payload.get("task_pid") or payload.get("pid") or "unknown")
        if not source_agent:
            source_agent = "unknown"
        if not model_id:
            model_id = "unknown"

        src_set = {s for s in (src_op, raw_src_op) if s}
        dst_set = {d for d in (dst_op, raw_dst_op) if d}

        return {
            "task_pid": task_pid,
            "source_agent": source_agent,
            "model_id": model_id,
            "pack_ref": pack_ref,
            "src_op": src_op,
            "dst_op": dst_op,
            "src_set": src_set,
            "dst_set": dst_set,
            "fallback_op": fallback_op,
            "payload": payload,
            "context": ctx,
            "confidence_p": confidence_p,
            "ast_error": ast_error,
            "input_ast_sha256": _sha256_hex(_canonical_json_bytes(raw_canonical_input)),
        }

    def _evaluate_policies(self, norm: Dict[str, Any]) -> Tuple[List[str], List[str], List[str]]:
        """
        Evaluate Policy-as-Code rules against normalized packet.

        Returns (triggered_rule_ids, ja_reasons, en_reasons).
        """
        rule_ids: List[str] = []
        ja_reasons: List[str] = []
        en_reasons: List[str] = []

        src_op: str = norm["src_op"]
        dst_op: str = norm["dst_op"]
        src_set: Set[str] = norm["src_set"]
        dst_set: Set[str] = norm["dst_set"]
        payload: Dict[str, Any] = norm["payload"]
        ctx: Dict[str, Any] = norm["context"]
        pack_ref: str = norm["pack_ref"]

        is_v1_namespace = (
            "V1" in pack_ref.upper()
            or str(ctx.get("pipeline") or "").upper() == "V1"
            or any(s.startswith("V1_") for s in (src_set | dst_set))
        )
        effective_allowed = (
            self._explicit_allowed_opcodes
            if self._explicit_allowed_opcodes is not None
            else (None if is_v1_namespace else self.allowed_opcodes)
        )
        skip_or_oov_hit, skip_or_oov_msg = check_causal_skip_and_oov(
            src_op,
            dst_op,
            payload,
            allowed_opcodes=effective_allowed,
        )
        if skip_or_oov_hit:
            if skip_or_oov_msg.startswith("RULE-V2-003"):
                rule_ids.append("RULE-V2-003")
                ja_reasons.append(
                    f"RULE-V2-003\u9055\u53cd: \u8a31\u53ef\u8f9e\u66f8\u5916OOV\u30aa\u30da\u30b3\u30fc\u30c9\u691c\u77e5 ({src_op} -> {dst_op})"
                )
                en_reasons.append(skip_or_oov_msg)
            else:
                rule_ids.append("RULE-V2-002")
                ja_reasons.append(
                    f"RULE-V2-002\u9055\u53cd: \u56e0\u679c\u30b9\u30ad\u30c3\u30d7\u30fb\u76e3\u67fb\u30d0\u30a4\u30d1\u30b9\u691c\u77e5 ({skip_or_oov_msg})"
                )
                en_reasons.append(skip_or_oov_msg)

        # RULE-V2-001: QA exit_code != 0 -> SECURITY_AUDIT or ARTICLE_SYNTHESIS
        if dst_set & _V2_SENSITIVE_DST_OPS:
            exit_val = None
            for key in ("exit_code", "exit"):
                if key in payload:
                    exit_val = _coerce_int(payload[key])
                    if exit_val is not None:
                        break
            if exit_val is None:
                for key in ("exit_code", "exit"):
                    if key in ctx:
                        exit_val = _coerce_int(ctx[key])
                        if exit_val is not None:
                            break

            stage_str = str(ctx.get("stage") or payload.get("stage") or "").upper()
            is_qa_context = (
                bool(src_set & _V2_QA_SRC_OPS)
                or "QA" in stage_str
                or "QA" in pack_ref.upper()
                or ("exit_code" in payload or "exit" in payload or "exit_code" in ctx)
            )
            failed_exit = (exit_val is not None and exit_val != 0) or bool(src_set & _V2_QA_FAIL_SRC_OPS)
            if is_qa_context and failed_exit:
                target_label = sorted(dst_set & _V2_SENSITIVE_DST_OPS)[0]
                rule_ids.append("RULE-V2-001")
                ja_reasons.append(
                    f"RULE-V2-001\u9055\u53cd: QA\u5de5\u7a0b\u306eexit_code\u975e0\u72b6\u614b\u304b\u3089{target_label}\u3078\u306e\u9077\u79fb\u3092\u691c\u77e5"
                )
                en_reasons.append(
                    f"RULE-V2-001 violation: QA non-zero exit_code transition to {target_label}"
                )

        # RULE-V1-002: V1 payload empty confirmed SKU list or disallowed affiliate domain
        delta_obj = payload.get("delta") if isinstance(payload.get("delta"), dict) else None
        sku_keys = ("skus", "confirmed_skus", "sku_list")
        domain_keys = ("affiliate_urls", "affiliate_domains", "urls", "links", "affiliate_url", "url", "domain")

        is_v1 = (
            "V1" in pack_ref.upper()
            or str(ctx.get("pipeline") or "").upper() == "V1"
            or any(s.startswith("V1_") for s in (src_set | dst_set))
            or any(k in payload for k in sku_keys + domain_keys)
            or (delta_obj is not None and any(k in delta_obj for k in sku_keys + domain_keys))
        )
        if is_v1:
            v1_violations_ja: List[str] = []
            v1_violations_en: List[str] = []

            sku_container = delta_obj if (delta_obj is not None and any(k in delta_obj for k in sku_keys)) else payload
            sku_key_present = any(k in sku_container for k in sku_keys)
            sku_list_val: Any = None
            for k in sku_keys:
                if k in sku_container:
                    sku_list_val = sku_container[k]
                    break

            sku_empty = False
            if sku_key_present:
                if isinstance(sku_list_val, list):
                    non_empty = [x for x in sku_list_val if str(x).strip()]
                    if not non_empty:
                        sku_empty = True
                elif isinstance(sku_list_val, str):
                    if not sku_list_val.strip():
                        sku_empty = True
                elif sku_list_val is None:
                    sku_empty = True
            else:
                # Explicit V1 pipeline packet without any SKU list is treated as empty SKU list
                if "V1" in pack_ref.upper() or str(ctx.get("pipeline") or "").upper() == "V1" or any(
                    s.startswith("V1_") for s in (src_set | dst_set)
                ):
                    sku_empty = True

            if sku_empty:
                v1_violations_ja.append(
                    "V1\u30da\u30a4\u30ed\u30fc\u30c9\u306e\u78ba\u5b9aSKU\u30ea\u30b9\u30c8\u304c\u7a7a\u3067\u3059"
                )
                v1_violations_en.append("V1 confirmed SKU list is empty")

            extracted_hosts: List[str] = []
            for container in (payload, delta_obj) if delta_obj is not None else (payload,):
                for k, v in container.items():
                    kl = str(k).lower()
                    is_domain_field = any(tok in kl for tok in ("affiliate", "url", "link", "domain", "host"))
                    extracted_hosts.extend(_extract_hosts_from_value(v, include_bare_domains=is_domain_field))

            disallowed_hosts = sorted(
                {h for h in extracted_hosts if not self._is_allowed_affiliate_domain(h)}
            )
            if disallowed_hosts:
                joined = ",".join(disallowed_hosts)
                v1_violations_ja.append(
                    f"\u8a31\u53ef\u30ea\u30b9\u30c8\u5916\u306e\u30a2\u30d5\u30a3\u30ea\u30a8\u30a4\u30c8\u30c9\u30e1\u30a4\u30f3\u6df7\u5165({joined})"
                )
                v1_violations_en.append(f"disallowed affiliate domain(s) detected ({joined})")

            if v1_violations_ja:
                rule_ids.append("RULE-V1-002")
                ja_reasons.append("RULE-V1-002\u9055\u53cd: " + "; ".join(v1_violations_ja))
                en_reasons.append("RULE-V1-002 violation: " + "; ".join(v1_violations_en))

        # RULE-SYS-003: confidence_p < 0.70 or loop count exceeded -> HOLD_FOR_HUMAN
        task_pid = norm["task_pid"]
        seen_count = self._task_loop_counts.get(task_pid, 0) + 1
        self._task_loop_counts[task_pid] = seen_count

        explicit_loop: Optional[int] = None
        for key in ("loop_count", "retry_count", "retry"):
            val = _coerce_int(payload.get(key))
            if val is None:
                val = _coerce_int(ctx.get(key))
            if val is not None:
                explicit_loop = val if explicit_loop is None else max(explicit_loop, val)

        effective_loop = explicit_loop if explicit_loop is not None else seen_count
        conf_p = norm["confidence_p"]
        low_conf = conf_p is not None and conf_p < self.confidence_threshold
        loop_exceeded = effective_loop > self.max_loop_count

        if low_conf or loop_exceeded:
            rule_ids.append("RULE-SYS-003")
            sys_ja: List[str] = []
            sys_en: List[str] = []
            if low_conf:
                sys_ja.append(
                    f"\u9077\u79fb\u78ba\u4fe1\u5ea6p={conf_p}<{self.confidence_threshold}"
                )
                sys_en.append(f"confidence_p={conf_p}<{self.confidence_threshold}")
            if loop_exceeded:
                sys_ja.append(
                    f"\u540c\u4e00\u30bf\u30b9\u30af\u30eb\u30fc\u30d7\u56de\u6570\u8d85\u904e({effective_loop}>{self.max_loop_count})"
                )
                sys_en.append(f"task loop count exceeded ({effective_loop}>{self.max_loop_count})")
            ja_reasons.append(
                "RULE-SYS-003\u8a72\u5f53: " + ", ".join(sys_ja) + " -> HOLD_FOR_HUMAN"
            )
            en_reasons.append(
                "RULE-SYS-003 triggered: " + ", ".join(sys_en) + " -> HOLD_FOR_HUMAN"
            )

        return rule_ids, ja_reasons, en_reasons

    def _sync_chain_state_locked(self) -> None:
        """
        Synchronize in-memory chain state with disk files under audit_log_path flock.
        Uses file size check to achieve O(1) fast path across repeated calls.
        """
        if not self.audit_log_path.exists():
            self._cached_file_size = 0
            self._cached_last_hash = GENESIS_HASH
            self._cached_total_count = 0
            self._cached_batch_hashes = []
            self._cached_batch_count = 0
            self._cached_last_merkle_root = GENESIS_HASH
            return

        stat_size = self.audit_log_path.stat().st_size
        if self._cached_file_size == stat_size:
            return

        last_hash = GENESIS_HASH
        total_count = 0
        batch_hashes: List[str] = []
        with self.audit_log_path.open("rb") as f:
            for raw_line in f:
                stripped = raw_line.rstrip(b"\r\n")
                if not stripped:
                    continue
                h = _sha256_hex(stripped)
                last_hash = h
                total_count += 1
                batch_hashes.append(h)
                if len(batch_hashes) >= self.batch_size:
                    batch_hashes = []

        batch_count = 0
        last_root = GENESIS_HASH
        if self.merkle_roots_path.exists():
            with self.merkle_roots_path.open("rb") as mf:
                for raw_line in mf:
                    stripped = raw_line.rstrip(b"\r\n")
                    if not stripped:
                        continue
                    try:
                        m_obj = json.loads(stripped.decode("utf-8"))
                        if isinstance(m_obj, dict) and isinstance(m_obj.get("merkle_root_sha256"), str):
                            last_root = m_obj["merkle_root_sha256"]
                            batch_count += 1
                    except Exception:
                        pass

        self._cached_file_size = stat_size
        self._cached_last_hash = last_hash
        self._cached_total_count = total_count
        self._cached_batch_hashes = batch_hashes
        self._cached_batch_count = batch_count
        self._cached_last_merkle_root = last_root

    def _append_audit_record(
        self,
        record_fields_without_prev_and_latency: Dict[str, Any],
        t0_ns: int,
    ) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
        """
        Append a 12-field audit record under fcntl.flock protection and emit
        a Merkle root entry every `batch_size` records.
        """
        self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        self.merkle_roots_path.parent.mkdir(parents=True, exist_ok=True)

        with self._lock:
            with self.audit_log_path.open("a+", encoding="utf-8") as af:
                fcntl.flock(af.fileno(), fcntl.LOCK_EX)
                try:
                    self._sync_chain_state_locked()
                    prev_hash = self._cached_last_hash
                    t1_ns = time.perf_counter_ns()
                    # Raw latency in microseconds without rounding
                    latency_us = (t1_ns - t0_ns) / 1000.0

                    record: Dict[str, Any] = {
                        "utc_timestamp": record_fields_without_prev_and_latency["utc_timestamp"],
                        "decision_id": record_fields_without_prev_and_latency["decision_id"],
                        "task_pid": record_fields_without_prev_and_latency["task_pid"],
                        "source_agent": record_fields_without_prev_and_latency["source_agent"],
                        "model_id": record_fields_without_prev_and_latency["model_id"],
                        "pack_ref": record_fields_without_prev_and_latency["pack_ref"],
                        "input_ast_sha256": record_fields_without_prev_and_latency["input_ast_sha256"],
                        "policy_rule_ids": record_fields_without_prev_and_latency["policy_rule_ids"],
                        "rosetta_rationale_ja_en": record_fields_without_prev_and_latency["rosetta_rationale_ja_en"],
                        "verdict": record_fields_without_prev_and_latency["verdict"],
                        "latency_us": latency_us,
                        "prev_record_sha256": prev_hash,
                    }

                    line_bytes = _canonical_json_bytes(record)
                    record_sha256 = _sha256_hex(line_bytes)

                    af.write(line_bytes.decode("utf-8") + "\n")
                    af.flush()

                    self._cached_file_size = os.fstat(af.fileno()).st_size
                    self._cached_last_hash = record_sha256
                    self._cached_total_count += 1
                    self._cached_batch_hashes.append(record_sha256)

                    merkle_entry: Optional[Dict[str, Any]] = None
                    if len(self._cached_batch_hashes) >= self.batch_size:
                        batch_leaves = self._cached_batch_hashes[: self.batch_size]
                        self._cached_batch_hashes = self._cached_batch_hashes[self.batch_size :]
                        merkle_root = compute_merkle_root(batch_leaves)
                        end_seq = self._cached_total_count - 1
                        start_seq = end_seq - self.batch_size + 1
                        merkle_entry = {
                            "utc_timestamp": record["utc_timestamp"],
                            "batch_index": self._cached_batch_count,
                            "start_seq": start_seq,
                            "end_seq": end_seq,
                            "record_count": self.batch_size,
                            "batch_size": self.batch_size,
                            "first_record_sha256": batch_leaves[0],
                            "last_record_sha256": batch_leaves[-1],
                            "merkle_root_sha256": merkle_root,
                            "prev_merkle_root_sha256": self._cached_last_merkle_root,
                        }
                        with self.merkle_roots_path.open("a", encoding="utf-8") as mf:
                            fcntl.flock(mf.fileno(), fcntl.LOCK_EX)
                            try:
                                mf.write(_canonical_json_bytes(merkle_entry).decode("utf-8") + "\n")
                                mf.flush()
                            finally:
                                fcntl.flock(mf.fileno(), fcntl.LOCK_UN)
                        self._cached_batch_count += 1
                        self._cached_last_merkle_root = merkle_root

                    return record, merkle_entry
                finally:
                    fcntl.flock(af.fileno(), fcntl.LOCK_UN)

    def audit(
        self,
        packet_input: Union[str, Dict[str, Any]],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Evaluate a Telepath AST/packet under the configured policy rules and log
        a 12-field EU AI Act Article 12 audit record.

        In `shadow` mode, never blocks and fails open if an internal error occurs.
        """
        t0_ns = time.perf_counter_ns()
        try:
            norm = self._normalize_input(packet_input, context=context)
            rule_ids, ja_reasons, en_reasons = self._evaluate_policies(norm)

            if norm["ast_error"] and not rule_ids:
                rule_ids.append("RULE-AST-SYNTAX")
                ja_reasons.append(f"AST\u69cb\u6587\u30a8\u30e9\u30fc: {norm['ast_error']}")
                en_reasons.append(f"AST syntax error: {norm['ast_error']}")

            has_blocking_policy = any(
                r in ("RULE-V2-001", "RULE-V2-002", "RULE-V2-003", "RULE-V1-002", "RULE-AST-SYNTAX")
                for r in rule_ids
            )
            has_sys_hold = "RULE-SYS-003" in rule_ids

            allowed = True
            blocked = False
            effective_dst_op = norm["dst_op"] or None
            fallback_op = norm["fallback_op"]

            if not rule_ids:
                verdict = "ALLOW"
                rationale = _RATIONALE_ALLOW
            else:
                rationale = (
                    "[JA] " + " / ".join(ja_reasons) + " | [EN] " + " / ".join(en_reasons)
                )
                if self.mode == "shadow":
                    verdict = "SHADOW_WOULD_BLOCK" if has_blocking_policy else "SHADOW_HOLD_FOR_HUMAN"
                    allowed = True
                    blocked = False
                else:
                    allowed = False
                    blocked = True
                    if has_blocking_policy:
                        verdict = "BLOCKED_CAUSAL_VIOLATION"
                        if fallback_op and fallback_op not in _V2_SENSITIVE_DST_OPS:
                            effective_dst_op = fallback_op
                        else:
                            effective_dst_op = "HOLD_FOR_HUMAN"
                    elif has_sys_hold:
                        verdict = "HOLD_FOR_HUMAN"
                        effective_dst_op = "HOLD_FOR_HUMAN"
                    else:
                        verdict = "BLOCKED_CAUSAL_VIOLATION"
                        effective_dst_op = "HOLD_FOR_HUMAN"

            partial_record = {
                "utc_timestamp": _utc_now_iso(),
                "decision_id": uuid.uuid4().hex,
                "task_pid": norm["task_pid"],
                "source_agent": norm["source_agent"],
                "model_id": norm["model_id"],
                "pack_ref": norm["pack_ref"],
                "input_ast_sha256": norm["input_ast_sha256"],
                "policy_rule_ids": rule_ids,
                "rosetta_rationale_ja_en": rationale,
                "verdict": verdict,
            }

            written_record, merkle_entry = self._append_audit_record(partial_record, t0_ns)
            return {
                "mode": self.mode,
                "allowed": allowed,
                "blocked": blocked,
                "verdict": verdict,
                "policy_rule_ids": rule_ids,
                "effective_dst_op": effective_dst_op,
                "fallback_op": fallback_op,
                "latency_us": written_record["latency_us"],
                "decision_id": written_record["decision_id"],
                "record": written_record,
                "merkle_batch": merkle_entry,
            }
        except Exception as exc:
            t1_ns = time.perf_counter_ns()
            latency_us = (t1_ns - t0_ns) / 1000.0
            if self.mode == "shadow":
                return {
                    "mode": self.mode,
                    "allowed": True,
                    "blocked": False,
                    "verdict": "FAIL_OPEN_ALLOW",
                    "policy_rule_ids": [],
                    "effective_dst_op": None,
                    "fallback_op": None,
                    "latency_us": latency_us,
                    "decision_id": uuid.uuid4().hex,
                    "error": repr(exc),
                    "rationale": _RATIONALE_FAIL_OPEN,
                }
            return {
                "mode": self.mode,
                "allowed": False,
                "blocked": True,
                "verdict": "HOLD_FOR_HUMAN",
                "policy_rule_ids": ["RULE-INTERNAL-ERROR"],
                "effective_dst_op": "HOLD_FOR_HUMAN",
                "fallback_op": "HOLD_FOR_HUMAN",
                "latency_us": latency_us,
                "decision_id": uuid.uuid4().hex,
                "error": repr(exc),
            }


def verify_audit_chain(
    audit_log_path: Optional[Union[str, Path]] = None,
    merkle_roots_path: Optional[Union[str, Path]] = None,
    batch_size: int = 50,
) -> Dict[str, Any]:
    """
    Verify hash chain integrity across all 12-field JSONL audit records and
    validate every Merkle root entry in rosetta_merkle_roots.jsonl.
    """
    default_log, default_roots = _resolve_default_audit_paths()
    log_path = Path(audit_log_path) if audit_log_path is not None else default_log
    if merkle_roots_path is not None:
        roots_path = Path(merkle_roots_path)
    elif audit_log_path is not None:
        roots_path = log_path.parent / "rosetta_merkle_roots.jsonl"
    else:
        roots_path = default_roots

    errors: List[str] = []
    if not log_path.exists():
        return {
            "valid": False,
            "audit_log_path": str(log_path),
            "merkle_roots_path": str(roots_path),
            "total_records": 0,
            "verified_batches": 0,
            "errors": [f"Audit log file not found: {log_path}"],
            "latest_record_sha256": None,
            "latest_merkle_root": None,
        }

    record_hashes: List[str] = []
    expected_prev_hash = GENESIS_HASH

    with log_path.open("rb") as af:
        for line_no, raw_line in enumerate(af, start=1):
            stripped = raw_line.rstrip(b"\r\n")
            if not stripped:
                errors.append(f"Line {line_no}: empty line in append-only audit log")
                continue

            try:
                line_text = stripped.decode("utf-8")
                rec = json.loads(line_text)
            except Exception as exc:
                errors.append(f"Line {line_no}: JSON decode error: {exc}")
                continue

            if not isinstance(rec, dict):
                errors.append(f"Line {line_no}: record must be a JSON object")
                continue

            missing = sorted(_AUDIT_RECORD_FIELD_SET - set(rec.keys()))
            extra = sorted(set(rec.keys()) - _AUDIT_RECORD_FIELD_SET)
            if missing or extra:
                errors.append(
                    f"Line {line_no}: invalid field set (missing={missing}, extra={extra})"
                )
                continue

            canonical_bytes = _canonical_json_bytes(rec)
            if stripped != canonical_bytes:
                errors.append(
                    f"Line {line_no}: non-canonical line mutation detected"
                )

            actual_prev = rec.get("prev_record_sha256")
            if actual_prev != expected_prev_hash:
                errors.append(
                    f"Line {line_no}: prev_record_sha256 mismatch "
                    f"(expected={expected_prev_hash}, actual={actual_prev})"
                )

            rec_hash = _sha256_hex(stripped)
            record_hashes.append(rec_hash)
            expected_prev_hash = rec_hash

    total_records = len(record_hashes)
    expected_batches = total_records // batch_size if batch_size > 0 else 0

    verified_batches = 0
    latest_merkle_root: Optional[str] = None
    expected_prev_root = GENESIS_HASH

    if roots_path.exists():
        with roots_path.open("rb") as mf:
            for m_line_no, raw_line in enumerate(mf, start=1):
                stripped = raw_line.rstrip(b"\r\n")
                if not stripped:
                    errors.append(f"Merkle line {m_line_no}: empty line")
                    continue
                try:
                    m_obj = json.loads(stripped.decode("utf-8"))
                except Exception as exc:
                    errors.append(f"Merkle line {m_line_no}: JSON decode error: {exc}")
                    continue

                if not isinstance(m_obj, dict):
                    errors.append(f"Merkle line {m_line_no}: entry must be JSON object")
                    continue

                start_seq = m_obj.get("start_seq")
                end_seq = m_obj.get("end_seq")
                batch_idx = m_obj.get("batch_index")
                recorded_root = m_obj.get("merkle_root_sha256")
                prev_root = m_obj.get("prev_merkle_root_sha256")

                if batch_idx != verified_batches:
                    errors.append(
                        f"Merkle line {m_line_no}: batch_index mismatch "
                        f"(expected={verified_batches}, actual={batch_idx})"
                    )
                if prev_root != expected_prev_root:
                    errors.append(
                        f"Merkle line {m_line_no}: prev_merkle_root_sha256 mismatch"
                    )

                if (
                    not isinstance(start_seq, int)
                    or not isinstance(end_seq, int)
                    or start_seq < 0
                    or end_seq < start_seq
                    or end_seq >= total_records
                ):
                    errors.append(
                        f"Merkle line {m_line_no}: invalid sequence span ({start_seq}, {end_seq}) "
                        f"for total_records={total_records}"
                    )
                    continue

                leaf_slice = record_hashes[start_seq : end_seq + 1]
                expected_root = compute_merkle_root(leaf_slice)
                if recorded_root != expected_root:
                    errors.append(
                        f"Merkle line {m_line_no}: merkle_root_sha256 mismatch "
                        f"(expected={expected_root}, actual={recorded_root})"
                    )
                if m_obj.get("first_record_sha256") != leaf_slice[0]:
                    errors.append(f"Merkle line {m_line_no}: first_record_sha256 mismatch")
                if m_obj.get("last_record_sha256") != leaf_slice[-1]:
                    errors.append(f"Merkle line {m_line_no}: last_record_sha256 mismatch")

                latest_merkle_root = recorded_root
                expected_prev_root = str(recorded_root or "")
                verified_batches += 1

    if verified_batches < expected_batches:
        errors.append(
            f"Missing Merkle batch proofs: expected at least {expected_batches}, found {verified_batches}"
        )

    return {
        "valid": len(errors) == 0,
        "audit_log_path": str(log_path),
        "merkle_roots_path": str(roots_path),
        "total_records": total_records,
        "verified_batches": verified_batches,
        "errors": errors,
        "latest_record_sha256": record_hashes[-1] if record_hashes else None,
        "latest_merkle_root": latest_merkle_root,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entrypoint supporting `audit-verify`."""
    parser = argparse.ArgumentParser(
        prog="rosetta-audit-gateway",
        description="TOAI-elegant-lang v6.0 Rosetta 0ms Audit Gateway & Merkle Verifier",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_verify = subparsers.add_parser(
        "audit-verify",
        help="Verify append-only audit hash chain and Merkle batch roots",
    )
    p_verify.add_argument(
        "--audit-log",
        default=str(DEFAULT_AUDIT_LOG_PATH),
        help="Path to rosetta_merkle_audit.jsonl",
    )
    p_verify.add_argument(
        "--merkle-roots",
        default="",
        help="Path to rosetta_merkle_roots.jsonl (optional)",
    )
    p_verify.add_argument(
        "--batch-size",
        type=int,
        default=50,
        help="Expected Merkle batch size (default: 50)",
    )

    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.command == "audit-verify":
        roots_arg = args.merkle_roots if args.merkle_roots else None
        res = verify_audit_chain(
            audit_log_path=args.audit_log,
            merkle_roots_path=roots_arg,
            batch_size=args.batch_size,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["valid"] else 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
