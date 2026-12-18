# A2A Profile Extension Specification: Rosetta Semantic Wire (v1)

Status: AAIF Draft Specification
Extension URN: `urn:toai:ext:rosetta-semantic:v1`
Protocol Alignment: A2A v1.0 / TOAI-elegant-lang v6.0 (SCAP)

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in RFC 2119.

## 1. Overview & Non-Destructive Binding Policy

This document specifies the Rosetta Semantic Wire Profile Extension for Agent2Agent (A2A) Protocol v1.0. It defines deterministic semantic message framing, lexicon-bound constrained decoding metadata, and zero-millisecond causal audit envelopes.

- Implementations MUST NOT modify, extend, or break the core `a2a.proto` message definitions, task lifecycle states, or standard Part schemas.
- All extension declarations and runtime metadata MUST reside strictly within existing A2A extension points: Agent Card `capabilities.extensions`, transport header `A2A-Extensions`, `Part.mediaType`, and `Part.metadata`.
- Producers SHOULD resolve the extension identifier dynamically via environment configuration (`TOAI_A2A_EXTENSION_URI`) or runtime arguments, falling back to `urn:toai:ext:rosetta-semantic:v1`.

## 2. Agent Card Declaration & Header Negotiation

### 2.1 Agent Card Declaration

An A2A server supporting this profile MUST declare an entry inside `capabilities.extensions` in its Agent Card:

```json
{
  "uri": "urn:toai:ext:rosetta-semantic:v1",
  "description": "TOAI-elegant-lang v6.0 SCAP deterministic semantic wire and 0ms Rosetta audit profile.",
  "required": false,
  "params": {
    "protocolVersion": "6.0",
    "mediaType": "application/vnd.toai.telepath+risc",
    "packId": "@PACK:<domain>:<sha256_prefix8>",
    "auditStandard": "EU-AI-ACT-ART12",
    "constrainedDecoding": ["GBNF", "JSON_SCHEMA_2020_12"]
  }
}
```

- `uri` MUST match the active extension URN or configured URI.
- `params.packId` MUST begin with `@PACK:` and identify the immutable Domain-128 lexicon pack.
- `required` MAY be `true` when the agent rejects non-profile payloads; otherwise it SHOULD be `false` to preserve fallback interoperability.

### 2.2 A2A-Extensions Header Negotiation

Clients opting into this profile MUST transmit the `A2A-Extensions` HTTP header containing the target extension URI.

- Header name matching MUST be case-insensitive (e.g., `A2A-Extensions` and `a2a-extensions` MUST be treated identically).
- Multiple extensions MAY be specified as a comma-separated list. Parsers MUST trim surrounding whitespace around each token before matching the extension URI.
- If the target URI is absent and `required` is `false`, the server SHOULD fall back to standard A2A text/data processing.

## 3. Part Wire Format

Telepath v6.0 semantic payloads MUST be carried inside standard A2A v1.0 `Part` objects (`specification/a2a.proto`: `oneof content { string text = 1; bytes raw = 2; string url = 3; google.protobuf.Value data = 4; }`) without altering `a2a.proto`.

### 3.1 Canonical Demotic Wire Text Form

- A2A v1.0 producers MUST NOT include the legacy v0.3.x `"kind"` discriminator field in emitted `Part` objects.
- `text` MUST carry the non-empty Demotic Wire string encoded using the 256-slot RISC codebook: Base-128 core primitives (`0x00`-`0x7F`) combined with an Immutable Domain-128 pack (`0x80`-`0xFF`), and MUST be the sole `oneof content` member present.
- `mediaType` MUST be `"application/vnd.toai.telepath+risc"`.
- `metadata` MUST contain an object keyed by the active extension URI, including at minimum:
  - `packId`: Immutable Domain-128 identifier starting with `@PACK:` (e.g., `@PACK:toai_v2_pipeline:8497debc`).
  - `wireFormat`: `"demotic-risc-v6"`.
  - `rosettaAudit` (OPTIONAL): Audit record object when Rosetta 0ms inspection is attached.

