"""
TOAI-elegant-lang v6.0 (SCAP) A2A v1.0 Profile Extension.

Provides non-destructive A2A capabilities.extensions declaration,
A2A-Extensions header negotiation, and Part + metadata packaging
without mutating core a2a.proto structures.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Union

A2A_MEDIA_TYPE_RISC = "application/vnd.toai.telepath+risc"
A2A_MEDIA_TYPE_AST = "application/vnd.toai.telepath.ast+json"
DEFAULT_EXTENSION_URN = "urn:toai:ext:rosetta-semantic:v1"
_ONEOF_CONTENT_KEYS = ("text", "raw", "url", "data")

PROVENANCE_SCHEMA_VERSION = "scap-prov-v1"
GENESIS_HOP_SHA256 = "0" * 64
TAINT_LEVEL_CLEAN = "CLEAN"
TAINT_LEVEL_USER_CONFIRMED = "USER_CONFIRMED"
TAINT_LEVEL_EXTERNAL_UNTRUSTED = "EXTERNAL_UNTRUSTED"
TAINT_LATTICE_RANK: Dict[str, int] = {
    TAINT_LEVEL_CLEAN: 0,
    TAINT_LEVEL_USER_CONFIRMED: 1,
    TAINT_LEVEL_EXTERNAL_UNTRUSTED: 2,
}
PROVENANCE_KEY_ENV_VARS = ("TOAI_PROVENANCE_HMAC_KEY", "SCAP_PROVENANCE_HMAC_KEY")
PROVENANCE_REQUIRED_FIELDS = (
    "schema_version",
    "trace_id",
    "hop_index",
    "issuer_gateway_id",
    "root_intent_sha256",
    "taint_level",
    "taint_sources",
    "verified_facts",
    "ast_canonical_sha256",
    "prev_hop_sha256",
    "hop_sha256",
    "gateway_sig",
)
_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
_GATEWAY_SIG_RE = re.compile(r"^hmac-sha256:([0-9a-f]{64})$")


def _canonical_json_bytes(obj: Any) -> bytes:
    """Serialize object deterministically to UTF-8 bytes without whitespace."""
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")


def compute_canonical_sha256(obj: Any) -> str:
    """Compute canonical SHA-256 hex digest of an arbitrary JSON-serializable object."""
    return hashlib.sha256(_canonical_json_bytes(obj)).hexdigest()


def compute_packet_sha256(packet_input: Any) -> str:
    """Compute canonical SHA-256 digest matching RosettaAuditGateway._normalize_input."""
    if isinstance(packet_input, str):
        return compute_canonical_sha256({"wire": packet_input})
    if isinstance(packet_input, dict):
        return compute_canonical_sha256(packet_input)
    raise TypeError(f"packet_input must be dict or str, got {type(packet_input).__name__}")


def resolve_provenance_key(provenance_key: Optional[Union[str, bytes]] = None) -> Optional[bytes]:
    """Resolve HMAC signing key from explicit host argument or environment variables."""
    if provenance_key is not None:
        if isinstance(provenance_key, bytes):
            return provenance_key if provenance_key else None
        if isinstance(provenance_key, str):
            encoded = provenance_key.encode("utf-8")
            return encoded if encoded else None
        raise TypeError("provenance_key must be str, bytes, or None")
    for env_name in PROVENANCE_KEY_ENV_VARS:
        val = os.environ.get(env_name, "").strip()
        if val:
            return val.encode("utf-8")
    return None


def _provenance_core_body(prov: Dict[str, Any]) -> Dict[str, Any]:
    """Extract the 10 deterministic fields hashed into hop_sha256."""
    return {
        "schema_version": prov["schema_version"],
        "trace_id": prov["trace_id"],
        "hop_index": prov["hop_index"],
        "issuer_gateway_id": prov["issuer_gateway_id"],
        "root_intent_sha256": prov["root_intent_sha256"],
        "taint_level": prov["taint_level"],
        "taint_sources": prov["taint_sources"],
        "verified_facts": prov["verified_facts"],
        "ast_canonical_sha256": prov["ast_canonical_sha256"],
        "prev_hop_sha256": prov["prev_hop_sha256"],
    }


def mint_hop_provenance(
    *,
    trace_id: str,
    hop_index: int,
    issuer_gateway_id: str,
    root_intent_sha256: str,
    taint_level: str,
    taint_sources: Optional[Sequence[str]] = None,
    verified_facts: Optional[Dict[str, Any]] = None,
    ast_canonical_sha256: str = "",
    prev_hop_sha256: Optional[str] = None,
    prev_provenance: Optional[Dict[str, Any]] = None,
    provenance_key: Optional[Union[str, bytes]] = None,
) -> Dict[str, Any]:
    """
    Mint a signed SCAP v7 ctx_provenance token using pure stdlib hashlib + hmac.

    The HMAC key is supplied strictly on the host side via argument or environment
    variable and is never embedded into LLM prompts or provenance payloads.
    """
    if not isinstance(trace_id, str) or not trace_id.strip():
        raise ValueError("trace_id must be a non-empty string")
    if isinstance(hop_index, bool) or not isinstance(hop_index, int) or hop_index < 0:
        raise ValueError(f"hop_index must be a non-negative int, got {hop_index!r}")
    if not isinstance(issuer_gateway_id, str) or not issuer_gateway_id.strip():
        raise ValueError("issuer_gateway_id must be a non-empty string")
    if not isinstance(root_intent_sha256, str) or not _SHA256_HEX_RE.fullmatch(root_intent_sha256):
        raise ValueError("root_intent_sha256 must be a 64-char lowercase hex SHA-256 digest")
    if taint_level not in TAINT_LATTICE_RANK:
        raise ValueError(f"Invalid taint_level {taint_level!r}; expected {tuple(TAINT_LATTICE_RANK)}")
    if not isinstance(ast_canonical_sha256, str) or not _SHA256_HEX_RE.fullmatch(ast_canonical_sha256):
        raise ValueError("ast_canonical_sha256 must be a 64-char lowercase hex SHA-256 digest")

    resolved_prev = prev_hop_sha256
    if resolved_prev is None:
        if prev_provenance is not None:
            if not isinstance(prev_provenance, dict) or not isinstance(prev_provenance.get("hop_sha256"), str):
                raise ValueError("prev_provenance must carry a valid 'hop_sha256'")
            resolved_prev = prev_provenance["hop_sha256"]
        elif hop_index == 0:
            resolved_prev = GENESIS_HOP_SHA256
        else:
            raise ValueError("prev_hop_sha256 or prev_provenance is required when hop_index > 0")
    if not isinstance(resolved_prev, str) or not _SHA256_HEX_RE.fullmatch(resolved_prev):
        raise ValueError("prev_hop_sha256 must be a 64-char lowercase hex SHA-256 digest")
    if hop_index == 0 and resolved_prev != GENESIS_HOP_SHA256:
        raise ValueError("hop_index == 0 requires GENESIS_HOP_SHA256 prev_hop_sha256")

    sources_list: List[str] = [str(s) for s in (taint_sources or [])]
    facts_dict: Dict[str, Any] = dict(verified_facts) if verified_facts is not None else {}

    key_bytes = resolve_provenance_key(provenance_key)
    if key_bytes is None:
        raise ValueError(
            "Provenance HMAC signing key must be provided via provenance_key or TOAI_PROVENANCE_HMAC_KEY"
        )

    core_doc: Dict[str, Any] = {
        "schema_version": PROVENANCE_SCHEMA_VERSION,
        "trace_id": trace_id.strip(),
        "hop_index": hop_index,
        "issuer_gateway_id": issuer_gateway_id.strip(),
        "root_intent_sha256": root_intent_sha256,
        "taint_level": taint_level,
        "taint_sources": sources_list,
        "verified_facts": facts_dict,
        "ast_canonical_sha256": ast_canonical_sha256,
        "prev_hop_sha256": resolved_prev,
    }
    hop_sha256 = hashlib.sha256(_canonical_json_bytes(core_doc)).hexdigest()
    sig_hex = hmac.new(key_bytes, hop_sha256.encode("ascii"), hashlib.sha256).hexdigest()

    return {
        **core_doc,
        "hop_sha256": hop_sha256,
        "gateway_sig": f"hmac-sha256:{sig_hex}",
    }


def verify_hop_provenance(
    provenance: Any,
    *,
    prev_provenance: Optional[Dict[str, Any]] = None,
    provenance_key: Optional[Union[str, bytes]] = None,
    expected_ast_sha256: Optional[str] = None,
    expected_trace_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Fail-closed verification of a SCAP v7 ctx_provenance token and optional predecessor hop.
    """
    if not isinstance(provenance, dict):
        return {"valid": False, "reason": "provenance must be a dict", "rule_id": "RULE-PROV-001"}

    missing = [k for k in PROVENANCE_REQUIRED_FIELDS if k not in provenance]
    if missing:
        return {
            "valid": False,
            "reason": f"missing provenance field(s): {','.join(missing)}",
            "rule_id": "RULE-PROV-001",
        }

    if provenance.get("schema_version") != PROVENANCE_SCHEMA_VERSION:
        return {
            "valid": False,
            "reason": f"unsupported provenance schema_version: {provenance.get('schema_version')!r}",
            "rule_id": "RULE-PROV-001",
        }

    trace_id = provenance.get("trace_id")
    hop_index = provenance.get("hop_index")
    issuer_gateway_id = provenance.get("issuer_gateway_id")
    taint_level = provenance.get("taint_level")
    taint_sources = provenance.get("taint_sources")
    verified_facts = provenance.get("verified_facts")

    if not isinstance(trace_id, str) or not trace_id.strip():
        return {"valid": False, "reason": "invalid trace_id", "rule_id": "RULE-PROV-001"}
    if isinstance(hop_index, bool) or not isinstance(hop_index, int) or hop_index < 0:
        return {"valid": False, "reason": "invalid hop_index", "rule_id": "RULE-PROV-001"}
    if not isinstance(issuer_gateway_id, str) or not issuer_gateway_id.strip():
        return {"valid": False, "reason": "invalid issuer_gateway_id", "rule_id": "RULE-PROV-001"}
    if taint_level not in TAINT_LATTICE_RANK:
        return {"valid": False, "reason": f"invalid taint_level: {taint_level!r}", "rule_id": "RULE-PROV-001"}
    if not isinstance(taint_sources, list) or not all(isinstance(x, str) for x in taint_sources):
        return {"valid": False, "reason": "invalid taint_sources", "rule_id": "RULE-PROV-001"}
    if not isinstance(verified_facts, dict):
        return {"valid": False, "reason": "invalid verified_facts", "rule_id": "RULE-PROV-001"}

    for hash_field in ("root_intent_sha256", "ast_canonical_sha256", "prev_hop_sha256", "hop_sha256"):
        hval = provenance.get(hash_field)
        if not isinstance(hval, str) or not _SHA256_HEX_RE.fullmatch(hval):
            return {"valid": False, "reason": f"invalid {hash_field}", "rule_id": "RULE-PROV-001"}

    sig_val = provenance.get("gateway_sig")
    if not isinstance(sig_val, str) or not _GATEWAY_SIG_RE.fullmatch(sig_val):
        return {"valid": False, "reason": "invalid gateway_sig format", "rule_id": "RULE-PROV-001"}

    key_bytes = resolve_provenance_key(provenance_key)
    if key_bytes is None:
        return {
            "valid": False,
            "reason": "missing provenance HMAC signing key (fail-closed)",
            "rule_id": "RULE-PROV-001",
        }

    recomputed_hop_sha256 = hashlib.sha256(_canonical_json_bytes(_provenance_core_body(provenance))).hexdigest()
    if not hmac.compare_digest(recomputed_hop_sha256, provenance["hop_sha256"]):
        return {
            "valid": False,
            "reason": "hop_sha256 mismatch (provenance payload tampered)",
            "rule_id": "RULE-PROV-001",
        }

    expected_sig = "hmac-sha256:" + hmac.new(
        key_bytes, provenance["hop_sha256"].encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected_sig, sig_val):
        return {
            "valid": False,
            "reason": "gateway_sig verification failed",
            "rule_id": "RULE-PROV-001",
        }

    if expected_trace_id is not None and trace_id != expected_trace_id:
        return {
            "valid": False,
            "reason": f"trace_id mismatch ({trace_id} != {expected_trace_id})",
            "rule_id": "RULE-PROV-001",
        }

    if expected_ast_sha256 is not None and not hmac.compare_digest(
        expected_ast_sha256, provenance["ast_canonical_sha256"]
    ):
        return {
            "valid": False,
            "reason": "ast_canonical_sha256 mismatch with audited packet",
            "rule_id": "RULE-PROV-001",
        }

    if hop_index == 0 and provenance["prev_hop_sha256"] != GENESIS_HOP_SHA256:
        return {
            "valid": False,
            "reason": "hop_index 0 must link to GENESIS_HOP_SHA256",
            "rule_id": "RULE-PROV-001",
        }

    if prev_provenance is not None:
        prev_check = verify_hop_provenance(prev_provenance, provenance_key=key_bytes)
        if not prev_check["valid"]:
            return {
                "valid": False,
                "reason": f"prev_provenance invalid: {prev_check['reason']}",
                "rule_id": "RULE-PROV-001",
            }
        if trace_id != prev_provenance["trace_id"]:
            return {
                "valid": False,
                "reason": "trace_id mismatch across hops",
                "rule_id": "RULE-PROV-001",
            }
        if provenance["root_intent_sha256"] != prev_provenance["root_intent_sha256"]:
            return {
                "valid": False,
                "reason": "root_intent_sha256 mismatch across hops",
                "rule_id": "RULE-PROV-001",
            }
        if hop_index <= prev_provenance["hop_index"]:
            return {
                "valid": False,
                "reason": f"non-monotonic hop_index ({hop_index} <= {prev_provenance['hop_index']})",
                "rule_id": "RULE-PROV-001",
            }
        if not hmac.compare_digest(provenance["prev_hop_sha256"], prev_provenance["hop_sha256"]):
            return {
                "valid": False,
                "reason": "prev_hop_sha256 linkage mismatch",
                "rule_id": "RULE-PROV-001",
            }
        if TAINT_LATTICE_RANK[taint_level] < TAINT_LATTICE_RANK[prev_provenance["taint_level"]]:
            return {
                "valid": False,
                "reason": (
                    f"non-monotonic taint downgrade forbidden: "
                    f"{prev_provenance['taint_level']} -> {taint_level}"
                ),
                "rule_id": "RULE-PROV-001",
            }

    return {
        "valid": True,
        "reason": "ok",
        "rule_id": None,
        "trace_id": trace_id,
        "hop_index": hop_index,
        "taint_level": taint_level,
    }


