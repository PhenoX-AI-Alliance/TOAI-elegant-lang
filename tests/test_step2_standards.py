"""
Tests for TOAI-elegant-lang v6.0 (SCAP) Step 2:
  1. A2A v1.0 Profile Extension (src/a2a_profile_extension.py)
  2. MCP 2026-07-28 Stateless Discovery & Cache Hints (src/mcp_server.py)
  3. AAIF RFC 2119 Draft Spec (docs/specs/ext-rosetta-semantic-v1.md)
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import a2a_profile_extension as a2a_ext
import mcp_server


class TestStep2Standards(unittest.TestCase):
    def test_01_a2a_profile_source_ascii_and_no_hardcoded_urls(self):
        src_path = SRC_DIR / "a2a_profile_extension.py"
        text = src_path.read_text(encoding="utf-8")
        self.assertTrue(text.isascii(), "a2a_profile_extension.py must be pure ASCII")
        self.assertIsNone(re.search(r"https?://", text), "External URL must not be hardcoded")

    def test_02_a2a_agent_card_extension_and_uri_resolution(self):
        pack_id = "@PACK:toai_v2_pipeline:8497debc"
        ext = a2a_ext.build_agent_card_extension(pack_id=pack_id, required=False)
        self.assertEqual(ext["uri"], a2a_ext.DEFAULT_EXTENSION_URN)
        self.assertFalse(ext["required"])
        self.assertEqual(ext["params"]["protocolVersion"], "6.0")
        self.assertEqual(ext["params"]["mediaType"], a2a_ext.A2A_MEDIA_TYPE_RISC)
        self.assertEqual(ext["params"]["packId"], pack_id)
        self.assertEqual(ext["params"]["auditStandard"], "EU-AI-ACT-ART12")
        self.assertEqual(ext["params"]["constrainedDecoding"], ["GBNF", "JSON_SCHEMA_2020_12"])

        custom_urn = "urn:toai:ext:custom-test:v2"
        with mock.patch.dict(os.environ, {"TOAI_A2A_EXTENSION_URI": custom_urn}):
            ext_env = a2a_ext.build_agent_card_extension(pack_id=pack_id, required=True)
            self.assertEqual(ext_env["uri"], custom_urn)
            self.assertTrue(ext_env["required"])

        with self.assertRaises(ValueError):
            a2a_ext.build_agent_card_extension(pack_id="INVALID_PACK")

    def test_03_a2a_extensions_header_negotiation(self):
        target = a2a_ext.DEFAULT_EXTENSION_URN
        self.assertTrue(a2a_ext.negotiate_a2a_extension({"A2A-Extensions": target}))
        self.assertTrue(
            a2a_ext.negotiate_a2a_extension(
                {"a2a-extensions": f"urn:example:other:v1 , {target} , urn:example:third:v1"}
            )
        )
        self.assertFalse(a2a_ext.negotiate_a2a_extension({"A2A-Extensions": "urn:example:other:v1"}))
        self.assertFalse(a2a_ext.negotiate_a2a_extension({}))

    def test_04_a2a_part_wrap_unwrap_and_invalid_mediatype(self):
        pack_id = "@PACK:toai_v2_pipeline:8497debc"
        wire = '@PACK:toai_v2_pipeline:8497debc :: \u00a7S01 [k:"v"] -[p:0.95]-> \u00a7D01'
        audit_meta = {"decision": "ALLOW", "merkle_root": "sha256:deadbeef"}

        part = a2a_ext.wrap_telepath_part(wire, pack_id=pack_id, audit_meta=audit_meta)
        self.assertNotIn("kind", part)
        self.assertEqual(part["mediaType"], a2a_ext.A2A_MEDIA_TYPE_RISC)
        self.assertEqual(part["text"], wire)

        unwrapped = a2a_ext.unwrap_telepath_part(part)
        self.assertEqual(unwrapped["demotic_wire"], wire)
        self.assertEqual(unwrapped["pack_id"], pack_id)
        self.assertEqual(unwrapped["rosetta_audit"], audit_meta)

        # Structured AST JSON form (oneof content=data, no 'kind')
        ast_obj = {"pack_id": pack_id, "src_op": "S01", "dst_op": "D01"}
        ast_part = a2a_ext.wrap_telepath_ast_part(ast_obj, pack_id=pack_id, audit_meta=audit_meta)
        self.assertNotIn("kind", ast_part)
        self.assertEqual(ast_part["mediaType"], a2a_ext.A2A_MEDIA_TYPE_AST)
        self.assertEqual(ast_part["data"], ast_obj)
        unwrapped_ast = a2a_ext.unwrap_telepath_part(ast_part)
        self.assertEqual(unwrapped_ast["ast_data"], ast_obj)
        self.assertEqual(unwrapped_ast["pack_id"], pack_id)

        # Legacy A2A v0.3 {"kind": "text", "text": ...} accepted when allow_legacy_v03=True, rejected in strict v1.0
        legacy_part = {
            "kind": "text",
            "text": wire,
            "mediaType": a2a_ext.A2A_MEDIA_TYPE_RISC,
            "metadata": {
                a2a_ext.DEFAULT_EXTENSION_URN: {
                    "packId": pack_id,
                    "wireFormat": "demotic-risc-v6",
                }
            },
        }
        legacy_unwrapped = a2a_ext.unwrap_telepath_part(legacy_part)
        self.assertEqual(legacy_unwrapped["demotic_wire"], wire)
        self.assertEqual(legacy_unwrapped["pack_id"], pack_id)
        with self.assertRaises(ValueError):
            a2a_ext.unwrap_telepath_part(legacy_part, allow_legacy_v03=False)

        # Mismatched v0.3 kind='data' carrying 'text' must be rejected
        with self.assertRaises(ValueError):
            a2a_ext.unwrap_telepath_part(
                {
                    "kind": "data",
                    "text": wire,
                    "mediaType": a2a_ext.A2A_MEDIA_TYPE_RISC,
                    "metadata": {a2a_ext.DEFAULT_EXTENSION_URN: {"packId": pack_id}},
                }
            )

        with self.assertRaises(ValueError):
            a2a_ext.unwrap_telepath_part({"mediaType": "text/plain", "text": wire})

        with self.assertRaises(ValueError):
            a2a_ext.unwrap_telepath_part(
                {"mediaType": a2a_ext.A2A_MEDIA_TYPE_RISC, "text": wire, "metadata": {}}
            )

    def test_05_mcp_server_discover_and_list_cache_hints(self):
        disc_resp = mcp_server.handle_jsonrpc_request(
            {"jsonrpc": "2.0", "id": 10, "method": "server/discover"}
        )
        self.assertIsNotNone(disc_resp)
        res = disc_resp["result"]
        self.assertEqual(res["resultType"], "server/discover")
        self.assertEqual(res["supportedProtocolVersions"], ["2026-07-28", "2025-11-25"])
        self.assertTrue(res["stateless"])
        self.assertEqual(res["ttlMs"], 86400000)
        self.assertEqual(res["cacheScope"], "global")
        self.assertIn("serverInfo", res)
        self.assertIn("capabilities", res)

        for method in ("tools/list", "resources/list", "prompts/list"):
            list_resp = mcp_server.handle_jsonrpc_request(
                {"jsonrpc": "2.0", "id": 11, "method": method}
            )
            self.assertEqual(list_resp["result"]["ttlMs"], 86400000)
            self.assertEqual(list_resp["result"]["cacheScope"], "global")

    def test_06_mcp_stateless_meta_validation_and_backward_compat(self):
        # Matching valid header and _meta.protocolVersion -> passes
        ok_resp = mcp_server.handle_jsonrpc_request(
            {
                "jsonrpc": "2.0",
                "id": 20,
                "method": "tools/list",
                "params": {"_meta": {"protocolVersion": "2026-07-28"}},
            },
            headers={"mcp-protocol-version": "2026-07-28"},
        )
        self.assertIn("result", ok_resp)

        # Mismatch between header and params._meta.protocolVersion -> -32020
        mismatch_resp = mcp_server.handle_jsonrpc_request(
            {
                "jsonrpc": "2.0",
                "id": 21,
                "method": "tools/list",
                "params": {"_meta": {"protocolVersion": "2025-11-25"}},
            },
            headers={"MCP-Protocol-Version": "2026-07-28"},
        )
        self.assertEqual(mismatch_resp["error"]["code"], -32020)

        # Unsupported version in header or _meta -> -32022
        unsup_hdr = mcp_server.handle_jsonrpc_request(
            {"jsonrpc": "2.0", "id": 22, "method": "tools/list"},
            headers={"MCP-Protocol-Version": "2099-01-01"},
        )
        self.assertEqual(unsup_hdr["error"]["code"], -32022)

        unsup_meta = mcp_server.handle_jsonrpc_request(
            {
                "jsonrpc": "2.0",
                "id": 23,
                "method": "tools/list",
                "params": {"_meta": {"protocolVersion": "1999-12-31"}},
            }
        )
        self.assertEqual(unsup_meta["error"]["code"], -32022)

        # Backward compatibility: 2025-11-25 initialize handshake still succeeds
        init_resp = mcp_server.handle_jsonrpc_request(
            {
                "jsonrpc": "2.0",
                "id": 24,
                "method": "initialize",
                "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "legacy", "version": "1.0"}},
            }
        )
        self.assertEqual(init_resp["result"]["protocolVersion"], "2025-11-25")

    def test_07_streamable_http_stateless_discover_and_spec_doc(self):
        spec_path = REPO_ROOT / "docs" / "specs" / "ext-rosetta-semantic-v1.md"
        self.assertTrue(spec_path.is_file())
        spec_lines = spec_path.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(spec_lines), 200)
        spec_text = "\n".join(spec_lines)
        for kw in ("MUST", "SHOULD", "MAY", "a2a.proto", "A2A-Extensions", "application/vnd.toai.telepath+risc", "Merkle Root"):
            self.assertIn(kw, spec_text)

        srv = mcp_server.create_streamable_http_server("127.0.0.1", 0)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/mcp",
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "MCP-Protocol-Version": "2026-07-28",
                },
                data=json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 30,
                        "method": "server/discover",
                        "params": {"_meta": {"protocolVersion": "2026-07-28"}},
                    }
                ).encode("utf-8"),
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(body["result"]["resultType"], "server/discover")
                self.assertTrue(body["result"]["stateless"])
                self.assertEqual(body["result"]["cacheScope"], "global")
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