```json
{
  "text": "@PACK:toai_v2_pipeline:8497debc :: §S01 [k:\"v\"] -[p:0.95]-> §D01",
  "mediaType": "application/vnd.toai.telepath+risc",
  "metadata": {
    "urn:toai:ext:rosetta-semantic:v1": {
      "packId": "@PACK:toai_v2_pipeline:8497debc",
      "wireFormat": "demotic-risc-v6",
      "rosettaAudit": {
        "decision": "ALLOW",
        "merkle_root": "sha256:..."
      }
    }
  }
}
```

### 3.2 Structured AST JSON Form

- Producers MAY transport structured AST JSON directly via the `oneof content` member `data` (`google.protobuf.Value` object) paired with `"mediaType": "application/vnd.toai.telepath.ast+json"` and `"wireFormat": "ast-json-v6"`, and MUST NOT include `"kind"`.

### 3.3 Legacy A2A v0.3 Backward Compatibility Policy

- A2A v1.0 implementations MUST NOT emit `"kind"` on output.
- Receivers MAY accept legacy A2A v0.3 payloads of the form `{"kind": "text", "text": ...}` (paired with `mediaType: "application/vnd.toai.telepath+risc"` and valid extension metadata) strictly when operating in backward-compatible v0.3 ingress mode, and MUST reject mismatched `kind`/content pairs (e.g., `"kind": "data"` carrying `"text"`), unsupported `mediaType`, or missing `packId` metadata.

## 4. Deterministic 0ms Rosetta Audit Profile

To satisfy deterministic governance and EU AI Act Article 12 record-keeping requirements without LLM round-trips:

- Gateways SHOULD evaluate LL(1) AST transitions in sub-millisecond CPU time (`latency_us` recorded as unrounded raw microseconds).
- Each JSONL record in `rosetta_merkle_audit.jsonl` MUST emit the 12 canonical EU AI Act Art. 12 fields defined in `AUDIT_RECORD_FIELDS`: `utc_timestamp`, `decision_id`, `task_pid`, `source_agent`, `model_id`, `pack_ref`, `input_ast_sha256`, `policy_rule_ids`, `rosetta_rationale_ja_en`, `verdict`, `latency_us`, and `prev_record_sha256`.
- Audit entries MUST form a tamper-evident SHA-256 hash chain where the SHA-256 digest of each canonical JSONL record (`record_sha256`) becomes the next record's `prev_record_sha256` (genesis `"0" * 64`).
- Batches (RECOMMENDED: 50 entries) MUST compute and persist a SHA-256 Merkle Root entry in `rosetta_merkle_roots.jsonl` with canonical fields: `utc_timestamp`, `batch_index`, `start_seq`, `end_seq`, `record_count`, `batch_size`, `first_record_sha256`, `last_record_sha256`, `merkle_root_sha256`, and `prev_merkle_root_sha256`.
- In `shadow` mode, exception paths MUST fail-open to avoid disrupting live multi-agent pipelines. In `enforce` mode, policy violations MUST be blocked or redirected to `fallback_op` / `HOLD_FOR_HUMAN`.

## 5. Conformance TCK Checklist

An implementation conforms to `urn:toai:ext:rosetta-semantic:v1` if and only if all of the following checks pass:

- [ ] Non-Destructive Binding: `a2a.proto` core schema remains unmodified; all profile data lives in `capabilities.extensions`, `A2A-Extensions`, `Part.mediaType`, and `Part.metadata`.
- [ ] Agent Card Declaration: `build_agent_card_extension` emits valid `uri`, `required`, and `params` with `@PACK:` prefix validation.
- [ ] Header Negotiation: `negotiate_a2a_extension` matches case-insensitive `A2A-Extensions` headers with single or comma-separated multiple URIs.
- [ ] Lossless Part Round-Trip: `wrap_telepath_part` and `unwrap_telepath_part` preserve `demotic_wire`, `pack_id`, and `rosetta_audit` losslessly.
- [ ] Strict Rejection: Parts with invalid `mediaType` or missing extension metadata raise explicit validation errors.
- [ ] Audit Chain Integrity: 12-field JSONL records and SHA-256 Merkle Roots pass `verify_audit_chain` without tamper errors.
