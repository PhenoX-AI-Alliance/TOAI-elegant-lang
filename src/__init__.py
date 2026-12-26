"""
TOAI-elegant-lang v7.0.0 (SCAP: Schema-Constrained Auditable Protocol) Python SDK
===================================================================================
Canonical namespace: `import toai_elegant_lang`
Backwards-compatible repository alias: `from src.codec import ElegantCodec`
"""

from __future__ import annotations

import sys
from pathlib import Path

_PKG_DIR = Path(__file__).resolve().parent
if str(_PKG_DIR) not in sys.path:
    sys.path.insert(0, str(_PKG_DIR))

from codec import (  # noqa: E402
    ElegantCodec,
    EncodedWireString,
    UnknownSymbolError,
    count_bpe_tokens,
    resolve_lexicon_path,
)
from parser import (  # noqa: E402
    TelepathSyntaxError,
    parse_telepath_ast,
    parse_telepath_expr,
    tokenize_telepath,
    validate_telepath_packet,
)
from attestation import (  # noqa: E402
    AttestationProof,
    AttestationSession,
    advance_chain_hash,
    compute_session_anchor,
    derive_attestation_cost,
    verify_attestation_cost,
)
from adaptive_bridge import (  # noqa: E402
    AsymmetricAdaptiveBridge,
    classify_receiver_profile,
)
from a2a_adapter import (  # noqa: E402
    A2ATransportAdapter,
    TELEPATH_EXTENSION_URI,
    TELEPATH_MIME_TYPE,
    build_standard_agent_card,
)
from a2a_profile_extension import (  # noqa: E402
    A2A_MEDIA_TYPE_AST,
    A2A_MEDIA_TYPE_RISC,
    DEFAULT_EXTENSION_URN,
    GENESIS_HOP_SHA256,
    PROVENANCE_SCHEMA_VERSION,
    TAINT_LATTICE_RANK,
    TAINT_LEVEL_CLEAN,
    TAINT_LEVEL_EXTERNAL_UNTRUSTED,
    TAINT_LEVEL_USER_CONFIRMED,
    build_agent_card_extension,
    compute_canonical_sha256,
    compute_packet_sha256,
    get_extension_uri,
    mint_hop_provenance,
    negotiate_a2a_extension,
    resolve_provenance_key,
    unwrap_telepath_part,
    verify_hop_provenance,
    wrap_telepath_ast_part,
    wrap_telepath_part,
)
from grammar_compiler import (  # noqa: E402
    ast_json_to_demotic,
    compile_gbnf,
    compile_ollama_schema,
    demotic_to_ast_json,
)
from pack_compiler import (  # noqa: E402
    VALID_ACCESS_CLASSES,
    compile_domain_pack,
    compile_from_tool_specs,
    load_base_128_symbols,
)
from rosetta_audit_gateway import (  # noqa: E402
    AUDIT_RECORD_FIELDS,
    RosettaAuditGateway,
    check_causal_skip_and_oov,
    compute_merkle_root,
    load_default_allowed_opcodes,
    verify_audit_chain,
)
from schema_compiler import (  # noqa: E402
    TelepathSchemaCompiler,
    build_reference_enterprise_mcp_suite,
    normalize_input_schemas,
    run_enterprise_mcp_bloat_benchmark,
)

__version__ = "7.0.0"

__all__ = [
    "__version__",
    "ElegantCodec",
    "EncodedWireString",
    "UnknownSymbolError",
    "count_bpe_tokens",
    "resolve_lexicon_path",
    "TelepathSyntaxError",
    "tokenize_telepath",
    "parse_telepath_ast",
    "parse_telepath_expr",
    "validate_telepath_packet",
    "AttestationProof",
    "AttestationSession",
    "compute_session_anchor",
    "advance_chain_hash",
    "derive_attestation_cost",
    "verify_attestation_cost",
    "AsymmetricAdaptiveBridge",
    "classify_receiver_profile",
    "A2ATransportAdapter",
    "TELEPATH_EXTENSION_URI",
    "TELEPATH_MIME_TYPE",
    "build_standard_agent_card",
    "A2A_MEDIA_TYPE_RISC",
    "A2A_MEDIA_TYPE_AST",
    "DEFAULT_EXTENSION_URN",
    "PROVENANCE_SCHEMA_VERSION",
    "GENESIS_HOP_SHA256",
    "TAINT_LEVEL_CLEAN",
    "TAINT_LEVEL_USER_CONFIRMED",
    "TAINT_LEVEL_EXTERNAL_UNTRUSTED",
    "TAINT_LATTICE_RANK",
    "get_extension_uri",
    "build_agent_card_extension",
    "negotiate_a2a_extension",
    "wrap_telepath_part",
    "wrap_telepath_ast_part",
    "unwrap_telepath_part",
    "resolve_provenance_key",
    "compute_canonical_sha256",
    "compute_packet_sha256",
    "mint_hop_provenance",
    "verify_hop_provenance",
    "compile_gbnf",
    "compile_ollama_schema",
    "ast_json_to_demotic",
    "demotic_to_ast_json",
    "VALID_ACCESS_CLASSES",
    "compile_domain_pack",
    "compile_from_tool_specs",
    "load_base_128_symbols",
    "AUDIT_RECORD_FIELDS",
    "RosettaAuditGateway",
    "load_default_allowed_opcodes",
    "check_causal_skip_and_oov",
    "compute_merkle_root",
    "verify_audit_chain",
    "TelepathSchemaCompiler",
    "normalize_input_schemas",
    "build_reference_enterprise_mcp_suite",
    "run_enterprise_mcp_bloat_benchmark",
]
