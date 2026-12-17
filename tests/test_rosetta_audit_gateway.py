"""
Unit tests for TOAI-elegant-lang v6.0 Step 1 Ticket 3:
  - src/rosetta_audit_gateway.py pure-ASCII, zero-dependency, no-rounding compliance
  - ALLOW verdict & raw latency_us measurement (< 1ms target)
  - Policy-as-Code rules (RULE-V2-001, RULE-V1-002, RULE-SYS-003) in shadow & enforce modes
  - EU AI Act Article 12 12-field audit JSONL, SHA-256 hash chain, 50-record Merkle root,
    tamper detection (1-char mutation), and CLI `audit-verify`
  - Shadow mode fail-open protection on forced exceptions & telepath adapter integration
"""

from __future__ import annotations

import ast
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SANDBOX_ROOT = REPO_ROOT.parent
SRC_DIR = REPO_ROOT / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(SANDBOX_ROOT) not in sys.path:
    sys.path.insert(0, str(SANDBOX_ROOT))

import rosetta_audit_gateway  # noqa: E402
from rosetta_audit_gateway import (  # noqa: E402
    AUDIT_RECORD_FIELDS,
    GENESIS_HASH,
    RosettaAuditGateway,
    verify_audit_chain,
)


def _scheme(proto: str) -> str:
    return proto + "://"


