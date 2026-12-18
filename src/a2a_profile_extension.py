"""
TOAI-elegant-lang v6.0 (SCAP) A2A v1.0 Profile Extension.

Provides non-destructive A2A capabilities.extensions declaration,
A2A-Extensions header negotiation, and Part + metadata packaging
without mutating core a2a.proto structures.
"""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

A2A_MEDIA_TYPE_RISC = "application/vnd.toai.telepath+risc"
A2A_MEDIA_TYPE_AST = "application/vnd.toai.telepath.ast+json"
DEFAULT_EXTENSION_URN = "urn:toai:ext:rosetta-semantic:v1"
_ONEOF_CONTENT_KEYS = ("text", "raw", "url", "data")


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
) -> Dict[str, Any]:
    """Wrap a Demotic Wire payload into an A2A v1.0 Part dict (oneof content=text, no 'kind')."""
    if not demotic_wire or not isinstance(demotic_wire, str):
        raise ValueError("demotic_wire must be a non-empty string")
    metadata = _build_part_metadata(
        pack_id=pack_id,
        wire_format="demotic-risc-v6",
        audit_meta=audit_meta,
        extension_uri=extension_uri,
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
) -> Dict[str, Any]:
    """Wrap a structured AST JSON object into an A2A v1.0 Part dict (oneof content=data, no 'kind')."""
    if not isinstance(ast_data, dict) or not ast_data:
        raise ValueError("ast_data must be a non-empty dict")
    metadata = _build_part_metadata(
        pack_id=pack_id,
        wire_format="ast-json-v6",
        audit_meta=audit_meta,
        extension_uri=extension_uri,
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
        }

    ast_data = part.get("data")
    if not isinstance(ast_data, dict) or not ast_data:
        raise ValueError("TOAI Telepath AST Part must carry non-empty 'data' object")
    return {
        "ast_data": ast_data,
        "pack_id": ext_meta["packId"],
        "rosetta_audit": ext_meta.get("rosettaAudit"),
    }
