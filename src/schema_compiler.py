"""
TOAI-elegant-lang Schema-to-RISC Diet Compiler (v5.5)
=====================================================
Eliminates "MCP Tool Context Bloat" (where connecting 5-10 MCP servers consumes
10,000-30,000+ prompt tokens per turn just to repeat JSON Schema `tools/list` definitions)
and generalizes TOAI-elegant-lang beyond fixed vocabularies to arbitrary enterprise APIs.

Supported input formats (zero external dependencies):
  1. Model Context Protocol `tools/list` JSON (`{"tools": [{"name": ..., "inputSchema": ...}]}` or list)
  2. OpenAI / LiteLLM Function-Calling Tools (`[{"type": "function", "function": {...}}]`)
  3. OpenAPI 3.x Specification (`{"paths": {"/items": {"post": {"operationId": ...}}}}`)

Outputs:
  - A canonical `CoreLexicon`-compatible dictionary (`<= 256` orthogonal 3-BPE-token wire IDs,
    `§M00`-`§M99`, `§N00`-`§N99`, `§P00`-`§P55`) directly usable by `ElegantCodec`,
    `AsymmetricAdaptiveBridge`, `parse_telepath_ast`, and `AttestationSession`.
  - Compact 1-line RISC Routing Index + On-Demand JIT Tool Micro-Schemas.
  - Lossless bidirectional `encode_tool_call()` <-> `decode_tool_call()` converters.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

SRC_DIR = Path(__file__).parent.resolve()
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from codec import ElegantCodec, count_bpe_tokens  # noqa: E402
from parser import validate_telepath_packet  # noqa: E402

# 256 strictly 3-BPE-token wire slots (`§` + Single Uppercase Letter + 2 ASCII Digits)
# Verified atomic 2-digit BPE merges across o200k_base, cl100k_base, and SentencePiece.
_SLOT_PREFIXES = ("M", "N", "P")  # M00..M99 (100) + N00..N99 (100) + P00..P55 (56) = 256 slots

_JSON_TYPE_SHORT = {
    "string": "str",
    "integer": "int",
    "number": "float",
    "boolean": "bool",
    "array": "list",
    "object": "dict",
    "null": "null",
}


def _allocate_256_wire_id(slot_index: int) -> str:
    if not (0 <= slot_index < 256):
        raise ValueError(f"Strict 8-bit RISC bound exceeded: slot_index {slot_index} not in [0, 255]")
    prefix = _SLOT_PREFIXES[slot_index // 100]
    two_digit = slot_index % 100
    return f"§{prefix}{two_digit:02d}"


def _to_canonical_sacred_symbol(raw_name: str, namespace: str = "MCP") -> str:
    ns = re.sub(r"[^A-Za-z0-9]+", "_", (namespace or "MCP").strip()).strip("_").upper() or "MCP"
    # Split camelCase / PascalCase and non-alphanumeric separators
    s1 = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", raw_name.strip())
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", s1).strip("_").upper()
    if not cleaned:
        cleaned = "UNNAMED_OP"
    if cleaned.startswith(f"{ns}_"):
        return f"§{cleaned}"
    return f"§{ns}_{cleaned}"


def _summarize_first_clause(text: str, max_len: int = 72) -> str:
    if not text:
        return "Compiled tool operation"
    one_line = re.sub(r"\s+", " ", str(text)).strip()
    first = one_line.split(". ")[0].rstrip(".")
    if len(first) > max_len:
        return first[: max_len - 3].rstrip() + "..."
    return first


def _extract_compact_param_spec(schema_obj: Optional[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], str]:
    """Extract parameter names, compact types, required flags, and enum constraints."""
    if not isinstance(schema_obj, dict):
        return [], "()"
    props = schema_obj.get("properties")
    if not isinstance(props, dict) or not props:
        return [], "()"

    required_set = set(schema_obj.get("required") or [])
    params: List[Dict[str, Any]] = []
    sig_parts: List[str] = []

    for pname, pdef in props.items():
        pdef = pdef if isinstance(pdef, dict) else {}
        raw_t = pdef.get("type", "any")
        if isinstance(raw_t, list):
            non_null = [t for t in raw_t if t != "null"]
            base_t = non_null[0] if non_null else "null"
            nullable = "null" in raw_t
        else:
            base_t = str(raw_t)
            nullable = False

        short_t = _JSON_TYPE_SHORT.get(base_t, base_t)
        if base_t == "array" and isinstance(pdef.get("items"), dict):
            item_t = _JSON_TYPE_SHORT.get(str(pdef["items"].get("type", "any")), "any")
            short_t = f"list<{item_t}>"
        if nullable:
            short_t = f"{short_t}|null"

        is_req = pname in required_set
        enum_vals = pdef.get("enum") if isinstance(pdef.get("enum"), list) else None
        param_meta: Dict[str, Any] = {
            "name": pname,
            "type": short_t,
            "required": is_req,
        }
        if enum_vals:
            param_meta["enum"] = enum_vals[:8]
        if "default" in pdef:
            param_meta["default"] = pdef["default"]
        params.append(param_meta)

        opt_mark = "" if is_req else "?"
        sig_parts.append(f"{pname}{opt_mark}:{short_t}")

    return params, f"({', '.join(sig_parts)})"


def normalize_input_schemas(raw_doc: Union[Dict[str, Any], List[Any]]) -> List[Dict[str, Any]]:
    """Normalize MCP tools/list, OpenAI function tools, or OpenAPI 3.x into canonical tool descriptors."""
    normalized: List[Dict[str, Any]] = []

    # Case 1: OpenAPI 3.x specification
    if isinstance(raw_doc, dict) and isinstance(raw_doc.get("paths"), dict):
        http_methods = ("get", "post", "put", "patch", "delete")
        for path_str, path_item in raw_doc["paths"].items():
            if not isinstance(path_item, dict):
                continue
            for method in http_methods:
                op_obj = path_item.get(method)
                if not isinstance(op_obj, dict):
                    continue
                op_id = op_obj.get("operationId") or f"{method}_{path_str}"
                desc = op_obj.get("summary") or op_obj.get("description") or f"{method.upper()} {path_str}"

                merged_props: Dict[str, Any] = {}
                merged_req: List[str] = []
                for p in op_obj.get("parameters") or []:
                    if isinstance(p, dict) and p.get("name"):
                        merged_props[p["name"]] = p.get("schema") or {"type": "string"}
                        if p.get("required"):
                            merged_req.append(p["name"])

                req_body = op_obj.get("requestBody")
                if isinstance(req_body, dict):
                    content = req_body.get("content") or {}
                    json_media = content.get("application/json") or {}
                    body_schema = json_media.get("schema") or {}
                    if isinstance(body_schema.get("properties"), dict):
                        merged_props.update(body_schema["properties"])
                        merged_req.extend(body_schema.get("required") or [])

                normalized.append(
                    {
                        "original_name": str(op_id),
                        "description": str(desc),
                        "input_schema": {
                            "type": "object",
                            "properties": merged_props,
                            "required": sorted(set(merged_req)),
                        },
                        "source_format": "openapi_v3",
                    }
                )
        return normalized

    # Extract list of tool objects
    if isinstance(raw_doc, dict):
        if isinstance(raw_doc.get("result"), dict) and isinstance(raw_doc["result"].get("tools"), list):
            items = raw_doc["result"]["tools"]
        elif isinstance(raw_doc.get("tools"), list):
            items = raw_doc["tools"]
        else:
            raise ValueError("Unsupported dict schema: expected 'tools' array (MCP) or 'paths' object (OpenAPI)")
    elif isinstance(raw_doc, list):
        items = raw_doc
    else:
        raise ValueError("Schema document must be a JSON object or array")

    for entry in items:
        if not isinstance(entry, dict):
            continue
        # Case 2: OpenAI Function Tool (`{"type": "function", "function": {...}}`)
        if entry.get("type") == "function" and isinstance(entry.get("function"), dict):
            fn = entry["function"]
            normalized.append(
                {
                    "original_name": str(fn.get("name") or "unnamed_function"),
                    "description": str(fn.get("description") or ""),
                    "input_schema": fn.get("parameters") or {"type": "object", "properties": {}},
                    "source_format": "openai_function",
                }
            )
        # Case 3: MCP `tools/list` entry (`{"name": ..., "description": ..., "inputSchema": {...}}`)
        elif entry.get("name"):
            normalized.append(
                {
                    "original_name": str(entry["name"]),
                    "description": str(entry.get("description") or ""),
                    "input_schema": entry.get("inputSchema")
                    or entry.get("input_schema")
                    or entry.get("parameters")
                    or {"type": "object", "properties": {}},
                    "source_format": "mcp_tool",
                }
            )

    return normalized


class TelepathSchemaCompiler:
    """Deterministic compiler mapping arbitrary MCP/OpenAPI tool suites into 256-slot RISC lexicons."""

    def __init__(self, compiled_lexicon: Dict[str, Any]):
        self.compiled_lexicon = compiled_lexicon
        self.codec = ElegantCodec.__new__(ElegantCodec)
        self.codec.lexicon_path = Path("<compiled_in_memory>")
        self.codec.macro_path = Path("<none>")
        self.codec.verbose_to_compact = {}
        self.codec.compact_to_verbose = {}
        self.codec.definitions = {}
        self.codec.macros = {}
        self.codec.archived_macros = {}
        self.codec.all_macros = {}
        self.codec.macro_name_to_id = {}

        self.tool_to_sacred: Dict[str, str] = {}
        self.sacred_to_tool: Dict[str, str] = {}
        self.wire_to_tool: Dict[str, str] = {}

        for sacred_sym, item in (compiled_lexicon.get("lexicon") or {}).items():
            cid = item["compact_id"]
            self.codec.verbose_to_compact[sacred_sym] = cid
            self.codec.compact_to_verbose[cid] = sacred_sym
            self.codec.definitions[sacred_sym] = item
            orig = item.get("original_tool_name", sacred_sym)
            self.tool_to_sacred[orig] = sacred_sym
            self.sacred_to_tool[sacred_sym] = orig
            self.wire_to_tool[cid] = orig

    @classmethod
    def compile(
        cls,
        raw_doc: Union[Dict[str, Any], List[Any]],
        namespace: str = "MCP",
        max_slots: int = 256,
        deterministic_sort: bool = True,
    ) -> "TelepathSchemaCompiler":
        if not (1 <= max_slots <= 256):
            raise ValueError("max_slots must be between 1 and 256 to preserve 8-bit 3-BPE-token bounds")

        tools = normalize_input_schemas(raw_doc)
        if not tools:
            raise ValueError("No valid tool definitions found in input schema")
        if len(tools) > max_slots:
            raise ValueError(f"Tool count ({len(tools)}) exceeds max_slots ({max_slots}); shard by domain namespace")

        if deterministic_sort:
            tools = sorted(tools, key=lambda t: t["original_name"])

        lexicon_map: Dict[str, Dict[str, Any]] = {}
        used_sacred = set()

        for idx, t in enumerate(tools):
            wire_id = _allocate_256_wire_id(idx)
            base_sacred = _to_canonical_sacred_symbol(t["original_name"], namespace=namespace)
            sacred = base_sacred
            collision_seq = 2
            while sacred in used_sacred:
                sacred = f"{base_sacred}_{collision_seq}"
                collision_seq += 1
            used_sacred.add(sacred)

            params, sig_str = _extract_compact_param_spec(t["input_schema"])
            short_desc = _summarize_first_clause(t["description"], max_len=72)
            full_def = f"{short_desc} | args{sig_str}"

            lexicon_map[sacred] = {
                "compact_id": wire_id,
                "category": namespace.upper(),
                "definition": full_def,
                "japanese": full_def,
                "original_tool_name": t["original_name"],
                "signature": sig_str,
                "parameters": params,
                "aliases": [f"§{re.sub(r'[^A-Za-z0-9]+', '_', t['original_name']).strip('_').upper()}"],
            }

        canonical_blob = json.dumps(lexicon_map, sort_keys=True, ensure_ascii=True).encode("utf-8")
        fingerprint = hashlib.sha256(canonical_blob).hexdigest()[:8]

        compiled_doc = {
            "version": "5.5.0",
            "schema_compiler": "TOAI-elegant-lang RISC Diet Compiler v5.5",
            "namespace": namespace.upper(),
            "lexicon_fingerprint": fingerprint,
            "tool_count": len(lexicon_map),
            "lexicon": lexicon_map,
        }
        return cls(compiled_doc)

    @property
    def fingerprint(self) -> str:
        return str(self.compiled_lexicon.get("lexicon_fingerprint", "custom00"))

    def build_routing_index_header(self) -> str:
        """
        Compact Stage-1 system index listing all compiled tools in ~10-14 tokens/tool
        instead of ~180-350 tokens/tool of raw JSON Schema.
        """
        ns = self.compiled_lexicon.get("namespace", "MCP")
        lines = [f"// TELEPATH RISC TOOL INDEX (@VER:5.5 @LEX:{self.fingerprint} @NS:{ns})"]
        for sacred, item in self.compiled_lexicon["lexicon"].items():
            cid = item["compact_id"]
            orig = item["original_tool_name"]
            sig = item["signature"]
            summary = item["definition"].split(" | args")[0][:48]
            lines.append(f"{cid}={orig}{sig} // {summary}")
        return "\n".join(lines)

    def build_jit_tool_header(self, active_tools_or_wire: Union[str, List[str]]) -> str:
        """
        On-demand Stage-2 JIT Micro-Glossary emitting parameter details ONLY for the
        active subset of tools invoked or shortlisted in the current turn.
        """
        if isinstance(active_tools_or_wire, str):
            found_ids = re.findall(r"§[A-Za-z0-9_]+", active_tools_or_wire)
        else:
            found_ids = []
            for name in active_tools_or_wire:
                if name in self.tool_to_sacred:
                    sac = self.tool_to_sacred[name]
                    found_ids.append(self.codec.verbose_to_compact[sac])
                elif name in self.codec.compact_to_verbose:
                    found_ids.append(name)
                elif name in self.codec.verbose_to_compact:
                    found_ids.append(self.codec.verbose_to_compact[name])

        lines = [f"// TELEPATH JIT TOOL SCHEMA (@VER:5.5 @LEX:{self.fingerprint})"]
        seen = set()
        for tok in found_ids:
            cid = self.codec.verbose_to_compact.get(tok, tok)
            if cid in seen or cid not in self.codec.compact_to_verbose:
                continue
            seen.add(cid)
            sac = self.codec.compact_to_verbose[cid]
            item = self.codec.definitions[sac]
            enum_notes = []
            for p in item.get("parameters") or []:
                if p.get("enum"):
                    enum_notes.append(f"{p['name']} in {p['enum']}")
            enum_suffix = f" [{'; '.join(enum_notes)}]" if enum_notes else ""
            lines.append(f"{cid}:{item['original_tool_name']}{item['signature']}{enum_suffix}")
        return "\n".join(lines)

    def encode_tool_call(
        self,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        context: str = "MCP_CALL",
        next_tool: Optional[str] = None,
    ) -> str:
        """Encode a structured MCP/Function tool invocation into a lossless Demotic Wire packet."""
        if tool_name not in self.tool_to_sacred:
            raise KeyError(f"Tool '{tool_name}' is not present in compiled lexicon")
        sacred = self.tool_to_sacred[tool_name]
        cid = self.codec.verbose_to_compact[sacred]
        payload = f" {self.codec.format_payload(arguments)}" if arguments else ""
        pkt = f"@VER:5.5 @LEX:{self.fingerprint} @CTX:{context} :: {cid}{payload}"
        if next_tool:
            nxt_sac = self.tool_to_sacred[next_tool]
            nxt_cid = self.codec.verbose_to_compact[nxt_sac]
            pkt = f"{pkt} -> {nxt_cid}"
        return pkt

    def decode_tool_call(self, wire_packet: str) -> Dict[str, Any]:
        """Deterministically decode a Telepath wire packet back to an exact MCP `tools/call` dict."""
        ok, ast_obj = validate_telepath_packet(wire_packet.strip())
        if not ok or not isinstance(ast_obj, dict):
            raise ValueError(f"Invalid Telepath tool packet: {ast_obj}")

        headers = ast_obj.get("headers") or {}
        remote_lex = headers.get("LEX")
        if remote_lex and remote_lex != self.fingerprint:
            raise ValueError(f"Lexicon fingerprint mismatch: packet={remote_lex}, local={self.fingerprint}")

        body = ast_obj.get("body") or {}
        if body.get("type") in ("SymbolCall", "Primary"):
            primary_sym = body.get("primary_symbol", "")
            next_sym = None
        elif body.get("type") in ("BinaryOp", "CausalTransition"):
            primary_sym = (body.get("left") or {}).get("primary_symbol", "")
            next_sym = (body.get("right") or {}).get("primary_symbol")
        else:
            raise ValueError(f"Unsupported AST body node for tool call: {body.get('type')}")

        cid = self.codec.verbose_to_compact.get(primary_sym, primary_sym)
        if cid not in self.wire_to_tool:
            raise KeyError(f"Unknown compiled wire opcode: {primary_sym}")

        payloads = self.codec.extract_payloads(wire_packet)
        args = payloads[0] if payloads else {}
        out: Dict[str, Any] = {
            "name": self.wire_to_tool[cid],
            "arguments": args,
            "wire_opcode": cid,
            "lexicon_fingerprint": self.fingerprint,
        }
        if next_sym:
            nxt_cid = self.codec.verbose_to_compact.get(next_sym, next_sym)
            if nxt_cid in self.wire_to_tool:
                out["next_tool"] = self.wire_to_tool[nxt_cid]
        return out


def build_reference_enterprise_mcp_suite() -> Dict[str, Any]:
    """
    Construct a realistic 6-server, 36-tool enterprise MCP `tools/list` manifest
    (GitHub, Kubernetes, PostgreSQL, Slack, Stripe, Playwright) with standard JSON Schemas
    to benchmark real-world MCP Tool Context Bloat reduction.
    """
    server_specs = [
        ("github", [
            ("create_pull_request", "Create a new pull request in a GitHub repository with base/head branch, title, markdown description, reviewers, and draft state."),
            ("list_pull_requests", "List pull requests in a repository filtered by state, base branch, sort order, and pagination cursor."),
            ("merge_pull_request", "Merge an approved pull request using merge, squash, or rebase strategy with commit title validation."),
            ("create_issue_comment", "Post a markdown review or triage comment on an existing GitHub issue or pull request thread."),
            ("get_file_contents", "Retrieve raw or base64 file contents from a repository path at a specific commit SHA or branch ref."),
            ("trigger_workflow_dispatch", "Trigger a GitHub Actions workflow dispatch event on a target ref with typed key-value inputs."),
        ]),
        ("kubernetes", [
            ("list_namespaced_pods", "List pods inside a Kubernetes namespace filtered by label selector, field selector, and readiness status."),
            ("get_pod_logs", "Fetch container stdout/stderr logs from a target Kubernetes pod with tail line cap and since-seconds window."),
            ("rollout_restart_deployment", "Perform a graceful rolling restart of a Kubernetes Deployment in a target cluster namespace."),
            ("scale_deployment_replicas", "Update replica count for a Kubernetes Deployment with optional HPA min/max bound assertion."),
            ("apply_network_policy", "Apply or dry-run validate an ingress/egress NetworkPolicy manifest to isolate compromised workloads."),
            ("rollback_helm_release", "Roll back a Helm release in a target namespace to a verified historical revision number."),
        ]),
        ("postgres", [
            ("execute_readonly_query", "Execute a parameterized read-only SELECT SQL query with statement timeout and row limit enforcement."),
            ("inspect_table_schema", "Return column names, PostgreSQL data types, nullable constraints, and index definitions for a schema.table."),
            ("explain_query_plan", "Run EXPLAIN (FORMAT JSON) on a candidate SQL statement without mutating data to diagnose sequential scans."),
            ("list_active_locks", "Query pg_stat_activity and pg_locks to detect blocking transactions and long-running idle-in-transaction sessions."),
            ("create_logical_savepoint", "Create a named transaction savepoint prior to running a guarded migration step."),
            ("promote_read_replica", "Fence primary writer and promote a healthy PostgreSQL streaming replica during failover."),
        ]),
        ("slack", [
            ("post_channel_message", "Send a formatted Block Kit or markdown message to a Slack channel or incident thread ts."),
            ("update_incident_canvas", "Update an incident response Slack Canvas with current severity, commander, and mitigation timeline."),
            ("search_workspace_messages", "Search historical Slack messages across public channels with date range and author filters."),
            ("add_reaction_emoji", "Attach a status reaction emoji to a target Slack message timestamp in a channel."),
            ("create_incident_channel", "Create a dedicated Slack incident war-room channel and invite on-call responders."),
            ("list_oncall_usergroups", "List Slack usergroups and active member IDs for engineering escalation routing."),
        ]),
        ("stripe", [
            ("create_refund", "Issue a full or partial idempotent refund against a Stripe PaymentIntent or Charge ID."),
            ("retrieve_payment_intent", "Retrieve full status, capture metadata, and dispute flags for a Stripe PaymentIntent."),
            ("list_customer_invoices", "List invoices for a Stripe customer filtered by payment status, subscription ID, and created timestamp."),
            ("update_subscription_tier", "Switch an active Stripe subscription to a new price ID with proration behavior control."),
            ("cancel_radar_hold", "Approve or cancel a flagged high-risk payment hold in Stripe Radar fraud review queue."),
            ("create_billing_credit_note", "Issue a statutory credit note against a finalized invoice with line-item tax recalculation."),
        ]),
        ("playwright", [
            ("navigate_page", "Navigate headless browser tab to a target URL and wait until networkidle or domcontentloaded state."),
            ("click_accessible_role", "Click a visible DOM element located by ARIA accessible role, accessible name, and exact match flag."),
            ("fill_form_control", "Fill text into an input or textarea element matched by label or test-id selector after clearing."),
            ("capture_viewport_screenshot", "Capture a PNG screenshot of the current browser viewport or full scrollable page."),
            ("evaluate_accessibility_tree", "Dump a compact ARIA accessibility tree snapshot of interactive elements on the active page."),
            ("wait_for_network_response", "Wait for an HTTP API response matching a URL substring and status predicate within timeout_ms."),
        ]),
    ]

    tools: List[Dict[str, Any]] = []
    for srv, ops in server_specs:
        for op_name, desc in ops:
            full_name = f"{srv}__{op_name}"
            tools.append(
                {
                    "name": full_name,
                    "description": (
                        f"[{srv.upper()} Enterprise MCP Server] {desc} "
                        "Enforces strict tenant RBAC permissions, audit trace correlation, and structured error reporting."
                    ),
                    "inputSchema": {
                        "$schema": "https://json-schema.org/draft/2020-12/schema",
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "target_id": {
                                "type": "string",
                                "description": f"Primary resource identifier or target path for {full_name} (e.g. leading-zero ID \"00482\" or repo slug).",
                            },
                            "namespace": {
                                "type": "string",
                                "description": "Execution tenant, namespace, or environment scope for policy isolation.",
                                "enum": ["prod", "staging", "canary", "audit"],
                            },
                            "limit": {
                                "type": "integer",
                                "description": "Maximum items, lines, or timeout threshold applied to the operation.",
                                "default": 50,
                            },
                            "dry_run": {
                                "type": "boolean",
                                "description": "When true, validates permissions and schema side-effects without committing state mutations.",
                                "default": False,
                            },
                            "tags": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Optional correlation labels and audit compliance tags.",
                            },
                            "trace_reason": {
                                "type": ["string", "null"],
                                "description": "Optional human-auditable justification recorded in the immutable ledger.",
                            },
                        },
                        "required": ["target_id", "namespace"],
                    },
                }
            )
    return {"tools": tools}


def run_enterprise_mcp_bloat_benchmark(
    raw_doc: Optional[Union[Dict[str, Any], List[Any]]] = None,
    namespace: str = "MCP",
) -> Dict[str, Any]:
    """
    Measure exact BPE token savings when compiling a verbose MCP `tools/list` manifest
    into a Telepath 256-RISC Routing Index + 3-Tool Active JIT Micro-Schema + Wire Call.
    """
    manifest = raw_doc if raw_doc is not None else build_reference_enterprise_mcp_suite()
    compiler = TelepathSchemaCompiler.compile(manifest, namespace=namespace)

    pretty_json_str = json.dumps(manifest, indent=2, ensure_ascii=False)
    minified_json_str = json.dumps(manifest, separators=(",", ":"), ensure_ascii=False)
    routing_index_str = compiler.build_routing_index_header()

    all_tool_names = list(compiler.tool_to_sacred.keys())
    shortlist = all_tool_names[: min(3, len(all_tool_names))]
    jit_3tools_str = compiler.build_jit_tool_header(shortlist)

    # Verify 100% lossless round-trip across every compiled tool with edge-case typed arguments
    roundtrip_passed = 0
    sample_args = {
        "target_id": "00482",
        "namespace": "prod",
        "limit": 25,
        "dry_run": False,
        "tags": ["sev1", "auto"],
        "trace_reason": None,
    }
    wire_call_tokens_total = 0
    json_rpc_call_tokens_total = 0

    for tname in all_tool_names:
        wire_pkt = compiler.encode_tool_call(tname, sample_args)
        decoded = compiler.decode_tool_call(wire_pkt)
        if decoded["name"] == tname and decoded["arguments"] == sample_args:
            roundtrip_passed += 1
        wire_call_tokens_total += count_bpe_tokens(wire_pkt, "o200k_base")["tokens"]
        std_rpc = json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tname, "arguments": sample_args}},
            indent=2,
            ensure_ascii=False,
        )
        json_rpc_call_tokens_total += count_bpe_tokens(std_rpc, "o200k_base")["tokens"]

    pretty_tok = count_bpe_tokens(pretty_json_str, "o200k_base")["tokens"]
    minified_tok = count_bpe_tokens(minified_json_str, "o200k_base")["tokens"]
    index_tok = count_bpe_tokens(routing_index_str, "o200k_base")["tokens"]
    jit_tok = count_bpe_tokens(jit_3tools_str, "o200k_base")["tokens"]

    avg_wire_call = round(wire_call_tokens_total / max(len(all_tool_names), 1), 1)
    avg_rpc_call = round(json_rpc_call_tokens_total / max(len(all_tool_names), 1), 1)

    return {
        "tool_count": len(all_tool_names),
        "lexicon_fingerprint": compiler.fingerprint,
        "raw_mcp_pretty_tokens": pretty_tok,
        "raw_mcp_minified_tokens": minified_tok,
        "telepath_routing_index_tokens": index_tok,
        "telepath_active_3tool_jit_tokens": jit_tok,
        "index_saving_vs_pretty_pct": round((1.0 - index_tok / max(pretty_tok, 1)) * 100.0, 2),
        "index_saving_vs_minified_pct": round((1.0 - index_tok / max(minified_tok, 1)) * 100.0, 2),
        "jit_saving_vs_pretty_pct": round((1.0 - jit_tok / max(pretty_tok, 1)) * 100.0, 2),
        "jit_saving_vs_minified_pct": round((1.0 - jit_tok / max(minified_tok, 1)) * 100.0, 2),
        "avg_jsonrpc_call_tokens": avg_rpc_call,
        "avg_telepath_wire_call_tokens": avg_wire_call,
        "call_saving_pct": round((1.0 - avg_wire_call / max(avg_rpc_call, 1)) * 100.0, 2),
        "typed_roundtrip_passed": roundtrip_passed,
        "typed_roundtrip_accuracy_pct": round((roundtrip_passed / max(len(all_tool_names), 1)) * 100.0, 2),
    }
