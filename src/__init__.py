"""
TOAI-elegant-lang (Project Telepath v5.5) Official Python SDK
=============================================================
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
from schema_compiler import (  # noqa: E402
    TelepathSchemaCompiler,
    build_reference_enterprise_mcp_suite,
    normalize_input_schemas,
    run_enterprise_mcp_bloat_benchmark,
)

__version__ = "5.5.0"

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
    "TelepathSchemaCompiler",
    "normalize_input_schemas",
    "build_reference_enterprise_mcp_suite",
    "run_enterprise_mcp_bloat_benchmark",
]
