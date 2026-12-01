"""
TOAI-elegant-lang Cryptographic Origin Attestation Engine (v5.5)
================================================================
Implements Section 3 (Theorem 1 & Table 3) of the TOAI-elegant-lang archival specification:
  - Session anchor H_0 = SHA256("TOAI_TELEPATH_GENESIS_V541" [|| SHA256(core) || SHA256(macro)])
  - Chain digest H_n = SHA256(H_{n-1} || 0x00 || wire_n)
  - Unobservable internal rejection-sampling counter r_n >= 0:
      T_n^(r) = trunc_16(HMAC-SHA256(S_0, H_{n-1} || 0x00 || dom(t_n, r)))
      Y_n^(r) = P_n ^ T_n^(r) < 60,000
      C_n = Y_n^(r_n) mod 10,000 -> c_n = C_n / 10^4 (strict 4-digit mantissa)
  - Strict monotonic timestamp/sequence freshness enforcement against replay and offline blind tampering.
"""

from __future__ import annotations

import hashlib
import hmac
import math
import re
from dataclasses import dataclass
from typing import Optional, Tuple, Union

GENESIS_ANCHOR_LABEL = b"TOAI_TELEPATH_GENESIS_V541"
REJECTION_THRESHOLD = 60000
COST_MODULUS = 10000
_CAUSAL_ARROW_RE = re.compile(r"-\[(.*?)\]->")
_P_FIELD_RE = re.compile(r"\bp\s*:\s*([0-9]+(?:\.[0-9]+)?)")
_C_FIELD_RE = re.compile(r"\b(?:c|cost)\s*:\s*(0\.[0-9]{4})\b")


@dataclass(frozen=True)
class AttestationProof:
    p_mantissa: int
    c_mantissa: int
    c_formatted: str
    t_value: int
    y_value: int
    counter_r: int


def compute_session_anchor(
    core_lexicon_bytes: Optional[bytes] = None,
    macro_lexicon_bytes: Optional[bytes] = None,
) -> bytes:
    """
    Compute session anchor H_0.
    If lexicon bytes are omitted, returns SHA256(b"TOAI_TELEPATH_GENESIS_V541") (Table 3 test vector mode).
    If both lexicon byte blobs are supplied, binds H_0 cryptographically to their SHA-256 hashes.
    """
    if core_lexicon_bytes is None and macro_lexicon_bytes is None:
        return hashlib.sha256(GENESIS_ANCHOR_LABEL).digest()
    h_core = hashlib.sha256(core_lexicon_bytes or b"").digest()
    h_macro = hashlib.sha256(macro_lexicon_bytes or b"").digest()
    return hashlib.sha256(GENESIS_ANCHOR_LABEL + h_core + h_macro).digest()


def advance_chain_hash(prev_hash: bytes, wire_payload: Union[str, bytes]) -> bytes:
    """Compute H_n = SHA256(H_{n-1} || 0x00 || wire_n)."""
    wire_bytes = wire_payload.encode("utf-8") if isinstance(wire_payload, str) else wire_payload
    return hashlib.sha256(prev_hash + b"\x00" + wire_bytes).digest()


def _encode_timestamp(ts: Union[str, bytes, int]) -> bytes:
    if isinstance(ts, bytes):
        return ts
    if isinstance(ts, int):
        return str(ts).encode("utf-8")
    return ts.encode("utf-8")


def _build_domain_input(ts_bytes: bytes, r: int) -> bytes:
    """dom(t_n, 0) = t_n; dom(t_n, r) = t_n || uint16_be(r) for r >= 1."""
    if r == 0:
        return ts_bytes
    return ts_bytes + r.to_bytes(2, "big")


def _quantize_p(p_value: float) -> int:
    if not (0.0 <= p_value <= 1.0):
        raise ValueError(f"Probability p_value must be in [0.0, 1.0], got {p_value!r}")
    p_int = int(math.floor(p_value * 10000.0 + 1e-12))
    return min(9999, max(0, p_int))


def derive_attestation_cost(
    session_key: bytes,
    prev_hash: bytes,
    timestamp_or_seq: Union[str, bytes, int],
    p_value: float,
    max_retries: int = 255,
) -> AttestationProof:
    """
    Compute deterministic unobservable-counter origin attestation tag C_n embedded in c_n.
    """
    if len(session_key) == 0:
        raise ValueError("session_key must not be empty")
    if len(prev_hash) != 32:
        raise ValueError("prev_hash must be a 32-byte SHA-256 digest")

    p_mantissa = _quantize_p(p_value)
    ts_bytes = _encode_timestamp(timestamp_or_seq)

    for r in range(max_retries + 1):
        dom = _build_domain_input(ts_bytes, r)
        mac = hmac.new(session_key, prev_hash + b"\x00" + dom, hashlib.sha256).digest()
        t_val = int.from_bytes(mac[:2], "big")
        y_val = p_mantissa ^ t_val
        if y_val < REJECTION_THRESHOLD:
            c_mantissa = y_val % COST_MODULUS
            return AttestationProof(
                p_mantissa=p_mantissa,
                c_mantissa=c_mantissa,
                c_formatted=f"{c_mantissa / COST_MODULUS:.4f}",
                t_value=t_val,
                y_value=y_val,
                counter_r=r,
            )

    raise RuntimeError(f"Rejection sampling failed to converge within {max_retries} steps")


