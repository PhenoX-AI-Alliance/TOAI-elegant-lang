"""
TOAI-elegant-lang Linux Foundation A2A (v1.0 / v0.3) Transport Adapter (v5.5)
==============================================================================
Implements:
  - Standard AgentCard metadata (`/.well-known/agent-card.json` schema):
    `protocolVersion`, `name`, `description`, `url`, `version`, `capabilities.extensions`,
    `defaultInputModes`, `defaultOutputModes`, and `skills`.
  - Non-duplicated A2A Wire Packing (`mode="wire" | "sacred_jit" | "rosetta_audit"`):
    Eliminates the legacy 6-copy payload bloat so A2A messages genuinely save bandwidth/tokens.
  - Official A2A JSON-RPC 2.0 `SendMessage` (v1.0) & `message/send` (v0.3) builder/parser
    using `TextPart` and `DataPart`.
"""

from __future__ import annotations

import datetime
import json
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

SRC_DIR = Path(__file__).parent.absolute()
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from codec import ElegantCodec

TELEPATH_EXTENSION_URI = "urn:toai:telepath:v5.5"
TELEPATH_MIME_TYPE = "application/vnd.toai.telepath+text"

codec = ElegantCodec()


def build_standard_agent_card(
    agent_id: str = "toai-elegant-lang-guild",
    base_url: str = "http://localhost:8080/a2a",
) -> Dict[str, Any]:
    """Build a Linux Foundation A2A v1.0 compliant AgentCard."""
    fp = codec.get_lexicon_fingerprint()
    return {
        "protocolVersion": "1.0.0",
        "agentId": agent_id,
        "name": "TOAI Emergent Language Guild (Project Telepath)",
        "description": (
            "Zero-dependency tri-script wire codec and asymmetric adaptive bridge "
            "for token-efficient, lossless multi-agent coordination."
        ),
        "url": base_url,
        "version": "5.5.0",
        "provider": {
            "organization": "PhenoX AI Alliance",
            "url": "https://github.com/PhenoX-AI-Alliance/TOAI-elegant-lang",
        },
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": True,
            "extensions": [
                {
                    "uri": TELEPATH_EXTENSION_URI,
                    "description": "TOAI-elegant-lang v5.5 Demotic Wire + JIT Micro-Glossary extension",
                    "required": False,
                    "params": {
                        "lexiconVersion": "5.5.0",
                        "lexiconFingerprint": fp,
                        "corePrimitives": len(codec.definitions),
                        "activeMacros": len(codec.macros),
                        "wireMimeType": TELEPATH_MIME_TYPE,
                    },
                }
            ],
        },
        "defaultInputModes": ["text/plain", "application/json", TELEPATH_MIME_TYPE],
        "defaultOutputModes": ["text/plain", "application/json", TELEPATH_MIME_TYPE],
        "skills": [
            {
                "id": "telepath-wire-codec",
                "name": "Telepath Wire Encode/Decode",
                "description": "Losslessly transcodes between Sacred Verbose, Demotic Wire, and Rosetta Intent.",
                "tags": ["a2a", "compression", "rosetta", "codec"],
                "inputModes": ["text/plain", TELEPATH_MIME_TYPE],
                "outputModes": [TELEPATH_MIME_TYPE, "application/json"],
            },
            {
                "id": "telepath-adaptive-bridge",
                "name": "Asymmetric Receiver Adaptation",
                "description": "Renders receiver-optimized representations (cached wire, Sacred+JIT, or LL(1) AST).",
                "tags": ["adaptive-bridge", "jit-glossary", "ast"],
                "inputModes": [TELEPATH_MIME_TYPE],
                "outputModes": ["text/plain", "application/json"],
            },
        ],
    }


AGENT_CARD = build_standard_agent_card()


