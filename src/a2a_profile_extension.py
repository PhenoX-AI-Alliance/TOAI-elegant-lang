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
DEFAULT_EXTENSION_URN = "urn:toai:ext:rosetta-semantic:v1"


def get_extension_uri(override_uri: Optional[str] = None) -> str:
    """Resolve the extension URI from argument, environment, or default URN."""
    if override_uri:
        return override_uri
    return os.environ.get("TOAI_A2A_EXTENSION_URI", DEFAULT_EXTENSION_URN)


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
    """Wrap a Demotic Wire payload into a non-destructive A2A Part dict."""
    if not demotic_wire or not isinstance(demotic_wire, str):
        raise ValueError("demotic_wire must be a non-empty string")
    if not pack_id or not pack_id.startswith("@PACK:"):
        raise ValueError("pack_id must start with '@PACK:'")
    ext_uri = get_extension_uri(extension_uri)
    metadata: Dict[str, Any] = {
        ext_uri: {
            "packId": pack_id,
            "wireFormat": "demotic-risc-v6",
        }
    }
    if audit_meta is not None:
        metadata[ext_uri]["rosettaAudit"] = audit_meta
    return {
        "kind": "data",
        "mediaType": A2A_MEDIA_TYPE_RISC,
        "text": demotic_wire,
        "metadata": metadata,
    }


def unwrap_telepath_part(
    part: Dict[str, Any],
    extension_uri: Optional[str] = None,
) -> Dict[str, Any]:
    """Extract Demotic Wire, pack_id, and optional Rosetta audit metadata from an A2A Part."""
    if part.get("mediaType") != A2A_MEDIA_TYPE_RISC:
        raise ValueError("Unsupported mediaType for TOAI Telepath A2A Part")
    ext_uri = get_extension_uri(extension_uri)
    meta_root = part.get("metadata", {})
    ext_meta = meta_root.get(ext_uri)
    if not isinstance(ext_meta, dict) or "packId" not in ext_meta:
        raise ValueError("Missing TOAI Telepath extension metadata")
    return {
        "demotic_wire": part.get("text", ""),
        "pack_id": ext_meta["packId"],
        "rosetta_audit": ext_meta.get("rosettaAudit"),
    }
