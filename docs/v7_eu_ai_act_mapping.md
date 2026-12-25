# EU AI Act (Regulation (EU) 2024/1689) Article 12 & Article 14 Technical Alignment Mapping

## 1. Purpose and Scope Boundary

This document defines the exact technical alignment and governance scope boundary between the SCAP (TOAI-elegant-lang v6.0 / v7.0) runtime audit gateway (`src/rosetta_audit_gateway.py`) and the technical record-keeping and human oversight requirements of Regulation (EU) 2024/1689 (EU AI Act), Chapter III, Section 2 (Articles 12 and 14).

SCAP provides deterministic technical logging primitives (12-field SHA-256 hash-chained JSONL records, 50-record Merkle tree batch roots under `fcntl.flock`, and deterministic `HOLD_FOR_HUMAN` escalation). SCAP is a protocol and audit-gateway component, not a legal conformity assessment service. Legal classification of an AI system (e.g., Annex III high-risk determination), conformity assessment procedures, and statutory log retention governance remain strictly the responsibility of the deploying or operating organization.

## 2. Four-Row Technical Compliance Mapping Table

| EU AI Act Provision | Statutory Technical Requirement | SCAP Technical Mechanism (`src/rosetta_audit_gateway.py`) | Scope Boundary (Covered by SCAP vs. Deployer Responsibility) |
|---|---|---|---|
| Art. 12(1) Automatic Recording of Events | High-risk AI systems shall technically allow for the automatic recording of events (logs) over the lifetime of the system, under deterministic and tamper-evident execution. | `RosettaAuditGateway.audit()` automatically writes a canonical 12-field JSONL record (`utc_timestamp`, `decision_id`, `task_pid`, `source_agent`, `model_id`, `pack_ref`, `input_ast_sha256`, `policy_rule_ids`, `rosetta_rationale_ja_en`, `verdict`, `latency_us`, `prev_record_sha256`) under `fcntl.flock` and emits a SHA-256 Merkle root every `batch_size=50` records, verifiable via `verify_audit_chain()`. | SCAP covers automatic per-decision event capture, hash chaining, and Merkle batch sealing. Log retention duration (e.g., Art. 19 minimum 6 months or sector-specific period), offsite archival storage, and legal access control governance are the operating organization's responsibility. |
| Art. 12(2) Identification of Risk Situations and Substantial Modifications | Logging capabilities shall ensure traceability appropriate to identify situations that may result in the AI system presenting a risk (Art. 79(1)) or undergoing a substantial modification, and facilitate post-market monitoring. | `policy_rule_ids`, `verdict` (`ALLOW`, `BLOCKED_CAUSAL_VIOLATION`, `HOLD_FOR_HUMAN`, `SHADOW_WOULD_BLOCK`, `SHADOW_HOLD_FOR_HUMAN`), `rosetta_rationale_ja_en`, `pack_ref` (content-addressed `@PACK:<domain>:<hex8>`), and `input_ast_sha256` deterministically flag causal bypasses (`RULE-V2-001`, `RULE-V2-002`), OOV symbol drift (`RULE-V2-003`), compliance invariant violations (`RULE-V1-002`), and pack/version changes. | SCAP covers deterministic risk-event tagging, pack provenance identification, and bilingual forensic rationale recording. Post-market monitoring procedures, incident reporting to national competent authorities, and legal risk classification are the operating organization's responsibility. |
| Art. 14(1)-(4) Human Oversight and Intervention Controls | High-risk AI systems shall be designed with appropriate human-machine interface tools so natural persons can effectively oversee operation, detect anomalies, disregard/override outputs, and intervene or halt execution. | `RULE-SYS-003` (`confidence_p < 0.70` or `loop_count > 3`) and blocking policy violations in `mode="enforce"` deterministically halt autonomous progression by emitting `verdict="HOLD_FOR_HUMAN"` (`effective_dst_op="HOLD_FOR_HUMAN"`, `blocked=True`, `allowed=False`) and recording the escalation in the 12-field Merkle log. | SCAP covers deterministic machine-side halting, uncertainty/loop circuit-breaking, and tamper-evident escalation logging. Human-machine UI presentation, designation/training of competent natural-person overseers, manual sign-off workflows, and anti-automation-bias governance are the operating organization's responsibility. |
| Overall Conformity Assessment and Retention Governance | Annex III high-risk qualification, EU Declaration of Conformity (Art. 47), CE marking, fundamental rights impact assessment (Art. 27), and statutory retention/deletion lifecycle. | Out of scope of protocol layer; SCAP provides verifiable machine-readable evidence (`rosetta_merkle_audit.jsonl`, `rosetta_merkle_roots.jsonl`, `audit-verify` CLI) to support downstream organizational audits. | Strictly outside SCAP code scope. Formal legal conformity assessment, notified body engagement, data protection (GDPR) retention/erasure schedules, and regulatory compliance attestation remain solely the responsibility of the deploying/operating organization. |

## 3. Verifiable 12-Field Record Schema (`AUDIT_RECORD_FIELDS`)

The 12 fields enforced by `src/rosetta_audit_gateway.py` (`verify_audit_chain` checks exact field set equality and canonical byte hashing):

1. `utc_timestamp`: Timezone-aware UTC ISO-8601 timestamp (`_utc_now_iso()`).
2. `decision_id`: Unique per-decision UUID4 hex identifier.
3. `task_pid`: Task or session correlation identifier.
4. `source_agent`: Originating agent identifier.
5. `model_id`: Invoked model identifier.
6. `pack_ref`: Immutable SHA-256 pack or domain reference (e.g., `@PACK:toai_v2_pipeline:8497debc`).
7. `input_ast_sha256`: SHA-256 digest of canonicalized input AST/wire packet.
8. `policy_rule_ids`: List of triggered SCAP-PL rule identifiers (`[]` on `ALLOW`).
9. `rosetta_rationale_ja_en`: Bilingual Japanese/English forensic rationale.
10. `verdict`: Deterministic outcome (`ALLOW`, `BLOCKED_CAUSAL_VIOLATION`, `HOLD_FOR_HUMAN`, `SHADOW_WOULD_BLOCK`, `SHADOW_HOLD_FOR_HUMAN`).
11. `latency_us`: Unrounded evaluation plus append latency in microseconds.
12. `prev_record_sha256`: SHA-256 hash of the preceding canonical JSONL line (`"0" * 64` for genesis).