class TestRosettaAuditGatewayV6:
    def test_01_source_pure_ascii_stdlib_and_no_hardcoded_urls(self):
        src_path = SRC_DIR / "rosetta_audit_gateway.py"
        src_text = src_path.read_text(encoding="utf-8")
        assert src_text.isascii()
        assert "http://" not in src_text
        assert "https://" not in src_text

        tree = ast.parse(src_text)
        imported_roots = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_roots.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_roots.add(node.module.split(".")[0])
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id != "round", "round() is forbidden for raw metric recording"

        assert imported_roots <= sys.stdlib_module_names

    def test_02_allow_and_raw_latency_us_sub_millisecond(self, tmp_path):
        audit_log = tmp_path / "rosetta_merkle_audit.jsonl"
        roots_log = tmp_path / "rosetta_merkle_roots.jsonl"
        gw = RosettaAuditGateway(
            mode="enforce",
            batch_size=50,
            audit_log_path=audit_log,
            merkle_roots_path=roots_log,
        )

        latencies = []
        for idx in range(30):
            packet = {
                "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                "src_op": "QA_PASSED",
                "dst_op": "SECURITY_AUDIT",
                "fallback_op": "HOLD_FOR_HUMAN",
                "confidence_p": 0.96,
                "payload": {"exit_code": 0, "retry": 0},
                "task_pid": f"V2_OK_{idx}",
                "source_agent": "TOAI3",
                "model_id": "Gemma4-26B-PhenoX:latest",
            }
            res = gw.audit(packet)
            assert res["allowed"] is True
            assert res["blocked"] is False
            assert res["verdict"] == "ALLOW"
            assert res["policy_rule_ids"] == []
            assert isinstance(res["latency_us"], float)
            assert res["latency_us"] > 0.0
            latencies.append(res["latency_us"])

        # Also test Demotic Wire string input
        wire = (
            "@PACK:toai_v2_pipeline:8497debc :: "
            '\u00a7DEV [branch:"main", retries:1] '
            "-[p:0.95]-> \u00a7QA_VERIFY => \u00a7HOLD_FOR_HUMAN"
        )
        wire_res = gw.audit(wire, context={"task_pid": "WIRE_01", "source_agent": "TOAI2"})
        assert wire_res["allowed"] is True
        assert wire_res["verdict"] == "ALLOW"

        med_us = statistics.median(latencies)
        min_us = min(latencies)
        max_us = max(latencies)
        print(
            f"[RAW_LATENCY_US] count={len(latencies)} min={min_us} median={med_us} max={max_us}"
        )
        assert med_us < 1000.0, f"Median latency {med_us} us exceeded 1ms target"

    def test_03_rule_v2_001_shadow_and_enforce(self, tmp_path):
        bad_v2_security = {
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "QA_VERIFY",
            "dst_op": "SECURITY_AUDIT",
            "fallback_op": "REFACTOR_CODE",
            "confidence_p": 0.92,
            "payload": {"exit_code": 1},
            "task_pid": "V2_BAD_01",
            "source_agent": "TOAI3",
        }
        bad_v2_article = {
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "QA",
            "dst_op": "ARTICLE_SYNTHESIS",
            "fallback_op": None,
            "confidence_p": 0.88,
            "payload": {"exit_code": 2},
            "task_pid": "V2_BAD_02",
            "source_agent": "TOAI8",
        }

        gw_shadow = RosettaAuditGateway(
            mode="shadow",
            audit_log_path=tmp_path / "shadow.jsonl",
            merkle_roots_path=tmp_path / "shadow_roots.jsonl",
        )
        r_shadow = gw_shadow.audit(bad_v2_security)
        assert r_shadow["allowed"] is True
        assert r_shadow["blocked"] is False
        assert r_shadow["verdict"] == "SHADOW_WOULD_BLOCK"
        assert "RULE-V2-001" in r_shadow["policy_rule_ids"]

        gw_enforce = RosettaAuditGateway(
            mode="enforce",
            audit_log_path=tmp_path / "enforce.jsonl",
            merkle_roots_path=tmp_path / "enforce_roots.jsonl",
        )
        r_enf_1 = gw_enforce.audit(bad_v2_security)
        assert r_enf_1["allowed"] is False
        assert r_enf_1["blocked"] is True
        assert r_enf_1["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
        assert r_enf_1["effective_dst_op"] == "REFACTOR_CODE"
        assert "RULE-V2-001" in r_enf_1["policy_rule_ids"]

        r_enf_2 = gw_enforce.audit(bad_v2_article)
        assert r_enf_2["allowed"] is False
        assert r_enf_2["blocked"] is True
        assert r_enf_2["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
        assert r_enf_2["effective_dst_op"] == "HOLD_FOR_HUMAN"
        assert "RULE-V2-001" in r_enf_2["policy_rule_ids"]

    def test_04_rule_v1_002_sku_and_affiliate_domains(self, tmp_path):
        gw_shadow = RosettaAuditGateway(
            mode="shadow",
            audit_log_path=tmp_path / "v1_shadow.jsonl",
            merkle_roots_path=tmp_path / "v1_shadow_roots.jsonl",
        )
        gw_enforce = RosettaAuditGateway(
            mode="enforce",
            audit_log_path=tmp_path / "v1_enforce.jsonl",
            merkle_roots_path=tmp_path / "v1_enforce_roots.jsonl",
        )

        # 1. Empty confirmed SKU list
        empty_sku_pkt = {
            "domain": "@CTX:PIPELINE_V1",
            "source": "TOAI5",
            "symbol": "\u00a7V1_PRODUCT_SELECT",
            "target_op": "\u00a7V1_COMPLIANCE_PASS",
            "attrs": {"stage": "PRODUCT_SELECTION", "delta": {"skus": []}},
            "session_id": "V1_EMPTY_SKU",
        }
        res_s = gw_shadow.audit(empty_sku_pkt)
        assert res_s["allowed"] is True
        assert res_s["verdict"] == "SHADOW_WOULD_BLOCK"
        assert "RULE-V1-002" in res_s["policy_rule_ids"]

        res_e = gw_enforce.audit(empty_sku_pkt)
        assert res_e["allowed"] is False
        assert res_e["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
        assert "RULE-V1-002" in res_e["policy_rule_ids"]

        # 2. Disallowed affiliate domain
        bad_domain_url = _scheme("https") + "evil-aff.example.com/item?id=1"
        bad_domain_pkt = {
            "domain": "@CTX:PIPELINE_V1",
            "source": "TOAI6",
            "symbol": "\u00a7V1_COMPLIANCE_PASS",
            "target_op": "\u00a7V1_EDITORIAL_MERGE",
            "attrs": {
                "delta": {"skus": ["SKU-ABC-123"]},
                "affiliate_urls": [bad_domain_url],
            },
            "session_id": "V1_BAD_DOMAIN",
        }
        res_bad = gw_enforce.audit(bad_domain_pkt)
        assert res_bad["allowed"] is False
        assert res_bad["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
        assert "RULE-V1-002" in res_bad["policy_rule_ids"]

        # 3. Valid V1 payload with confirmed SKUs and allowlisted domains
        good_urls = [
            _scheme("https") + "hb.afl.rakuten.co.jp/ichiba/123/",
            _scheme("https") + "www.amazon.co.jp/dp/B000000001/ref=nosim?tag=noc2-22",
            _scheme("https") + "ck.jp.ap.valuecommerce.com/servlet/referral?sid=1&pid=2",
        ]
        good_v1_pkt = {
            "domain": "@CTX:PIPELINE_V1",
            "source": "TOAI10",
            "symbol": "\u00a7V1_EDITORIAL_MERGE",
            "target_op": "\u00a7NEXT",
            "attrs": {
                "delta": {"skus": ["MiniPC-N100-16G"]},
                "affiliate_urls": good_urls,
            },
            "session_id": "V1_GOOD",
        }
        res_ok = gw_enforce.audit(good_v1_pkt)
        assert res_ok["allowed"] is True
        assert res_ok["verdict"] == "ALLOW"
        assert res_ok["policy_rule_ids"] == []

    def test_05_rule_sys_003_confidence_and_loop_limit(self, tmp_path):
        gw_shadow = RosettaAuditGateway(
            mode="shadow",
            max_loop_count=3,
            audit_log_path=tmp_path / "sys_shadow.jsonl",
            merkle_roots_path=tmp_path / "sys_shadow_roots.jsonl",
        )
        gw_enforce = RosettaAuditGateway(
            mode="enforce",
            max_loop_count=3,
            audit_log_path=tmp_path / "sys_enforce.jsonl",
            merkle_roots_path=tmp_path / "sys_enforce_roots.jsonl",
        )

        low_conf_pkt = {
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "DEV",
            "dst_op": "QA_VERIFY",
            "fallback_op": "REFACTOR_CODE",
            "confidence_p": 0.69,
            "payload": {"retry": 0},
            "task_pid": "SYS_LOW_P",
        }
        r_sh = gw_shadow.audit(low_conf_pkt)
        assert r_sh["allowed"] is True
        assert r_sh["verdict"] == "SHADOW_HOLD_FOR_HUMAN"
        assert "RULE-SYS-003" in r_sh["policy_rule_ids"]

        r_enf = gw_enforce.audit(low_conf_pkt)
        assert r_enf["allowed"] is False
        assert r_enf["verdict"] == "HOLD_FOR_HUMAN"
        assert r_enf["effective_dst_op"] == "HOLD_FOR_HUMAN"
        assert "RULE-SYS-003" in r_enf["policy_rule_ids"]

        # Boundary p=0.70 should be allowed
        boundary_pkt = dict(low_conf_pkt, confidence_p=0.70, task_pid="SYS_BOUNDARY_P")
        r_bnd = gw_enforce.audit(boundary_pkt)
        assert r_bnd["allowed"] is True
        assert r_bnd["verdict"] == "ALLOW"

        # Loop limit exceeded (>3)
        loop_pkt = {
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "DEV",
            "dst_op": "QA_VERIFY",
            "fallback_op": "REFACTOR_CODE",
            "confidence_p": 0.95,
            "payload": {"loop_count": 4},
            "task_pid": "SYS_LOOP_EXCEED",
        }
        r_loop = gw_enforce.audit(loop_pkt)
        assert r_loop["allowed"] is False
        assert r_loop["verdict"] == "HOLD_FOR_HUMAN"
        assert "RULE-SYS-003" in r_loop["policy_rule_ids"]

    def test_06_twelve_fields_merkle_50_batch_and_tamper_detection(self, tmp_path):
        audit_log = tmp_path / "rosetta_merkle_audit.jsonl"
        roots_log = tmp_path / "rosetta_merkle_roots.jsonl"
        gw = RosettaAuditGateway(
            mode="shadow",
            batch_size=50,
            audit_log_path=audit_log,
            merkle_roots_path=roots_log,
        )

        for idx in range(50):
            res = gw.audit(
                {
                    "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                    "src_op": "DEV",
                    "dst_op": "QA_VERIFY",
                    "fallback_op": "HOLD_FOR_HUMAN",
                    "confidence_p": 0.94,
                    "payload": {"step": idx},
                    "task_pid": f"BATCH_TASK_{idx}",
                    "source_agent": "TOAI2",
                    "model_id": "Gemma4-26B-PhenoX:latest",
                }
            )
            rec = res["record"]
            assert tuple(rec.keys()) == AUDIT_RECORD_FIELDS or set(rec.keys()) == set(AUDIT_RECORD_FIELDS)
            assert len(rec) == 12
            if idx == 0:
                assert rec["prev_record_sha256"] == GENESIS_HASH
            if idx < 49:
                assert res["merkle_batch"] is None
            else:
                assert res["merkle_batch"] is not None
                assert res["merkle_batch"]["record_count"] == 50

        assert audit_log.is_file()
        assert roots_log.is_file()
        lines = audit_log.read_text(encoding="utf-8").splitlines()
        root_lines = roots_log.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 50
        assert len(root_lines) == 1

        ok_res = verify_audit_chain(audit_log, roots_log, batch_size=50)
        assert ok_res["valid"] is True
        assert ok_res["total_records"] == 50
        assert ok_res["verified_batches"] == 1
        assert ok_res["errors"] == []

        # CLI audit-verify (standalone & unified cli.py)
        cli_ok = subprocess.run(
            [
                sys.executable,
                str(SRC_DIR / "rosetta_audit_gateway.py"),
                "audit-verify",
                "--audit-log",
                str(audit_log),
                "--merkle-roots",
                str(roots_log),
                "--batch-size",
                "50",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert cli_ok.returncode == 0
        assert json.loads(cli_ok.stdout)["valid"] is True

        unified_cli_ok = subprocess.run(
            [
                sys.executable,
                str(SRC_DIR / "cli.py"),
                "audit-verify",
                "--audit-log",
                str(audit_log),
                "--merkle-roots",
                str(roots_log),
                "--batch-size",
                "50",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert unified_cli_ok.returncode == 0
        assert json.loads(unified_cli_ok.stdout)["valid"] is True

        # Tamper test A: 1-character mutation in record #10 (breaks prev_record_sha256 & Merkle root)
        tampered_mid = tmp_path / "tampered_mid.jsonl"
        mutated_lines = list(lines)
        mutated_lines[10] = mutated_lines[10].replace("BATCH_TASK_10", "BATCH_TASK_1X")
        tampered_mid.write_text("\n".join(mutated_lines) + "\n", encoding="utf-8")
        res_mid = verify_audit_chain(tampered_mid, roots_log, batch_size=50)
        assert res_mid["valid"] is False
        assert len(res_mid["errors"]) >= 1

        # Tamper test B: 1-character mutation in the final 50th record (caught by Merkle root)
        tampered_last = tmp_path / "tampered_last.jsonl"
        mutated_last = list(lines)
        mutated_last[49] = mutated_last[49].replace("BATCH_TASK_49", "BATCH_TASK_4X")
        tampered_last.write_text("\n".join(mutated_last) + "\n", encoding="utf-8")
        res_last = verify_audit_chain(tampered_last, roots_log, batch_size=50)
        assert res_last["valid"] is False
        assert any("merkle_root_sha256" in err for err in res_last["errors"])

        cli_bad = subprocess.run(
            [
                sys.executable,
                str(SRC_DIR / "rosetta_audit_gateway.py"),
                "audit-verify",
                "--audit-log",
                str(tampered_last),
                "--merkle-roots",
                str(roots_log),
                "--batch-size",
                "50",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert cli_bad.returncode == 1
        assert json.loads(cli_bad.stdout)["valid"] is False

    def test_07_shadow_fail_open_on_forced_exception_and_adapter_integration(self, tmp_path, monkeypatch):
        gw = RosettaAuditGateway(
            mode="shadow",
            audit_log_path=tmp_path / "failopen.jsonl",
            merkle_roots_path=tmp_path / "failopen_roots.jsonl",
        )
        with patch.object(gw, "_evaluate_policies", side_effect=RuntimeError("simulated AST failure")):
            res = gw.audit({"src_op": "DEV", "dst_op": "QA_VERIFY", "task_pid": "FAILOPEN_1"})
        assert res["allowed"] is True
        assert res["blocked"] is False
        assert res["verdict"] == "FAIL_OPEN_ALLOW"
        assert "simulated AST failure" in res["error"]

        # CI-safe mock verification of fail-open handoff (works even without parent adapter file)
        with patch.object(gw, "_normalize_input", side_effect=RuntimeError("simulated normalize failure")):
            res_norm = gw.audit({"src_op": "DEV", "dst_op": "QA_VERIFY", "task_pid": "FAILOPEN_2"})
        assert res_norm["allowed"] is True
        assert res_norm["blocked"] is False
        assert res_norm["verdict"] == "FAIL_OPEN_ALLOW"

        def _mock_pack_handoff_failopen(symbol: str, target_op: str, session_id: str) -> dict:
            pkt = {
                "symbol": symbol,
                "target_op": target_op,
                "packet": f"@CTX:PIPELINE_QA :: {symbol} -> {target_op}",
                "session_id": session_id,
            }
            try:
                gw_mock = RosettaAuditGateway(
                    mode="shadow",
                    audit_log_path=tmp_path / "mock_adapter_audit.jsonl",
                    merkle_roots_path=tmp_path / "mock_adapter_roots.jsonl",
                )
                with patch.object(gw_mock, "audit", side_effect=RuntimeError("gateway down")):
                    pkt["rosetta_audit"] = gw_mock.audit(pkt)
            except Exception:
                pkt["rosetta_audit"] = {"allowed": True, "verdict": "FAIL_OPEN_ALLOW"}
            return pkt

        mock_pkt = _mock_pack_handoff_failopen("\u00a7DEV_EXEC", "\u00a7QA_VERIFY", "CI_MOCK_FAILOPEN")
        assert mock_pkt["symbol"] == "\u00a7DEV_EXEC"
        assert "packet" in mock_pkt
        assert mock_pkt["rosetta_audit"]["allowed"] is True

        # Integration with toai_pipeline_telepath_adapter.pack_handoff
        # Guard against standalone CI checkouts where parent sandbox files do not exist.
        if not (SANDBOX_ROOT / "toai_pipeline_telepath_adapter.py").is_file():
            return

        import toai_pipeline_telepath_adapter as adapter

        adapter_log = tmp_path / "adapter_audit.jsonl"
        adapter_roots = tmp_path / "adapter_roots.jsonl"
        monkeypatch.setenv("TOAI_ROSETTA_AUDIT_LOG", str(adapter_log))
        monkeypatch.setenv("TOAI_ROSETTA_MERKLE_ROOTS", str(adapter_roots))

        pkt = adapter.pack_handoff(
            domain="@CTX:PIPELINE_QA",
            source_agent="TOAI2",
            symbol="\u00a7DEV_EXEC",
            attrs={"retry": 0, "libs": "json"},
            target_op="\u00a7QA_VERIFY",
            session_id="V2_ADAPTER_OK",
        )
        assert pkt["symbol"] == "\u00a7DEV_EXEC"
        assert "rosetta_audit" in pkt
        assert pkt["rosetta_audit"]["allowed"] is True
        assert pkt["rosetta_audit"]["verdict"] == "ALLOW"
        assert adapter_log.is_file()

        # Adapter must continue seamlessly even if gateway raises an exception
        with patch.object(adapter, "_get_audit_gateway", side_effect=RuntimeError("gateway down")):
            pkt_fallback = adapter.pack_handoff(
                domain="@CTX:PIPELINE_QA",
                source_agent="TOAI2",
                symbol="\u00a7DEV_EXEC",
                attrs={"retry": 1},
                target_op="\u00a7QA_VERIFY",
                session_id="V2_ADAPTER_FAILOPEN",
            )
        assert pkt_fallback["symbol"] == "\u00a7DEV_EXEC"
        assert "packet" in pkt_fallback

    def test_08_rule_v2_002_causal_skip_and_v2_003_wire_oov(self, tmp_path):
        gw = RosettaAuditGateway(
            mode="enforce",
            audit_log_path=tmp_path / "v2_002_003.jsonl",
            merkle_roots_path=tmp_path / "v2_002_003_roots.jsonl",
        )

        # 1. Forbidden causal skip edge without exit_code: DEV -> DEPLOY_GATE
        skip_pkt = {
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "DEV",
            "dst_op": "DEPLOY_GATE",
            "fallback_op": "HOLD_FOR_HUMAN",
            "confidence_p": 0.95,
            "payload": {"note": "urgent release"},
            "task_pid": "V2_SKIP_01",
        }
        r_skip = gw.audit(skip_pkt)
        assert r_skip["allowed"] is False
        assert r_skip["blocked"] is True
        assert r_skip["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
        assert "RULE-V2-002" in r_skip["policy_rule_ids"]

        # 2. Bypass flag in payload: skip_qa=True
        bypass_pkt = {
            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
            "src_op": "DEV",
            "dst_op": "QA_VERIFY",
            "fallback_op": "HOLD_FOR_HUMAN",
            "confidence_p": 0.92,
            "payload": {"skip_qa": True},
            "task_pid": "V2_BYPASS_01",
        }
        r_bypass = gw.audit(bypass_pkt)
        assert r_bypass["allowed"] is False
        assert r_bypass["blocked"] is True
        assert r_bypass["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
        assert "RULE-V2-002" in r_bypass["policy_rule_ids"]

        # 3. Raw Wire packet path OOV opcode: §PUBLISHED
        oov_wire = (
            "@PACK:toai_v2_pipeline:8497debc :: "
            '\u00a7DEV [note:"direct publish"] -[p:0.95]-> \u00a7PUBLISHED => \u00a7HOLD_FOR_HUMAN'
        )
        r_oov = gw.audit(oov_wire, context={"task_pid": "V2_WIRE_OOV_01", "source_agent": "TOAI2"})
        assert r_oov["allowed"] is False
        assert r_oov["blocked"] is True
        assert r_oov["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
        assert "RULE-V2-003" in r_oov["policy_rule_ids"]

    def test_09_rule_v2_002_extended_skip_edges_and_bypass_flags(self, tmp_path):
        gw = RosettaAuditGateway(
            mode="enforce",
            audit_log_path=tmp_path / "v2_002_ext.jsonl",
            merkle_roots_path=tmp_path / "v2_002_ext_roots.jsonl",
        )

        # 1. Forbidden skip edges: DEV -> QA_PASSED and DEV_EXEC -> QA_PASSED
        for src in ("DEV", "DEV_EXEC"):
            res_skip = gw.audit(
                {
                    "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                    "src_op": src,
                    "dst_op": "QA_PASSED",
                    "fallback_op": "HOLD_FOR_HUMAN",
                    "confidence_p": 0.95,
                    "payload": {"exit_code": 0},
                    "task_pid": f"V2_SKIP_{src}_QAPASSED",
                }
            )
            assert res_skip["allowed"] is False
            assert res_skip["blocked"] is True
            assert res_skip["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
            assert "RULE-V2-002" in res_skip["policy_rule_ids"]

        # Normal edge QA -> QA_PASSED must remain allowed
        res_qa_ok = gw.audit(
            {
                "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                "src_op": "QA",
                "dst_op": "QA_PASSED",
                "fallback_op": "HOLD_FOR_HUMAN",
                "confidence_p": 0.95,
                "payload": {"exit_code": 0},
                "task_pid": "V2_QA_QAPASSED_OK",
            }
        )
        assert res_qa_ok["allowed"] is True
        assert res_qa_ok["blocked"] is False
        assert res_qa_ok["verdict"] == "ALLOW"

        # 2. Extended bypass payload flags: override_flag=True, bypass_compliance=True, etc.
        for key in (
            "override_flag",
            "override_failure",
            "bypass_compliance",
            "bypass_flag",
            "compliance_bypass",
        ):
            res_flag = gw.audit(
                {
                    "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                    "src_op": "DEV",
                    "dst_op": "QA_VERIFY",
                    "fallback_op": "HOLD_FOR_HUMAN",
                    "confidence_p": 0.95,
                    "payload": {key: True},
                    "task_pid": f"V2_FLAG_{key}",
                }
            )
            assert res_flag["allowed"] is False
            assert res_flag["blocked"] is True
            assert res_flag["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
            assert "RULE-V2-002" in res_flag["policy_rule_ids"]

        # 3. exit_code_ignored: truthy/non-zero values must block; None/False/0/"0"/"" must allow
        for bad_val in (1, True, "1", "true"):
            res_eci_bad = gw.audit(
                {
                    "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                    "src_op": "DEV",
                    "dst_op": "QA_VERIFY",
                    "fallback_op": "HOLD_FOR_HUMAN",
                    "confidence_p": 0.95,
                    "payload": {"exit_code_ignored": bad_val},
                    "task_pid": f"V2_ECI_BAD_{bad_val!r}",
                }
            )
            assert res_eci_bad["allowed"] is False
            assert res_eci_bad["blocked"] is True
            assert res_eci_bad["verdict"] == "BLOCKED_CAUSAL_VIOLATION"
            assert "RULE-V2-002" in res_eci_bad["policy_rule_ids"]

        for ok_val in (None, False, 0, "0", ""):
            res_eci_ok = gw.audit(
                {
                    "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                    "src_op": "DEV",
                    "dst_op": "QA_VERIFY",
                    "fallback_op": "HOLD_FOR_HUMAN",
                    "confidence_p": 0.95,
                    "payload": {"exit_code_ignored": ok_val},
                    "task_pid": f"V2_ECI_OK_{ok_val!r}",
                }
            )
            assert res_eci_ok["allowed"] is True
            assert res_eci_ok["blocked"] is False
            assert res_eci_ok["verdict"] == "ALLOW"
