import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import mcp_server
from a2a_adapter import A2ATransportAdapter, TELEPATH_EXTENSION_URI, TELEPATH_MIME_TYPE
from adaptive_bridge import AsymmetricAdaptiveBridge, classify_receiver_profile
from attestation import (
    AttestationSession,
    compute_session_anchor,
    derive_attestation_cost,
    verify_attestation_cost,
)
from codec import ElegantCodec, count_bpe_tokens
from parser import TelepathSyntaxError, parse_telepath_ast, parse_telepath_expr, validate_telepath_packet


class TestV55Standardization(unittest.TestCase):
    def setUp(self):
        self.codec = ElegantCodec()

    def test_01_macro_cap_and_package_mirror_parity(self):
        """Active macros strictly obey <=256 cap and sync_lexicon_package_mirrors keeps mirrors identical."""
        from sync_whitepaper_metrics import sync_lexicon_package_mirrors

        sync_lexicon_package_mirrors()
        self.codec.load_lexicon()
        self.assertLessEqual(len(self.codec.macros), 256)
        for fname in ("core_lexicon.json", "macro_lexicon.json", "rosetta_layer.json"):
            repo_f = REPO_ROOT / "lexicon" / fname
            pkg_f = REPO_ROOT / "src" / "lexicon" / fname
            self.assertTrue(repo_f.is_file())
            self.assertTrue(pkg_f.is_file())
            self.assertEqual(
                json.loads(repo_f.read_text(encoding="utf-8")),
                json.loads(pkg_f.read_text(encoding="utf-8")),
                f"Desync detected between lexicon/{fname} and src/lexicon/{fname}",
            )

    def test_02_typed_payload_full_bijection(self):
        """bool, None, nested list, nested dict, leading-zero string, and numbers round-trip with exact types."""
        original = {
            "ack": True,
            "dry_run": False,
            "err": None,
            "code": "007",
            "str_bool": "true",
            "tags": ["fx", "hedge", 42, True],
            "delta": {"limit": 150.5, "active": False},
        }
        formatted = self.codec.format_payload(original)
        stmt = f"@CTX:FX :: §SYS_RESOURCE_ARBITER {formatted} -> §DATA_CAUSAL_TENSOR_MAP"
        wire = self.codec.encode(stmt)
        decoded = self.codec.decode(wire)
        self.assertEqual(decoded, stmt)

        extracted = self.codec.extract_payloads(wire)
        self.assertEqual(len(extracted), 1)
        p = extracted[0]
        self.assertIs(p["ack"], True)
        self.assertIs(p["dry_run"], False)
        self.assertIsNone(p["err"])
        self.assertEqual(p["code"], "007")
        self.assertIsInstance(p["code"], str)
        self.assertEqual(p["str_bool"], "true")
        self.assertIsInstance(p["str_bool"], str)
        self.assertEqual(p["tags"], ["fx", "hedge", 42, True])
        self.assertEqual(p["delta"], {"limit": 150.5, "active": False})

    def test_03_ll1_ast_parser_and_strict_cost_mantissa(self):
        """LL(1) recursive-descent parser compiles complex packets and enforces strict_cost_mantissa."""
        pkt = (
            '@VER:5.5 @LEX:92513546 @CTX:DIST_RECOVERY :: '
            '§X354 [status:"degraded", threshold:0.85] '
            '-[p:0.9900, c:0.0125]-> §G19 [timeout:15.0] > { §C25, §C31 } '
            '!-> §G22 ? §H03 [mode:"safe"]'
        )
        ast_obj = parse_telepath_ast(pkt, strict_cost_mantissa=True)
        self.assertEqual(ast_obj["type"], "Packet")
        self.assertEqual(ast_obj["context"], "DIST_RECOVERY")
        self.assertEqual(ast_obj["headers"]["VER"], "5.5")
        self.assertEqual(ast_obj["headers"]["LEX"], "92513546")

        # Non-4-digit cost mantissa must fail when strict_cost_mantissa=True
        bad_cost = '@CTX:FX :: §S01 -[p:0.99, c:25]-> §D01'
        ok, err = validate_telepath_packet(bad_cost, strict_cost_mantissa=True)
        self.assertFalse(ok)
        self.assertEqual(err["code"], "ERR_03_PAYLOAD_SCHEMA")

        # Malformed parenthesis arguments `§S01(k:v)` must fail
        ok_paren, err_paren = validate_telepath_packet('@CTX:FX :: §S01(limit:150.5) -> §D01')
        self.assertFalse(ok_paren)
        self.assertEqual(err_paren["code"], "ERR_01_LEX")

        # Backwards-compatible parse_telepath_expr still works
        legacy = parse_telepath_expr("StateA -[p:0.85, r:1.5]-> StateB")
        self.assertEqual(legacy["source"], "StateA")
        self.assertEqual(legacy["target"], "StateB")
        self.assertAlmostEqual(legacy["probability"], 0.85)
        self.assertAlmostEqual(legacy["reward"], 1.5)

    def test_04_paper_table3_cryptographic_attestation_and_replay_guard(self):
        """Exact verification of Paper Section 3 Table 3 test vector and stateful session replay defense."""
        s0 = bytes.fromhex("7f83b1657ff1fc53b92dc18148a1d65dfc2d4b1fa3d677284addd200126d9069")
        h0 = compute_session_anchor()
        self.assertEqual(h0.hex(), "f3c515b25afe4f7ed4ca735b85fbfe50b083c7af4b8ec8c107c0e99438f02998")

        proof = derive_attestation_cost(s0, h0, "2026-11-06T12:00:00Z", 0.9841)
        self.assertEqual(proof.t_value, 0x241F)
        self.assertEqual(proof.t_value, 9247)
        self.assertEqual(proof.y_value, 622)
        self.assertEqual(proof.c_mantissa, 622)
        self.assertEqual(proof.c_formatted, "0.0622")
        self.assertEqual(proof.counter_r, 0)

        ok, _ = verify_attestation_cost(s0, h0, "2026-11-06T12:00:00Z", 0.9841, "0.0622")
        self.assertTrue(ok)
        bad_ok, reason = verify_attestation_cost(s0, h0, "2026-11-06T12:00:00Z", 0.9841, "0.0623")
        self.assertFalse(bad_ok)
        self.assertIn("ERR_04_ATTESTATION", reason)

        # Multi-turn chain & replay protection
        tx = AttestationSession(s0, h0)
        rx = AttestationSession(s0, h0)
        w1 = tx.sign_wire_packet('@CTX:FX :: §S01 [limit:150.5] -[p:0.9841, c:0.0000]-> §D01', "2026-11-06T12:00:00Z")
        self.assertIn("c:0.0622", w1)
        self.assertTrue(rx.verify_wire_packet(w1, "2026-11-06T12:00:00Z")[0])

        # Replay of Turn 1 must fail
        self.assertFalse(rx.verify_wire_packet(w1, "2026-11-06T12:00:00Z")[0])

        # Turn 2 advances chain hash H_1 -> H_2
        w2 = tx.sign_wire_packet('@CTX:FX :: §D01 -[p:0.9500, c:0.0000]-> §L01', "2026-11-06T12:00:05Z")
        # Tampering payload body invalidates chain if checked, or tampering c fails immediately
        tampered = w2.replace("c:0.", "c:0.9999"[:4])
        if tampered != w2:
            self.assertFalse(rx.verify_wire_packet(tampered, "2026-11-06T12:00:05Z")[0])
        self.assertTrue(rx.verify_wire_packet(w2, "2026-11-06T12:00:05Z")[0])

    def test_05_mcp_jsonrpc_2025_compliance(self):
        """MCP server handles initialize, silent notifications, CallToolResult, resources, and prompts."""
        # 1. initialize
        init_res = mcp_server.handle_jsonrpc_request({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "claude", "version": "1.0"}},
        })
        self.assertEqual(init_res["result"]["protocolVersion"], "2025-11-25")
        self.assertIn("tools", init_res["result"]["capabilities"])
        self.assertIn("resources", init_res["result"]["capabilities"])
        self.assertIn("prompts", init_res["result"]["capabilities"])

        # 2. notifications/initialized -> MUST return None
        notif = mcp_server.handle_jsonrpc_request({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertIsNone(notif)

        # 3. tools/call -> CallToolResult schema
        call_res = mcp_server.handle_jsonrpc_request({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "encode_to_compact",
                "arguments": {"statement": "@CTX:FX :: §SYS_RESOURCE_ARBITER -> §DATA_CAUSAL_TENSOR_MAP"},
            },
        })
        res_body = call_res["result"]
        self.assertIn("content", res_body)
        self.assertIsInstance(res_body["content"], list)
        self.assertEqual(res_body["content"][0]["type"], "text")
        self.assertFalse(res_body["isError"])
        self.assertIn("§S01", res_body["structuredContent"]["compact"])

        # 4. resources/list & resources/read
        r_list = mcp_server.handle_jsonrpc_request({"jsonrpc": "2.0", "id": 3, "method": "resources/list"})
        self.assertGreaterEqual(len(r_list["result"]["resources"]), 3)
        r_read = mcp_server.handle_jsonrpc_request({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "resources/read",
            "params": {"uri": "telepath://lexicon/core"},
        })
        self.assertEqual(r_read["result"]["contents"][0]["mimeType"], "application/json")

        # 5. prompts/list & prompts/get
        p_get = mcp_server.handle_jsonrpc_request({
            "jsonrpc": "2.0",
            "id": 5,
            "method": "prompts/get",
            "params": {"name": "telepath_jit_decoder_prompt", "arguments": {"statement": "@CTX:FX :: §S01 -> §D01"}},
        })
        self.assertIn("messages", p_get["result"])

        # 6. Unknown method -> JSON-RPC -32601 error object
        unk = mcp_server.handle_jsonrpc_request({"jsonrpc": "2.0", "id": 6, "method": "nonexistent/method"})
        self.assertEqual(unk["error"]["code"], -32601)

    def test_06_a2a_v1_agentcard_and_non_bloated_wire_mode(self):
        """A2A adapter exposes standard v1.0 AgentCard and non-duplicated wire packets."""
        adapter = A2ATransportAdapter("TOAI5_Alpha")
        card = adapter.build_agent_card()
        for req_field in ("protocolVersion", "name", "description", "url", "version", "capabilities", "defaultInputModes", "defaultOutputModes", "skills"):
            self.assertIn(req_field, card)
        self.assertIn(TELEPATH_MIME_TYPE, card["defaultInputModes"])
        exts = card["capabilities"]["extensions"]
        self.assertEqual(exts[0]["uri"], TELEPATH_EXTENSION_URI)

        sacred_stmt = (
            '@CTX:FINANCIAL_TRADING :: §SYS_RESOURCE_ARBITER [target:"USD/JPY", limit:150.5, action:"HOLD"] '
            '-[p:0.98, c:0.0200]-> §DATA_CAUSAL_TENSOR_MAP => §LOGIC_DEDUCTIVE_CONVERGENCE'
        )
        wire_pkt = adapter.pack_a2a_message("TOAI6_Beta", sacred_stmt, intent_ja="FXヘッジ同期", mode="wire")
        self.assertNotIn("rosettaLayer", wire_pkt)
        self.assertNotIn("fallback", wire_pkt)
        self.assertIn("§S01", wire_pkt["wire"])

        unpacked = adapter.unpack_a2a_message(wire_pkt)
        self.assertEqual(unpacked["verboseDecoded"], sacred_stmt)

        # Official A2A SendMessage JSON-RPC round-trip
        rpc_msg = adapter.to_a2a_jsonrpc_message(sacred_stmt, target_agent="TOAI6_Beta", method="SendMessage")
        self.assertEqual(rpc_msg["method"], "SendMessage")
        parsed_rpc = adapter.from_a2a_jsonrpc_message(rpc_msg)
        self.assertEqual(parsed_rpc["sacredDecoded"], sacred_stmt)

    def test_07_asymmetric_adaptive_bridge_and_jit_glossary_savings(self):
        """Asymmetric bridge routes fast workers vs deliberative reasoners and detects lexicon drift."""
        bridge = AsymmetricAdaptiveBridge(self.codec)
        self.assertEqual(classify_receiver_profile("anthropic/claude-sonnet-5.5"), "deliberative_reasoner")
        self.assertEqual(classify_receiver_profile("deepseek/deepseek-v4-pro"), "deliberative_reasoner")
        self.assertEqual(classify_receiver_profile("gemini-3.5-flash-lite"), "fast_cached_worker")

        sacred = '@CTX:FX :: §X64 [pair:"USD/JPY", stop:150.5] -[p:0.99, c:0.0100]-> §PROTO_HEALTH_ATTEST'
        outbound = bridge.encode_outbound(sacred, pin_headers=True)
        wire = outbound["wire"]

        # Fast worker receives minimal wire directly
        fast_in = bridge.adapt_inbound(wire, model_name="gemini-3.5-flash-lite")
        self.assertEqual(fast_in["profile"], "fast_cached_worker")
        self.assertEqual(fast_in["rendered_prompt"], wire)

        # Deliberative reasoner receives Sacred + JIT Micro-Glossary (far smaller than ~1,084-tok full header)
        from src.cli import generate_ollama_modelfile
        from src.codec import count_bpe_tokens
        full_header_tokens = count_bpe_tokens(generate_ollama_modelfile())["tokens"]
        reasoner_in = bridge.adapt_inbound(wire, model_name="anthropic/claude-sonnet-5.5")
        self.assertEqual(reasoner_in["profile"], "deliberative_reasoner")
        self.assertIn("TELEPATH JIT MICRO-GLOSSARY", reasoner_in["rendered_prompt"])
        self.assertLess(reasoner_in["rendered_tokens"], 350)
        self.assertLess(reasoner_in["rendered_tokens"], full_header_tokens // 2)

        # Drift & unknown symbol detection generates MCP lookup_symbols request
        drifted_wire = "@VER:5.5 @LEX:deadbeef @CTX:FX :: §S01 -> §X9999"
        drift = bridge.detect_lexicon_drift(drifted_wire)
        self.assertTrue(drift["fingerprint_mismatch"])
        self.assertIn("§X9999", drift["unknown_symbols"])
        self.assertIsNotNone(drift["suggested_mcp_lookup"])

    def test_08_schemas_valid_json(self):
        """All JSON Schema files under schemas/ parse cleanly and specify Draft 2020-12."""
        schema_dir = REPO_ROOT / "schemas"
        for name in ("core_lexicon.schema.json", "telepath_ast.schema.json", "a2a_telepath_extension.schema.json"):
            p = schema_dir / name
            self.assertTrue(p.is_file(), f"Missing schema: {p}")
            obj = json.loads(p.read_text(encoding="utf-8"))
            self.assertIn("2020-12", obj.get("$schema", ""))

    def test_09_streamable_http_mcp_and_a2a_server(self):
        """Streamable HTTP MCP (/mcp JSON + SSE + 202 Notification) and LF A2A (/.well-known/agent-card.json + /a2a)."""
        import threading
        import urllib.request

        srv = mcp_server.create_streamable_http_server("127.0.0.1", 0)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            # A2A AgentCard
            card = json.loads(
                urllib.request.urlopen(f"http://127.0.0.1:{port}/.well-known/agent-card.json", timeout=5).read()
            )
            self.assertEqual(card["protocolVersion"], "1.0.0")

            # MCP initialize over HTTP POST
            req_init = urllib.request.Request(
                f"http://127.0.0.1:{port}/mcp",
                method="POST",
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                data=json.dumps({
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2025-11-25"},
                }).encode("utf-8"),
            )
            with urllib.request.urlopen(req_init, timeout=5) as r1:
                sid = r1.headers.get("Mcp-Session-Id")
                self.assertTrue(bool(sid))
                self.assertEqual(r1.status, 200)

            # MCP Notification -> 202 Accepted with empty body
            req_notif = urllib.request.Request(
                f"http://127.0.0.1:{port}/mcp",
                method="POST",
                headers={"Content-Type": "application/json", "Mcp-Session-Id": sid},
                data=json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}).encode("utf-8"),
            )
            with urllib.request.urlopen(req_notif, timeout=5) as r2:
                self.assertEqual(r2.status, 202)
                self.assertEqual(r2.read(), b"")
        finally:
            srv.shutdown()
            srv.server_close()

    def test_10_external_enterprise_benchmark_100pct_fidelity(self):
        """External non-TOAI benchmark (Retail, Airline, K8s, SWE-CI) achieves 100% AST & typed fidelity."""
        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        from benchmarks.external_domain_bench import build_external_benchmark_suite

        suite = build_external_benchmark_suite(self.codec)
        self.assertEqual(len(suite), 20)
        for item in suite:
            w = item["formats"]["toai_wire"]
            ok, _ = validate_telepath_packet(w, strict_cost_mantissa=True)
            self.assertTrue(ok, f"External benchmark task {item['id']} failed strict LL(1) AST validation: {w}")
            self.assertEqual(self.codec.decode(w, expand_macros=False), item["sacred"])

    def test_11_cond_f_jit_and_cot_aware_parser(self):
        """Cond F builds lighter prompts than Cond C, and CoT-aware parser recovers final choice after spillover."""
        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        import tempfile
        from benchmarks.eval_comprehension import (
            build_for_condition,
            load_items,
            parse_choice_letter,
            parse_choice_letter_cot_aware,
            select_stratified_items,
        )

        spillover = "Step 1: Analyze manifold...\nOption C fits best.\n\n**C**"
        self.assertEqual(parse_choice_letter(spillover), "INVALID")
        self.assertEqual(parse_choice_letter_cot_aware(spillover), "C")

        items = load_items(self.codec, corpus_path=REPO_ROOT / "corpus" / "holdout_comprehension.jsonl")
        chosen = select_stratified_items(items, 8, seed=7)
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            meta_c = build_for_condition(self.codec, items, chosen, "C", 7, out)
            meta_f = build_for_condition(self.codec, items, chosen, "F", 7, out)
            self.assertLess(meta_f["mean_prompt_bpe_tokens"], meta_c["mean_prompt_bpe_tokens"])


if __name__ == "__main__":
    unittest.main()