def verify_attestation_cost(
    session_key: bytes,
    prev_hash: bytes,
    timestamp_or_seq: Union[str, bytes, int],
    p_value: float,
    c_value: Union[str, float],
    max_retries: int = 255,
) -> Tuple[bool, str]:
    """Verify that `c_value` is a strict 4-digit mantissa matching `derive_attestation_cost`."""
    if isinstance(c_value, str):
        c_str = c_value.strip()
        if not re.fullmatch(r"0\.[0-9]{4}", c_str):
            return False, "ERR_03_PAYLOAD_SCHEMA: c_value must have exact 4-digit mantissa 0.xxxx"
        c_mantissa = int(c_str.split(".", 1)[1])
    else:
        if not (0.0 <= float(c_value) <= 0.9999):
            return False, "ERR_03_PAYLOAD_SCHEMA: c_value out of [0.0000, 0.9999]"
        c_mantissa = int(round(float(c_value) * COST_MODULUS))

    expected = derive_attestation_cost(
        session_key=session_key,
        prev_hash=prev_hash,
        timestamp_or_seq=timestamp_or_seq,
        p_value=p_value,
        max_retries=max_retries,
    )
    if expected.c_mantissa != c_mantissa:
        return False, f"ERR_04_ATTESTATION: tag mismatch (expected {expected.c_formatted}, got {c_mantissa:04d})"
    return True, "OK"


class AttestationSession:
    """Stateful turn-by-turn Telepath wire attestation signer and verifier."""

    def __init__(
        self,
        session_key: bytes,
        initial_hash: Optional[bytes] = None,
    ):
        self.session_key = session_key
        self.current_hash: bytes = initial_hash if initial_hash is not None else compute_session_anchor()
        self.last_timestamp: Optional[Union[str, int]] = None

    def _check_and_update_monotonic(self, ts: Union[str, int]) -> None:
        if self.last_timestamp is not None:
            if type(ts) is not type(self.last_timestamp):
                raise ValueError("Timestamp/sequence type must remain consistent within a session")
            if ts <= self.last_timestamp:
                raise ValueError(f"Non-monotonic timestamp/sequence rejected: {ts!r} <= {self.last_timestamp!r}")
        self.last_timestamp = ts

    def sign_turn(self, timestamp_or_seq: Union[str, int], p_value: float, wire_body: str) -> AttestationProof:
        self._check_and_update_monotonic(timestamp_or_seq)
        proof = derive_attestation_cost(self.session_key, self.current_hash, timestamp_or_seq, p_value)
        self.current_hash = advance_chain_hash(self.current_hash, wire_body)
        return proof

    def verify_turn(
        self,
        timestamp_or_seq: Union[str, int],
        p_value: float,
        c_value: Union[str, float],
        wire_body: str,
    ) -> Tuple[bool, str]:
        if self.last_timestamp is not None:
            if type(timestamp_or_seq) is not type(self.last_timestamp) or timestamp_or_seq <= self.last_timestamp:
                return False, "ERR_04_ATTESTATION: Non-monotonic timestamp or replay detected"
        ok, reason = verify_attestation_cost(self.session_key, self.current_hash, timestamp_or_seq, p_value, c_value)
        if not ok:
            return False, reason
        self.last_timestamp = timestamp_or_seq
        self.current_hash = advance_chain_hash(self.current_hash, wire_body)
        return True, "OK"

    def sign_wire_packet(self, wire_packet: str, timestamp_or_seq: Union[str, int]) -> str:
        """
        Embed deterministic origin attestation `c:0.xxxx` into the first `-[p:..., ...]->` causal arrow
        of `wire_packet` and advance the session chain hash.
        """
        m = _CAUSAL_ARROW_RE.search(wire_packet)
        if not m:
            raise ValueError("wire_packet contains no causal arrow '-[...]->' to attest")
        inner = m.group(1)
        pm = _P_FIELD_RE.search(inner)
        if not pm:
            raise ValueError("Causal arrow must contain 'p:<float>' for origin attestation")
        p_val = float(pm.group(1))

        if self.last_timestamp is not None and timestamp_or_seq <= self.last_timestamp:
            raise ValueError(f"Non-monotonic timestamp/sequence rejected: {timestamp_or_seq!r}")

        proof = derive_attestation_cost(self.session_key, self.current_hash, timestamp_or_seq, p_val)
        if re.search(r"\b(?:c|cost)\s*:", inner):
            new_inner = re.sub(r"\b(c|cost)\s*:\s*[^,\]]+", rf"\1:{proof.c_formatted}", inner, count=1)
        else:
            new_inner = f"{inner.rstrip()}, c:{proof.c_formatted}"
        signed_wire = wire_packet[: m.start(1)] + new_inner + wire_packet[m.end(1) :]

        self.last_timestamp = timestamp_or_seq
        self.current_hash = advance_chain_hash(self.current_hash, signed_wire)
        return signed_wire

    def verify_wire_packet(self, wire_packet: str, timestamp_or_seq: Union[str, int]) -> Tuple[bool, str]:
        """Verify the first `-[p:..., c:0.xxxx]->` causal arrow and advance chain state if valid."""
        m = _CAUSAL_ARROW_RE.search(wire_packet)
        if not m:
            return False, "ERR_02_SYNTAX: No causal arrow found in wire_packet"
        inner = m.group(1)
        pm = _P_FIELD_RE.search(inner)
        cm = _C_FIELD_RE.search(inner)
        if not pm or not cm:
            return False, "ERR_03_PAYLOAD_SCHEMA: Causal arrow missing p:<float> or 4-digit c:0.xxxx"
        p_val = float(pm.group(1))
        c_str = cm.group(1)
        return self.verify_turn(timestamp_or_seq, p_val, c_str, wire_packet)
