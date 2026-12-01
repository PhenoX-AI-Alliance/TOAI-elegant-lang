"""
TOAI-elegant-lang Asymmetric Adaptive Bridge (v5.5)
=================================================
Solves the two empirical limits established in the N=112 comprehension benchmark:
  1. The ~1,084-token full dictionary header tax on short/uncached sessions
     -> Solved via Just-In-Time (JIT) Micro-Glossaries (~30-60 tokens, break-even at msg #1).
  2. The Flagship Reasoning Paradox (deliberative models overthinking bare wire IDs)
     -> Solved via 0ms CPU receiver adaptation:
        * `fast_cached_worker`    -> receives Demotic Wire directly (hits prompt cache)
        * `deliberative_reasoner` -> receives Sacred Expanded + JIT Micro-Glossary
        * `deterministic_ast`     -> receives LL(1) parsed AST JSON (zero LLM cost)

Also enforces `@VER:5.5 @LEX:<sha256_8>` Lexicon Fingerprinting to detect Context Drift
between distributed nodes and auto-generate `lookup_symbols` sync queries.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

SRC_DIR = Path(__file__).parent.absolute()
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from codec import ElegantCodec, count_bpe_tokens
from parser import validate_telepath_packet

PROTOCOL_VERSION = "5.5"

_DELIBERATIVE_PATTERNS = (
    "sonnet",
    "opus",
    "v4-pro",
    "v4_pro",
    "deepseek-r1",
    "o1",
    "o3",
    "o4",
    "thinking",
    "reasoner",
    "kimi",
    "qwq",
)

_FAST_WORKER_PATTERNS = (
    "flash-lite",
    "flash_lite",
    "haiku",
    "mini",
    "nano",
    "gemma",
    "qwen3.8-flash",
    "flash-next",
    "mimo",
    "llama",
)


def classify_receiver_profile(model_name: str = "", prompt_cached: bool = False) -> str:
    """Heuristically classify receiver model into an optimal Telepath delivery profile."""
    m = (model_name or "").strip().lower()
    if not m:
        return "fast_cached_worker" if prompt_cached else "deliberative_reasoner"
    if any(pat in m for pat in _DELIBERATIVE_PATTERNS):
        return "deliberative_reasoner"
    if any(pat in m for pat in _FAST_WORKER_PATTERNS):
        return "fast_cached_worker"
    return "fast_cached_worker" if prompt_cached else "deliberative_reasoner"


class AsymmetricAdaptiveBridge:
    """Zero-LLM-overhead sender/receiver Telepath wire adapter."""

    def __init__(self, codec: Optional[ElegantCodec] = None):
        self.codec = codec or ElegantCodec()
        self.codec.load_lexicon()

    def attach_pin_headers(self, wire_or_sacred: str) -> str:
        """Prepend `@VER:5.5 @LEX:<fp>` directive if not already pinned."""
        fp = self.codec.get_lexicon_fingerprint()
        stripped = wire_or_sacred.strip()
        if "@LEX:" in stripped:
            return stripped
        if "::" in stripped:
            prefix, rest = stripped.split("::", 1)
            prefix_clean = prefix.strip()
            if "@VER:" not in prefix_clean:
                prefix_clean = f"@VER:{PROTOCOL_VERSION} @LEX:{fp} {prefix_clean}"
            else:
                prefix_clean = f"{prefix_clean} @LEX:{fp}"
            return f"{prefix_clean} :: {rest.lstrip()}"
        return f"@VER:{PROTOCOL_VERSION} @LEX:{fp} :: {stripped}"

    def extract_pin_headers(self, packet: str) -> Dict[str, str]:
        """Extract @VER, @LEX, and @CTX header values if present."""
        headers: Dict[str, str] = {}
        head = packet.split("::", 1)[0] if "::" in packet else ""
        for k, v in re.findall(r"@([A-Z][A-Z0-9_]*):([^\s:]+)", head):
            headers[k] = v
        return headers

    def detect_lexicon_drift(self, packet: str) -> Dict[str, Any]:
        """
        Verify lexicon fingerprint match and list any unknown Compact IDs/symbols
        so the receiver can issue a progressive-disclosure `lookup_symbols` call.
        """
        headers = self.extract_pin_headers(packet)
        remote_fp = headers.get("LEX", "")
        local_fp = self.codec.get_lexicon_fingerprint()
        drift = bool(remote_fp and remote_fp != local_fp)

        unquoted = self.codec._transform_outside_quotes(packet, lambda s: s)
        unknown_syms: List[str] = []
        for sym in re.findall(r"§[A-Za-z0-9_]+", unquoted):
            if (
                sym not in self.codec.compact_to_verbose
                and sym not in self.codec.verbose_to_compact
                and sym not in self.codec.all_macros
                and sym not in self.codec.macro_name_to_id
                and sym not in unknown_syms
            ):
                unknown_syms.append(sym)

        return {
            "local_fingerprint": local_fp,
            "remote_fingerprint": remote_fp,
            "fingerprint_mismatch": drift,
            "unknown_symbols": unknown_syms,
            "needs_sync": drift or bool(unknown_syms),
            "suggested_mcp_lookup": (
                {"method": "tools/call", "params": {"name": "lookup_symbols", "arguments": {"symbols": unknown_syms}}}
                if unknown_syms
                else None
            ),
        }

    def encode_outbound(
        self,
        statement: str,
        pin_headers: bool = True,
        on_oov: str = "nearest",
        attestation_session: Any = None,
        timestamp_or_seq: Optional[Union[str, int]] = None,
    ) -> Dict[str, Any]:
        """Compress an outbound message to minimal Demotic Wire with optional pinning and HMAC attestation."""
        wire = str(self.codec.encode(statement, on_oov=on_oov))
        if pin_headers:
            wire = self.attach_pin_headers(wire)
        if attestation_session is not None:
            if timestamp_or_seq is None:
                raise ValueError("timestamp_or_seq is required when attestation_session is supplied")
            wire = attestation_session.sign_wire_packet(wire, timestamp_or_seq)
        tok_info = count_bpe_tokens(wire, "o200k_base")
        return {
            "wire": wire,
            "lexicon_fingerprint": self.codec.get_lexicon_fingerprint(),
            "wire_tokens": tok_info["tokens"],
            "is_estimated": tok_info["is_estimated"],
        }

    def adapt_inbound(
        self,
        wire_packet: str,
        receiver_profile: str = "auto",
        model_name: str = "",
        prompt_cached: bool = False,
        lang: str = "en",
        expand_macros: bool = True,
        attestation_session: Any = None,
        timestamp_or_seq: Optional[Union[str, int]] = None,
    ) -> Dict[str, Any]:
        """
        Adapt an incoming Demotic Wire packet for the target receiver at zero LLM cost.
        """
        profile = (
            classify_receiver_profile(model_name, prompt_cached=prompt_cached)
            if receiver_profile == "auto"
            else receiver_profile
        )
        if profile not in ("fast_cached_worker", "deliberative_reasoner", "deterministic_ast"):
            raise ValueError(f"Unsupported receiver_profile: {profile!r}")

        attestation_result: Optional[Tuple[bool, str]] = None
        if attestation_session is not None:
            if timestamp_or_seq is None:
                raise ValueError("timestamp_or_seq is required when attestation_session is supplied")
            attestation_result = attestation_session.verify_wire_packet(wire_packet, timestamp_or_seq)

        drift_info = self.detect_lexicon_drift(wire_packet)
        payloads = self.codec.extract_payloads(wire_packet)

        if profile == "fast_cached_worker":
            rendered = wire_packet
            ast_obj = None
        elif profile == "deliberative_reasoner":
            sacred_text = self.codec.decode(wire_packet, expand_macros=expand_macros)
            jit_glossary = self.codec.build_jit_micro_header(wire_packet, lang=lang)
            rendered = f"{jit_glossary}\n\n[CANONICAL_INTENT_AST]\n{sacred_text}"
            ast_obj = None
        else:
            ok, parsed = validate_telepath_packet(wire_packet)
            ast_obj = parsed if ok else {"parse_error": parsed}
            rendered = self.codec.decode(wire_packet, expand_macros=expand_macros)

        rendered_toks = count_bpe_tokens(rendered, "o200k_base")
        return {
            "profile": profile,
            "rendered_prompt": rendered,
            "rendered_tokens": rendered_toks["tokens"],
            "wire": wire_packet,
            "sacred": self.codec.decode(wire_packet, expand_macros=False),
            "expanded": self.codec.decode(wire_packet, expand_macros=True),
            "parameters": payloads,
            "ast": ast_obj,
            "lexicon_sync": drift_info,
            "attestation": (
                {"verified": attestation_result[0], "reason": attestation_result[1]}
                if attestation_result is not None
                else None
            ),
        }
