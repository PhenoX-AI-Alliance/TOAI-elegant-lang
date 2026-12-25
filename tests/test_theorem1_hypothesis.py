"""
Theorem 1 Mechanical Fuzzing Verification via Hypothesis (max_examples=10000).

Verifies non-circular injectivity Phi(a_1) = Phi(a_2) => a_1 = a_2 and exact
left-inverse roundtrip Psi(Phi(a)) == a_core for src/grammar_compiler.py across
adversarial payloads including nested brackets/braces, odd/even trailing
backslashes, section sigils, newlines, mixed Unicode, and empty strings.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from hypothesis import given, settings, strategies as st

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from grammar_compiler import (  # noqa: E402
    ast_json_to_demotic,
    demotic_to_ast_json,
)

BASE_PATH = REPO_ROOT / "lexicon" / "base_128.json"
V2_PACK_PATH = REPO_ROOT / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json"


def _load_v2_context() -> tuple[str, List[str]]:
    base_doc = json.loads(BASE_PATH.read_text(encoding="utf-8"))
    pack_doc = json.loads(V2_PACK_PATH.read_text(encoding="utf-8"))
    pack_id = str(pack_doc["pack_id"])
    syms = sorted(
        {str(e["symbol"]) for e in base_doc["slots"]}
        | {str(e["symbol"]) for e in pack_doc["slots"]}
    )
    return pack_id, syms


PACK_ID, V2_SYMBOLS = _load_v2_context()

ADVERSARIAL_FRAGMENTS = [
    "",
    " ",
    "\t",
    "\n",
    "\r\n",
    "\\",
    "\\\\",
    "\\\\\\",
    "\\\\\\\\",
    'a\\"',
    'a\\\\"',
    'a\\\\\\"',
    'a\\\\\\\\"',
    "a\\]",
    "a\\\\]",
    "a\\\"",
    '\\"]',
    '\\\\"]',
    "[",
    "]",
    "[]",
    "[[]]",
    "{}",
    '{"k":[1,2]}',
    ",",
    ":",
    "::",
    "\u00a7",
    "\u00a7DEV",
    "\u00a7HOLD_FOR_HUMAN",
    "-[p:0.5]-> \u00a7DEV",
    " => \u00a7OMEGA",
    ' :: \u00a7QA_VERIFY [x:"\\"] -[p:0.1]-> \u00a7DEPLOY_GATE => \u00a7HALT',
    "\u65e5\u672c\u8a9e\u30c6\u30b9\u30c8",
    "\U0001f680\U0001f512",
    "e\u0301",
    "\x00\x01\x1f",
    "\uff21\uff22\uff11\u3000",
]

adversarial_strings = st.one_of(
    st.sampled_from(ADVERSARIAL_FRAGMENTS),
    st.text(
        alphabet=st.sampled_from(
            list('abcXYZ019_-[]:,{}"\\ \t\n\r\u00a7\u65e5\u672c\U0001f680\x00')
        ),
        min_size=0,
        max_size=24,
    ),
    st.text(min_size=0, max_size=24),
).map(
    lambda s: s
)


@st.composite
def trailing_backslash_strings(draw: st.DrawFn) -> str:
    prefix = draw(st.sampled_from(["", "x", 'a"b', "]", "[k:v]", "\u00a7DEV", "\n"]))
    bs_count = draw(st.integers(min_value=0, max_value=9))
    suffix = draw(st.sampled_from(["", '"', "]", '"]', '",k:1', "\u00a7"]))
    return prefix + ("\\" * bs_count) + suffix


@st.composite
def p16_probabilities(draw: st.DrawFn) -> float:
    kind = draw(st.integers(min_value=0, max_value=3))
    if kind == 0:
        return draw(st.sampled_from([0.0, 1.0, 0.5, 0.9375, 1e-4, 1e-8, 1e-16]))
    if kind == 1:
        val = draw(st.floats(min_value=1e-4, max_value=1.0, allow_nan=False, allow_infinity=False))
        return float(val)
    if kind == 2:
        # 16-decimal precision inside (0, 1e-4) belongs to P_16
        mant = draw(st.integers(min_value=1, max_value=999999999999))
        return float(f"{mant * 1e-16:.16f}")
    return round(draw(st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)), 6)


json_scalars = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-10**9, max_value=10**9),
    st.floats(min_value=-1e12, max_value=1e12, allow_nan=False, allow_infinity=False),
    adversarial_strings,
    trailing_backslash_strings(),
)

json_values = st.recursive(
    json_scalars,
    lambda children: st.one_of(
        st.lists(children, min_size=0, max_size=4),
        st.dictionaries(
            st.one_of(
                st.from_regex(r"^[A-Za-z_][A-Za-z0-9_-]{0,8}$", fullmatch=True),
                adversarial_strings,
                trailing_backslash_strings(),
            ),
            children,
            min_size=0,
            max_size=4,
        ),
    ),
    max_leaves=16,
)

payload_dicts = st.dictionaries(
    keys=st.one_of(
        st.from_regex(r"^[A-Za-z_][A-Za-z0-9_-]{0,10}$", fullmatch=True),
        adversarial_strings,
        trailing_backslash_strings(),
    ),
    values=json_values,
    min_size=0,
    max_size=6,
)


@st.composite
def ast_core_strategy(draw: st.DrawFn) -> Dict[str, Any]:
    include_thought = draw(st.booleans())
    obj: Dict[str, Any] = {
        "pack_id": PACK_ID,
        "src_op": draw(st.sampled_from(V2_SYMBOLS)),
        "payload": draw(payload_dicts),
        "confidence_p": draw(p16_probabilities()),
        "dst_op": draw(st.sampled_from(V2_SYMBOLS)),
        "fallback_op": draw(st.one_of(st.none(), st.sampled_from(V2_SYMBOLS))),
    }
    if include_thought:
        obj["thought"] = draw(st.one_of(adversarial_strings, trailing_backslash_strings()))
    return obj


@settings(max_examples=10000, deadline=None)
@given(ast_obj=ast_core_strategy())
def test_theorem1_bijection_10k_adversarial(ast_obj: Dict[str, Any]) -> None:
    wire = ast_json_to_demotic(ast_obj, base_path=BASE_PATH, pack_path=V2_PACK_PATH)
    assert isinstance(wire, str) and wire
    assert "\n" not in wire and "\r" not in wire

    recovered = demotic_to_ast_json(wire, base_path=BASE_PATH, pack_path=V2_PACK_PATH)
    expected_core = {
        "pack_id": ast_obj["pack_id"],
        "src_op": ast_obj["src_op"],
        "payload": ast_obj["payload"],
        "confidence_p": ast_obj["confidence_p"],
        "dst_op": ast_obj["dst_op"],
        "fallback_op": ast_obj["fallback_op"],
    }
    assert recovered == expected_core
    # Canonical wire uniqueness / idempotence
    assert ast_json_to_demotic(recovered, base_path=BASE_PATH, pack_path=V2_PACK_PATH) == wire