class A2ATransportAdapter:
    def __init__(self, agent_id: str = "TOAI-Fleet", base_url: str = "http://localhost:8080/a2a"):
        self.agent_id = agent_id
        self.base_url = base_url

    def build_agent_card(self) -> Dict[str, Any]:
        """Return A2A-standard AgentCard metadata."""
        card = build_standard_agent_card(agent_id=self.agent_id, base_url=self.base_url)
        card["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        return card

    def get_prompt_caching_header(self, max_symbols: int = 256) -> str:
        """Return cacheable system codebook header for peer agents."""
        try:
            from mcp_server import get_cacheable_system_header

            return get_cacheable_system_header(max_symbols)
        except Exception:
            return ""

    def pack_a2a_message(
        self,
        target_agent: str,
        verbose_statement: str,
        intent_ja: str = "",
        context_domain: str = "LOGIC_INFERENCE",
        parameters: Optional[Dict[str, Any]] = None,
        mode: str = "wire",
    ) -> Dict[str, Any]:
        """
        Build a non-duplicated A2A packet.
        Modes:
          - `wire` (default): Minimal compact wire only (no duplicate Sacred/Intent copies!).
          - `sacred_jit`: Sacred expanded form + minimal 30-60 tok JIT Micro-Glossary for reasoning models.
          - `rosetta_audit`: Full 3-script Rosetta tablet for explicit human audit logging.
        """
        if mode not in ("wire", "sacred_jit", "rosetta_audit"):
            raise ValueError(f"Unsupported pack mode: {mode!r}")

        final_statement = verbose_statement
        if parameters and "[" not in verbose_statement:
            final_statement = f"{verbose_statement} {codec.format_payload(parameters)}"

        compact_payload = str(codec.encode(final_statement, on_oov="nearest"))
        fp = codec.get_lexicon_fingerprint()
        ts = datetime.datetime.now(datetime.timezone.utc).isoformat()

        if mode == "wire":
            return {
                "a2aVersion": "1.0",
                "extension": TELEPATH_EXTENSION_URI,
                "mode": "wire",
                "header": {
                    "sender": self.agent_id,
                    "recipient": target_agent,
                    "timestamp": ts,
                    "contextAnchor": context_domain,
                    "lexiconFingerprint": fp,
                },
                "wire": compact_payload,
            }

        if mode == "sacred_jit":
            sacred = codec.decode(compact_payload, expand_macros=False)
            jit_glossary = codec.build_jit_micro_header(compact_payload)
            return {
                "a2aVersion": "1.0",
                "extension": TELEPATH_EXTENSION_URI,
                "mode": "sacred_jit",
                "header": {
                    "sender": self.agent_id,
                    "recipient": target_agent,
                    "timestamp": ts,
                    "contextAnchor": context_domain,
                    "lexiconFingerprint": fp,
                },
                "sacred": sacred,
                "jitGlossary": jit_glossary,
                "wire": compact_payload,
            }

        # mode == "rosetta_audit"
        stats = codec.benchmark_compression(final_statement, human_intent=intent_ja)
        return {
            "a2aVersion": "1.0",
            "extension": TELEPATH_EXTENSION_URI,
            "mode": "rosetta_audit",
            "header": {
                "sender": self.agent_id,
                "recipient": target_agent,
                "timestamp": ts,
                "contextAnchor": context_domain,
                "lexiconFingerprint": fp,
            },
            "payload": {
                "compactWire": compact_payload,
                "extractedParameters": stats.get("payloads_preserved", []),
                "stats": {
                    "originalChars": stats["verbose_len"],
                    "compactChars": stats["compact_len"],
                    "savingsPercent": stats["char_saving_percent"],
                    "tokenSavingsPercent": stats["token_saving_percent"],
                },
            },
            "rosettaLayer": {
                "sacredVerbose": codec.decode(compact_payload, expand_macros=False),
                "demoticWire": compact_payload,
                "humanIntent": intent_ja,
            },
        }

    def unpack_a2a_message(self, packet: Dict[str, Any]) -> Dict[str, Any]:
        """Unpack any v5.5 (`wire` / `sacred_jit` / `rosetta_audit`) or legacy v5.4 A2A packet."""
        header = packet.get("header", {})
        payload = packet.get("payload", {})
        rosetta = packet.get("rosettaLayer", {})
        compact_wire = (
            packet.get("wire")
            or payload.get("compactWire")
            or rosetta.get("demoticWire", "")
        )
        decoded_verbose = codec.decode(compact_wire)
        extracted_params = payload.get("extractedParameters") or codec.extract_payloads(decoded_verbose)
        human_intent = rosetta.get("humanIntent") or packet.get("fallback", {}).get("humanIntent", "")

        return {
            "sender": header.get("sender"),
            "recipient": header.get("recipient"),
            "contextAnchor": header.get("contextAnchor"),
            "lexiconFingerprint": header.get("lexiconFingerprint", ""),
            "mode": packet.get("mode", "legacy"),
            "compactWire": compact_wire,
            "verboseDecoded": decoded_verbose,
            "parameters": extracted_params,
            "jitGlossary": packet.get("jitGlossary", ""),
            "rosettaLayer": {
                "sacredVerbose": decoded_verbose,
                "demoticWire": compact_wire,
                "humanIntent": human_intent,
            },
            "fallbackIntent": human_intent,
            "savingsPercent": payload.get("stats", {}).get("savingsPercent", 0.0),
        }

    def to_a2a_jsonrpc_message(
        self,
        verbose_statement: str,
        target_agent: str = "peer-agent",
        method: str = "SendMessage",
        request_id: Optional[str] = None,
        include_data_part: bool = False,
        mode: str = "wire",
    ) -> Dict[str, Any]:
        """
        Construct an official Linux Foundation A2A JSON-RPC 2.0 request
        (`SendMessage` for v1.0, or `message/send` for v0.3 compatibility).
        """
        compact_wire = str(codec.encode(verbose_statement, on_oov="nearest"))
        fp = codec.get_lexicon_fingerprint()
        parts: List[Dict[str, Any]] = []

        if mode == "sacred_jit":
            text_body = f"{codec.build_jit_micro_header(compact_wire)}\n{codec.decode(compact_wire)}"
        else:
            text_body = compact_wire

        parts.append({"kind": "text", "text": text_body})
        if include_data_part:
            parts.append({
                "kind": "data",
                "data": {
                    "telepathWire": compact_wire,
                    "lexiconFingerprint": fp,
                    "parameters": codec.extract_payloads(compact_wire),
                },
            })

        return {
            "jsonrpc": "2.0",
            "id": request_id or f"req-{uuid.uuid4().hex[:8]}",
            "method": method,
            "params": {
                "message": {
                    "role": "user",
                    "messageId": uuid.uuid4().hex,
                    "parts": parts,
                    "metadata": {
                        "extension": TELEPATH_EXTENSION_URI,
                        "lexiconFingerprint": fp,
                        "sender": self.agent_id,
                        "recipient": target_agent,
                        "mode": mode,
                    },
                }
            },
        }

    def from_a2a_jsonrpc_message(self, rpc_req: Dict[str, Any]) -> Dict[str, Any]:
        """Extract and decode Telepath content from an A2A JSON-RPC SendMessage / message/send payload."""
        params = rpc_req.get("params", {})
        msg = params.get("message", {})
        meta = msg.get("metadata", {})
        parts = msg.get("parts", [])
        wire_text = ""
        structured_data: Dict[str, Any] = {}
        for part in parts:
            kind = part.get("kind")
            if kind == "data" and isinstance(part.get("data"), dict):
                structured_data = part["data"]
                if structured_data.get("telepathWire"):
                    wire_text = structured_data["telepathWire"]
            elif kind == "text" and not wire_text:
                wire_text = part.get("text", "")

        decoded = codec.decode(wire_text) if wire_text else ""
        return {
            "method": rpc_req.get("method"),
            "messageId": msg.get("messageId"),
            "metadata": meta,
            "wire": wire_text,
            "sacredDecoded": decoded,
            "parameters": structured_data.get("parameters") or codec.extract_payloads(decoded),
        }


if __name__ == "__main__":
    adapter = A2ATransportAdapter("TOAI5_Alpha")
    sample_statement = (
        '@CTX:SYSTEM_RESOURCE :: §SYS_RESOURCE_ARBITER [target:"USD/JPY", limit:150.5, action:"BUY"] '
        '-[p:0.95, c:0.0100]-> §DATA_CAUSAL_TENSOR_MAP'
    )
    wire_pkt = adapter.pack_a2a_message("TOAI6_Beta", sample_statement, mode="wire")
    print("=== Non-Duplicated A2A Wire Packet ===")
    print(json.dumps(wire_pkt, indent=2, ensure_ascii=False))
    print("\n=== Official A2A SendMessage JSON-RPC ===")
    print(json.dumps(adapter.to_a2a_jsonrpc_message(sample_statement, "TOAI6_Beta"), indent=2, ensure_ascii=False))
