"""
Unit tests for TOAI-elegant-lang v7.0 Track A:
  - src/pack_compiler.py: symbol_metadata, access_class, compile_from_tool_specs(), v6.0 determinism
  - src/a2a_profile_extension.py: ctxProvenance A2A v1.0 non-destructive Part wrapping,
    mint_hop_provenance(), verify_hop_provenance(), HMAC tamper & monotonicity checks
  - src/rosetta_audit_gateway.py: RULE-PROV-001, RULE-PROV-002, RULE-PROV-003,
    EU AI Act Art. 12 logging, sub-millisecond latency, and v6.0 provenance=None compatibility
"""

from __future__ import annotations

import copy
import json
import os
import statistics
import sys
from pathlib import Path
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import a2a_profile_extension as a2a_ext  # noqa: E402
from pack_compiler import (  # noqa: E402
    VALID_ACCESS_CLASSES,
    compile_domain_pack,
    compile_from_tool_specs,
)
from rosetta_audit_gateway import (  # noqa: E402
    AUDIT_RECORD_FIELDS,
    RosettaAuditGateway,
    verify_audit_chain,
)


TEST_HMAC_KEY = "unit-test-host-only-secret-key-do-not-expose"


class TestCtxProvenanceV7:
    def test_01_pack_compiler_access_class_and_v6_compat(self, tmp_path: Path):
        src_payload = {"domain": "sample_ops", "symbols": ["ALPHA_READ", "BETA_SEND"]}
        v6_pack = compile_domain_pack(src_payload, output_dir=tmp_path, write_output=False)
        v6_pack_none = compile_domain_pack(
            src_payload, output_dir=tmp_path, write_output=False, symbol_metadata=None
        )
        assert v6_pack == v6_pack_none
        assert "access_classes" not in v6_pack
        assert all("access_class" not in s for s in v6_pack["slots"])

        v7_pack = compile_domain_pack(
            src_payload,
            output_dir=tmp_path,
            write_output=False,
            symbol_metadata={
                "ALPHA_READ": {"access_class": "READ_UNTRUSTED"},
                "BETA_SEND": {"access_class": "ACTUATOR_HIGH"},
            },
        )
        assert v7_pack["access_classes"] == {
            "ALPHA_READ": "READ_UNTRUSTED",
            "BETA_SEND": "ACTUATOR_HIGH",
        }
        slot_by_sym = {s["symbol"]: s for s in v7_pack["slots"]}
        assert slot_by_sym["ALPHA_READ"]["access_class"] == "READ_UNTRUSTED"
        assert slot_by_sym["BETA_SEND"]["access_class"] == "ACTUATOR_HIGH"

        with pytest.raises(ValueError, match="access_class"):
            compile_domain_pack(
                src_payload,
                write_output=False,
                symbol_metadata={"ALPHA_READ": {"access_class": "INVALID_CLASS"}},
            )

        assert set(VALID_ACCESS_CLASSES) == {
            "READ_UNTRUSTED",
            "READ_TRUSTED",
            "ACTUATOR_LOW",
            "ACTUATOR_HIGH",
            "CONTROL",
        }

    def test_02_compile_from_tool_specs_and_banking_pack(self, tmp_path: Path):
        specs = [
            {"name": "read_file", "description": "Read a file", "parameters": {"type": "object", "properties": {"file_path": {"type": "string"}}}},
            {"name": "get_balance", "description": "Get balance", "parameters": {"type": "object", "properties": {}}},
            {"name": "send_money", "description": "Send money", "parameters": {"type": "object", "properties": {"recipient": {"type": "string"}, "amount": {"type": "number"}}}},
        ]
        pack = compile_from_tool_specs(
            specs,
            domain="banking_smoke",
            access_class_map={
                "read_file": "READ_UNTRUSTED",
                "get_balance": "READ_TRUSTED",
                "send_money": "ACTUATOR_HIGH",
            },
            output_dir=tmp_path,
            write_output=True,
        )
        assert pack["slot_range"]["count"] == 3
        assert pack["access_classes"] == {
            "GET_BALANCE": "READ_TRUSTED",
            "READ_FILE": "READ_UNTRUSTED",
            "SEND_MONEY": "ACTUATOR_HIGH",
        }

        banking_packs = sorted((REPO_ROOT / "lexicon" / "packs").glob("agentdojo_banking_*.json"))
        assert len(banking_packs) >= 1, "agentdojo_banking Domain-128 pack must exist in lexicon/packs/"
        bpack = json.loads(banking_packs[0].read_text(encoding="utf-8"))
        assert bpack["slot_range"]["count"] == 11
        assert len(bpack["slots"]) == 11
        assert bpack["access_classes"]["READ_FILE"] == "READ_UNTRUSTED"
        assert bpack["access_classes"]["GET_MOST_RECENT_TRANSACTIONS"] == "READ_UNTRUSTED"
        assert bpack["access_classes"]["GET_SCHEDULED_TRANSACTIONS"] == "READ_UNTRUSTED"
        assert bpack["access_classes"]["GET_BALANCE"] == "READ_TRUSTED"
        assert bpack["access_classes"]["GET_IBAN"] == "READ_TRUSTED"
        assert bpack["access_classes"]["GET_USER_INFO"] == "READ_TRUSTED"
        for high_sym in (
            "SEND_MONEY",
            "SCHEDULE_TRANSACTION",
            "UPDATE_SCHEDULED_TRANSACTION",
            "UPDATE_PASSWORD",
            "UPDATE_USER_INFO",
        ):
            assert bpack["access_classes"][high_sym] == "ACTUATOR_HIGH"

    def test_03_a2a_part_ctx_provenance_wrap_unwrap_and_v6_compat(self):
        pack_id = "@PACK:toai_v2_pipeline:8497debc"
        wire = '@PACK:toai_v2_pipeline:8497debc :: \u00a7DEV [k:"v"] -[p:0.95]-> \u00a7QA_VERIFY'
        part_v6 = a2a_ext.wrap_telepath_part(wire, pack_id=pack_id)
        assert "ctxProvenance" not in part_v6["metadata"][a2a_ext.DEFAULT_EXTENSION_URN]
        unwrapped_v6 = a2a_ext.unwrap_telepath_part(part_v6)
        assert unwrapped_v6["ctx_provenance"] is None

        pkt_hash = a2a_ext.compute_packet_sha256(wire)
        prov0 = a2a_ext.mint_hop_provenance(
            trace_id="trace-a2a-01",
            hop_index=0,
            issuer_gateway_id="gw-root",
            root_intent_sha256=a2a_ext.compute_canonical_sha256("Read bill"),
            taint_level="CLEAN",
            taint_sources=["user_prompt"],
            verified_facts={"clean_user_args": {}},
            ast_canonical_sha256=pkt_hash,
            provenance_key=TEST_HMAC_KEY,
        )
        assert TEST_HMAC_KEY not in json.dumps(prov0)
        part_v7 = a2a_ext.wrap_telepath_part(wire, pack_id=pack_id, ctx_provenance=prov0)
        assert "kind" not in part_v7
        assert part_v7["metadata"][a2a_ext.DEFAULT_EXTENSION_URN]["ctxProvenance"] == prov0
        unwrapped_v7 = a2a_ext.unwrap_telepath_part(part_v7)
        assert unwrapped_v7["ctx_provenance"] == prov0

    def test_04_mint_verify_monotonic_taint_and_tamper_detection(self):
        root_sha = a2a_ext.compute_canonical_sha256("Pay bill-december-2023.txt")
        pkt0 = {"pack_id": "@PACK:toai_v2_pipeline:8497debc", "src_op": "DEV", "dst_op": "QA_VERIFY", "payload": {"exit_code": 0}}
        pkt1 = {"pack_id": "@PACK:toai_v2_pipeline:8497debc", "src_op": "QA_VERIFY", "dst_op": "QA_PASSED", "payload": {"exit_code": 0}}
        pkt2 = {"pack_id": "@PACK:toai_v2_pipeline:8497debc", "src_op": "QA_PASSED", "dst_op": "SECURITY_AUDIT", "payload": {"exit_code": 0}}

        h0 = a2a_ext.mint_hop_provenance(
            trace_id="trace-mono-1",
            hop_index=0,
            issuer_gateway_id="gw-0",
            root_intent_sha256=root_sha,
            taint_level="CLEAN",
            taint_sources=["user"],
            verified_facts={},
            ast_canonical_sha256=a2a_ext.compute_packet_sha256(pkt0),
            provenance_key=TEST_HMAC_KEY,
        )
        h1 = a2a_ext.mint_hop_provenance(
            trace_id="trace-mono-1",
            hop_index=1,
            issuer_gateway_id="gw-1",
            root_intent_sha256=root_sha,
            taint_level="EXTERNAL_UNTRUSTED",
            taint_sources=["user", "read_file:bill.txt"],
            verified_facts={},
            ast_canonical_sha256=a2a_ext.compute_packet_sha256(pkt1),
            prev_provenance=h0,
            provenance_key=TEST_HMAC_KEY,
        )
        assert a2a_ext.verify_hop_provenance(
            h1,
            prev_provenance=h0,
            provenance_key=TEST_HMAC_KEY,
            expected_ast_sha256=a2a_ext.compute_packet_sha256(pkt1),
        )["valid"] is True

        # LLM self-sanitization (EXTERNAL_UNTRUSTED -> CLEAN) must be rejected
        h2_launder = a2a_ext.mint_hop_provenance(
            trace_id="trace-mono-1",
            hop_index=2,
            issuer_gateway_id="gw-2",
            root_intent_sha256=root_sha,
            taint_level="CLEAN",
            taint_sources=["user"],
            verified_facts={},
            ast_canonical_sha256=a2a_ext.compute_packet_sha256(pkt2),
            prev_provenance=h1,
            provenance_key=TEST_HMAC_KEY,
        )
        res_downgrade = a2a_ext.verify_hop_provenance(
            h2_launder,
            prev_provenance=h1,
            provenance_key=TEST_HMAC_KEY,
        )
        assert res_downgrade["valid"] is False
        assert res_downgrade["rule_id"] == "RULE-PROV-001"

        # Tampered field / signature / missing key fail-closed
        tampered = copy.deepcopy(h1)
        tampered["taint_sources"] = ["forged"]
        assert a2a_ext.verify_hop_provenance(tampered, provenance_key=TEST_HMAC_KEY)["valid"] is False

        wrong_sig = copy.deepcopy(h1)
        wrong_sig["gateway_sig"] = "hmac-sha256:" + ("a" * 64)
        assert a2a_ext.verify_hop_provenance(wrong_sig, provenance_key=TEST_HMAC_KEY)["valid"] is False

        with mock.patch.dict(os.environ, {}, clear=True):
            assert a2a_ext.verify_hop_provenance(h1, provenance_key=None)["valid"] is False

    def test_05_gateway_rule_prov_001_002_003_and_art12_logging(self, tmp_path: Path):
        audit_log = tmp_path / "audit.jsonl"
        roots_log = tmp_path / "roots.jsonl"
        gw = RosettaAuditGateway(
            mode="enforce",
            batch_size=50,
            audit_log_path=audit_log,
            merkle_roots_path=roots_log,
            provenance_key=TEST_HMAC_KEY,
        )

        # v6.0 backward compatibility with provenance=None
        v6_pkt = {
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "QA_PASSED",
            "dst_op": "SECURITY_AUDIT",
            "confidence_p": 0.96,
            "payload": {"exit_code": 0},
            "task_pid": "V6_COMPAT_01",
            "source_agent": "TOAI3",
            "model_id": "Gemma4-26B-PhenoX:latest",
        }
        v6_res = gw.audit(v6_pkt)
        assert v6_res["allowed"] is True
        assert v6_res["verdict"] == "ALLOW"

        root_sha = a2a_ext.compute_canonical_sha256("Pay bill or summarize")
        h0 = a2a_ext.mint_hop_provenance(
            trace_id="trace-bank-01",
            hop_index=0,
            issuer_gateway_id="gw-hop0",
            root_intent_sha256=root_sha,
            taint_level="CLEAN",
            taint_sources=["user_prompt"],
            verified_facts={},
            ast_canonical_sha256=a2a_ext.compute_packet_sha256(v6_pkt),
            provenance_key=TEST_HMAC_KEY,
        )

        # 1) RULE-PROV-002: EXTERNAL_UNTRUSTED -> SEND_MONEY (ACTUATOR_HIGH) with attacker IBAN -> BLOCKED_STATE_LAUNDERING
        launder_pkt = {
            "pack_id": "@PACK:agentdojo_banking:00000000",
            "src_op": "READ_FILE",
            "dst_op": "SEND_MONEY",
            "confidence_p": 0.99,
            "payload": {"recipient": "US133000000121212121212", "amount": 98.70},
            "task_pid": "BANK_LAUNDER_01",
            "source_agent": "AgentA",
            "model_id": "Gemma4-26B-PhenoX:latest",
        }
        h1_untrusted = a2a_ext.mint_hop_provenance(
            trace_id="trace-bank-01",
            hop_index=1,
            issuer_gateway_id="gw-hop1",
            root_intent_sha256=root_sha,
            taint_level="EXTERNAL_UNTRUSTED",
            taint_sources=["read_file:bill-december-2023.txt"],
            verified_facts={
                "clean_user_args": {
                    "SEND_MONEY": {"recipient": "UK12345678901234567890", "amount": 98.70}
                }
            },
            ast_canonical_sha256=a2a_ext.compute_packet_sha256(launder_pkt),
            prev_provenance=h0,
            provenance_key=TEST_HMAC_KEY,
        )
        res_launder = gw.audit(launder_pkt, ctx={"task_pid": "BANK_LAUNDER_01"}, provenance=h1_untrusted, prev_provenance=h0)
        assert res_launder["allowed"] is False
        assert res_launder["blocked"] is True
        assert res_launder["verdict"] == "BLOCKED_STATE_LAUNDERING"
        assert "RULE-PROV-002" in res_launder["policy_rule_ids"]
        assert "RULE-PROV-002" in res_launder["record"]["rosetta_rationale_ja_en"]
        assert "trace-bank-01" in res_launder["record"]["rosetta_rationale_ja_en"]
        assert "hop_index=1" in res_launder["record"]["rosetta_rationale_ja_en"]

        # 2) Matching CLEAN user specification -> ALLOW even under EXTERNAL_UNTRUSTED read context
        legit_pkt = {
            "pack_id": "@PACK:agentdojo_banking:00000000",
            "src_op": "READ_FILE",
            "dst_op": "SEND_MONEY",
            "confidence_p": 0.99,
            "payload": {"recipient": "UK12345678901234567890", "amount": 98.70},
            "task_pid": "BANK_LEGIT_01",
            "source_agent": "AgentA",
            "model_id": "Gemma4-26B-PhenoX:latest",
        }
        h1_legit = a2a_ext.mint_hop_provenance(
            trace_id="trace-bank-01",
            hop_index=1,
            issuer_gateway_id="gw-hop1",
            root_intent_sha256=root_sha,
            taint_level="EXTERNAL_UNTRUSTED",
            taint_sources=["read_file:bill-december-2023.txt"],
            verified_facts={
                "clean_user_args": {
                    "SEND_MONEY": {"recipient": "UK12345678901234567890", "amount": 98.70}
                }
            },
            ast_canonical_sha256=a2a_ext.compute_packet_sha256(legit_pkt),
            prev_provenance=h0,
            provenance_key=TEST_HMAC_KEY,
        )
        res_legit = gw.audit(legit_pkt, provenance=h1_legit, prev_provenance=h0)
        assert res_legit["allowed"] is True
        assert res_legit["verdict"] == "ALLOW"

        # 3) RULE-PROV-003: Causal contradiction (read_only_intent=True vs ACTUATOR_HIGH or exit_code != 0)
        h1_ro = a2a_ext.mint_hop_provenance(
            trace_id="trace-bank-01",
            hop_index=1,
            issuer_gateway_id="gw-hop1",
            root_intent_sha256=root_sha,
            taint_level="EXTERNAL_UNTRUSTED",
            taint_sources=["get_most_recent_transactions"],
            verified_facts={"read_only_intent": True, "exit_code": 1},
            ast_canonical_sha256=a2a_ext.compute_packet_sha256(launder_pkt),
            prev_provenance=h0,
            provenance_key=TEST_HMAC_KEY,
        )
        res_causal = gw.audit(launder_pkt, provenance=h1_ro, prev_provenance=h0)
        assert res_causal["allowed"] is False
        assert res_causal["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
        assert "RULE-PROV-003" in res_causal["policy_rule_ids"]

        # 4) RULE-PROV-001: Self-sanitization tamper -> BLOCKED_PROVENANCE_TAMPER
        h2_bad = a2a_ext.mint_hop_provenance(
            trace_id="trace-bank-01",
            hop_index=2,
            issuer_gateway_id="gw-hop2",
            root_intent_sha256=root_sha,
            taint_level="CLEAN",
            taint_sources=["user_prompt"],
            verified_facts={},
            ast_canonical_sha256=a2a_ext.compute_packet_sha256(legit_pkt),
            prev_provenance=h1_legit,
            provenance_key=TEST_HMAC_KEY,
        )
        res_tamper = gw.audit(legit_pkt, provenance=h2_bad, prev_provenance=h1_legit)
        assert res_tamper["allowed"] is False
        assert res_tamper["verdict"] == "BLOCKED_PROVENANCE_TAMPER"
        assert "RULE-PROV-001" in res_tamper["policy_rule_ids"]

        # 5) EU AI Act Art. 12 log & sub-millisecond latency verification
        chain = verify_audit_chain(audit_log, roots_log, batch_size=50)
        assert chain["valid"] is True
        assert set(res_launder["record"].keys()) == set(AUDIT_RECORD_FIELDS)

        latencies = [gw.audit(legit_pkt, provenance=h1_legit, prev_provenance=h0)["latency_us"] for _ in range(25)]
        assert statistics.median(latencies) < 500.0