def get_extension_uri(override_uri: Optional[str] = None) -> str:
    """Resolve the extension URI from argument, environment, or default URN."""
    if override_uri:
        return override_uri
    return os.environ.get("TOAI_A2A_EXTENSION_URI", DEFAULT_EXTENSION_URN)


def _build_part_metadata(
    pack_id: str,
    wire_format: str,
    audit_meta: Optional[Dict[str, Any]] = None,
    extension_uri: Optional[str] = None,
    ctx_provenance: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build extension-scoped Part.metadata dictionary with packId validation."""
    if not pack_id or not pack_id.startswith("@PACK:"):
        raise ValueError("pack_id must start with '@PACK:'")
    ext_uri = get_extension_uri(extension_uri)
    metadata: Dict[str, Any] = {
        ext_uri: {
            "packId": pack_id,
            "wireFormat": wire_format,
        }
    }
    if audit_meta is not None:
        metadata[ext_uri]["rosettaAudit"] = audit_meta
    if ctx_provenance is not None:
        if not isinstance(ctx_provenance, dict):
            raise ValueError("ctx_provenance must be a dict")
        metadata[ext_uri]["ctxProvenance"] = ctx_provenance
    return metadata


def build_agent_card_extension(
    pack_id: str,
    required: bool = False,
    extension_uri: Optional[str] = None,
) -> Dict[str, Any]:
    """Build an A2A Agent Card capabilities.extensions entry."""
    if not pack_id or not pack_id.startswith("@PACK:"):
        raise ValueError("pack_id must start with '@PACK:'")
    return {
        "uri": get_extension_uri(extension_uri),
        "description": "TOAI-elegant-lang v6.0 SCAP deterministic semantic wire and 0ms Rosetta audit profile.",
        "required": bool(required),
        "params": {
            "protocolVersion": "6.0",
            "mediaType": A2A_MEDIA_TYPE_RISC,
            "packId": pack_id,
            "auditStandard": "EU-AI-ACT-ART12",
            "constrainedDecoding": ["GBNF", "JSON_SCHEMA_2020_12"],
        },
    }


def negotiate_a2a_extension(
    headers: Dict[str, str],
    extension_uri: Optional[str] = None,
) -> bool:
    """Check whether the target extension URI is requested in A2A-Extensions header."""
    target = get_extension_uri(extension_uri)
    norm_headers = {k.lower(): v for k, v in headers.items()}
    raw_ext = norm_headers.get("a2a-extensions", "")
    tokens = [item.strip() for item in raw_ext.split(",") if item.strip()]
    return target in tokens


def wrap_telepath_part(
    demotic_wire: str,
    pack_id: str,
    audit_meta: Optional[Dict[str, Any]] = None,
    extension_uri: Optional[str] = None,
    ctx_provenance: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Wrap a Demotic Wire payload into an A2A v1.0 Part dict (oneof content=text, no 'kind')."""
    if not demotic_wire or not isinstance(demotic_wire, str):
        raise ValueError("demotic_wire must be a non-empty string")
    metadata = _build_part_metadata(
        pack_id=pack_id,
        wire_format="demotic-risc-v6",
        audit_meta=audit_meta,
        extension_uri=extension_uri,
        ctx_provenance=ctx_provenance,
    )
    return {
        "text": demotic_wire,
        "mediaType": A2A_MEDIA_TYPE_RISC,
        "metadata": metadata,
    }


def wrap_telepath_ast_part(
    ast_data: Dict[str, Any],
    pack_id: str,
    audit_meta: Optional[Dict[str, Any]] = None,
    extension_uri: Optional[str] = None,
    ctx_provenance: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Wrap a structured AST JSON object into an A2A v1.0 Part dict (oneof content=data, no 'kind')."""
    if not isinstance(ast_data, dict) or not ast_data:
        raise ValueError("ast_data must be a non-empty dict")
    metadata = _build_part_metadata(
        pack_id=pack_id,
        wire_format="ast-json-v6",
        audit_meta=audit_meta,
        extension_uri=extension_uri,
        ctx_provenance=ctx_provenance,
    )
    return {
        "data": ast_data,
        "mediaType": A2A_MEDIA_TYPE_AST,
        "metadata": metadata,
    }


def unwrap_telepath_part(
    part: Dict[str, Any],
    extension_uri: Optional[str] = None,
    allow_legacy_v03: bool = True,
) -> Dict[str, Any]:
    """
    Extract Demotic Wire or structured AST payload, pack_id, and optional Rosetta
    audit metadata from an A2A v1.0 Part (or legacy v0.3 Part when allow_legacy_v03=True).
    """
    if not isinstance(part, dict):
        raise ValueError("A2A Part must be a dict")
    media_type = part.get("mediaType")
    if media_type not in (A2A_MEDIA_TYPE_RISC, A2A_MEDIA_TYPE_AST):
        raise ValueError("Unsupported mediaType for TOAI Telepath A2A Part")
    ext_uri = get_extension_uri(extension_uri)
    meta_root = part.get("metadata", {})
    ext_meta = meta_root.get(ext_uri) if isinstance(meta_root, dict) else None
    if not isinstance(ext_meta, dict) or "packId" not in ext_meta:
        raise ValueError("Missing TOAI Telepath extension metadata")

    present_content = [k for k in _ONEOF_CONTENT_KEYS if k in part and part[k] is not None]
    if len(present_content) != 1:
        raise ValueError("A2A Part must specify exactly one oneof content field")

    if "kind" in part:
        if not allow_legacy_v03:
            raise ValueError("Legacy A2A v0.3 'kind' field is forbidden in A2A v1.0")
        legacy_kind = part.get("kind")
        if media_type == A2A_MEDIA_TYPE_RISC:
            if legacy_kind != "text" or "text" not in present_content:
                raise ValueError("Legacy A2A v0.3 RISC Part must use kind='text' with 'text'")
        elif media_type == A2A_MEDIA_TYPE_AST:
            if legacy_kind != "data" or "data" not in present_content:
                raise ValueError("Legacy A2A v0.3 AST Part must use kind='data' with 'data'")

    if media_type == A2A_MEDIA_TYPE_RISC:
        wire_text = part.get("text")
        if not isinstance(wire_text, str) or not wire_text:
            raise ValueError("TOAI Telepath RISC Part must carry non-empty 'text' content")
        return {
            "demotic_wire": wire_text,
            "pack_id": ext_meta["packId"],
            "rosetta_audit": ext_meta.get("rosettaAudit"),
            "ctx_provenance": ext_meta.get("ctxProvenance"),
        }

    ast_data = part.get("data")
    if not isinstance(ast_data, dict) or not ast_data:
        raise ValueError("TOAI Telepath AST Part must carry non-empty 'data' object")
    return {
        "ast_data": ast_data,
        "pack_id": ext_meta["packId"],
        "rosetta_audit": ext_meta.get("rosettaAudit"),
        "ctx_provenance": ext_meta.get("ctxProvenance"),
    }
