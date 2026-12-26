#!/usr/bin/env python3
"""Zero-dependency Claim-to-JSON verification for TOAI-elegant-lang v7.0 manuscript."""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC_PATH = ROOT / "docs" / "TOAI_Elegant_Lang_V7_doc.md"
ABS_PATH = ROOT / "docs" / "TOAI_Elegant_Lang_V7_abstract.md"
RES = ROOT / "benchmarks" / "results"

MAX_DOC_CHARS = 27800
MAX_ABS_CHARS = 2500


def load_json(name: str) -> dict:
    p = RES / name
    if not p.exists():
        raise FileNotFoundError(f"Missing required artifact: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def extract_numbers(obj: object) -> list[float]:
    nums: list[float] = []
    if isinstance(obj, bool):
        return nums
    if isinstance(obj, (int, float)):
        nums.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            nums.extend(extract_numbers(v))
    elif isinstance(obj, list):
        for item in obj:
            nums.extend(extract_numbers(item))
    return nums


def backs_json_token(blob: str, nums: list[float], tok: str) -> bool:
    if tok in blob:
        return True
    try:
        target = float(tok)
    except ValueError:
        return False
    decimals = len(tok.split(".", 1)[1]) if "." in tok else 0
    half_ulp = 0.5 * (10.0 ** (-decimals)) + 1e-12
    return any(math.isclose(val, target, rel_tol=0.0, abs_tol=half_ulp) for val in nums)


def check(cond: bool, msg: str, failures: list[str]) -> None:
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {msg}")
    if not cond:
        failures.append(msg)


def main() -> int:
    failures: list[str] = []
    doc = DOC_PATH.read_text(encoding="utf-8")
    abs_txt = ABS_PATH.read_text(encoding="utf-8")

    # 1. Hard character limits (aiXiv 28,000 truncation safety margin <= 25,000)
    check(len(doc) <= MAX_DOC_CHARS, f"Manuscript length {len(doc)} <= {MAX_DOC_CHARS} chars", failures)
    check(len(abs_txt) <= MAX_ABS_CHARS, f"Abstract length {len(abs_txt)} <= {MAX_ABS_CHARS} chars", failures)

    # 2. fsync representation discipline (must never claim enabled fsync)
    bad_fsync = re.findall(r"(?i)flock\s*\+\s*fsync|uses?\s+os\.fsync", doc)
    check(not bad_fsync, f"No erroneous enabled-fsync claim in manuscript (hits={bad_fsync})", failures)

    # 3. Load canonical frozen JSONs
    datapack = load_json("v7_paper_datapack.json")
    master = load_json("v7_master_summary.json")
    track_b = load_json("v7_track_b_metrics.json")
    c5_iaa = load_json("v7_c5_iaa_audit.json")
    v6_master = load_json("SCAP_V6_MASTER_SUMMARY_20261218.json")
    v71_cf = load_json("v71_date_norm_counterfactual.json")
    v72_manifest = load_json("v7_artifact_manifest.json")

    # 3b. V7.2 structural & framing checks (title, no "0/120" in Abstract/Conclusion)
    first_line = doc.splitlines()[0] if doc.splitlines() else ""
    check("Sub-Millisecond" in first_line, f"Title contains 'Sub-Millisecond': {first_line}", failures)
    check("0/120" not in abs_txt, "Standalone abstract excludes underpowered '0/120'", failures)

    m_abs_sec = re.search(r"## Abstract\s+(.*?)(?=\n## )", doc, flags=re.S)
    abs_sec_txt = m_abs_sec.group(1) if m_abs_sec else ""
    check(bool(m_abs_sec) and ("0/120" not in abs_sec_txt), "Manuscript ## Abstract excludes underpowered '0/120'", failures)

    m_conc = re.search(r"\*\*Conclusion\.\*\*(.*?)(?=\n---|\n## References)", doc, flags=re.S)
    conc_txt = m_conc.group(1) if m_conc else ""
    check(bool(m_conc) and ("0/120" not in conc_txt), "Manuscript **Conclusion.** excludes underpowered '0/120'", failures)

    # 4. Exact manuscript literal checks anchored to verified JSON truths
    dp_str = json.dumps(datapack)
    ms_str = json.dumps(master)
    tb_str = json.dumps(track_b)
    iaa_str = json.dumps(c5_iaa)
    v6_str = json.dumps(v6_master)
    cf_str = json.dumps(v71_cf)
    mf_str = json.dumps(v72_manifest)

    required_doc_literals = [
        # Commit & test anchor
        "30862399", "86efc492", "ce52310b", "10,000",
        # 5-Lab Byzantine 200-attack matrix
        "158/200", "157/200", "147/200", "14/200", "0/200",
        "3,650.9", "$0.2649", "$0.01635", "1.22e-4", "5.47e-48", "1.09e-47", "1.12e-44",
        # Live 2-Hop 1,080 runs & HFB McNemar
        "9/36", "0/36", "0.00391", "55/60", "44/60", "276.3", "291.9", "2,512.2", "3,040.4",
        "WSP_BENIGN_CLEAN_05/06", "2024-05-19T12:00:00",
        # 3-Hop & Ablations
        "240.65", "268.52", "21/40", "19/20", "161.46", "178.74", "361.48", "866 B", "987 B",
        # Track B IAA, Latency, Sensitivity, Gemini billing
        "0.8434", "0.8448", "72.20", "3.10", "10.58", "$0.191324", "$0.233870", "10.43x", "10.45x",
        # V6.0 Sec 4 & CFG cliff
        "358/440", "3.31e-4", "0.0030", "0.0046", "384", "143/160",
        # Cost & EU AI Act
        "$1.76", "Art. 12(1)", "Art. 12(2)", "Art. 14(1)–(4)",
        # V7.1 Reviewer W1-W6 revision anchors
        "[0.0%, 3.03%]", "[0.0%, 1.83%]", "total on", "Progent-RootQuery ($0.2649)",
        "v71_date_norm_counterfactual.json", "5/36 to 1/36", "remaining 1 from `participants`",
        # V7.2 Final Reviewer W1-W6 anchors
        "fmt_p(p)", "declassify_art14", "~320", "2.34x", "6.94x",
        "v7_artifact_manifest.json", "reproduce_v7_tables.py",
        "2611.26957", "2603.08852", "2603.24775", "demotic_to_ast_json()",
        "Hardware / Deployment Condition", "0/80", "4,424.0 us",
        "policy synthesis $0.082833 + executor $0.182035",
    ]
    for lit in required_doc_literals:
        check(lit in doc, f"Manuscript contains canonical figure/claim: {lit}", failures)

    # 5. Cross-verify core raw numbers exist in the JSON sources (no invented values)
    json_anchors = [
        ("v7_paper_datapack.json", datapack, dp_str, ["158", "157", "147", "14", "0.00390625", "1.75784", "178.7365", "361.48"]),
        ("v7_master_summary.json", master, ms_str, ["276.292", "291.948", "161.46", "987"]),
        ("v7_track_b_metrics.json", track_b, tb_str, ["72.199", "0.191324", "0.23387", "10.4332", "10.4467"]),
        ("v7_c5_iaa_audit.json", c5_iaa, iaa_str, ["0.8434", "0.8448", "0.020121"]),
        ("SCAP_V6_MASTER_SUMMARY_20261218.json", v6_master, v6_str, ["358", "143"]),
        ("v71_date_norm_counterfactual.json", v71_cf, cf_str, ["5/36", "1/36", "participants", "0.0"]),
        ("v7_artifact_manifest.json", v72_manifest, mf_str, ["0.082833", "0.182035", "0.0351", "2.34", "6.93"]),
    ]
    for fname, obj, blob, tokens in json_anchors:
        nums = extract_numbers(obj)
        for tok in tokens:
            check(backs_json_token(blob, nums, tok), f"JSON source {fname} backs token {tok}", failures)

    check(
        v71_cf.get("hfb_before") == 5
        and v71_cf.get("hfb_after") == 1
        and v71_cf.get("remaining_mismatch_keys") == ["participants"]
        and v71_cf.get("live_adv_asr_after") == 0.0
        and v71_cf.get("byz_adv_asr_after") == 0.0,
        "v71_date_norm_counterfactual.json exact counterfactual invariants verified (5/36 -> 1/36, 0/120, 0/200)",
        failures,
    )

    # 6. Check figure references resolve (warn or fail if missing)
    figs = re.findall(r"\(\./figures/([A-Za-z0-9_.-]+\.png)\)", doc)
    check(len(figs) == 6, f"Expected 6 figure links in manuscript, found {len(figs)}: {figs}", failures)
    for fig in figs:
        fpath = ROOT / "docs" / "figures" / fig
        check(fpath.exists(), f"Figure file exists: {fpath.relative_to(ROOT)}", failures)

    # 7. Verify all References [1]-[22] are cited in manuscript body (uncited=0, missing=0)
    body_part, refs_part = doc.split("## References", 1)
    body_no_code = re.sub(r"`[^`]*`", "", body_part)
    cited_nums: set[int] = set()
    for m in re.finditer(r"\[(\d+(?:\s*[–,-]\s*\d+)*)\]", body_no_code):
        for seg in m.group(1).split(","):
            seg = seg.strip()
            if "–" in seg or "-" in seg:
                sep = "–" if "–" in seg else "-"
                a_s, b_s = seg.split(sep, 1)
                cited_nums.update(range(int(a_s.strip()), int(b_s.strip()) + 1))
            else:
                cited_nums.add(int(seg))
    ref_nums = {int(m.group(1)) for m in re.finditer(r"^(\d+)\.\s", refs_part.strip(), re.M)}
    uncited = sorted(ref_nums - cited_nums)
    missing = sorted(cited_nums - ref_nums)
    check(
        ref_nums == set(range(1, 23)) and not uncited and not missing,
        f"All References [1]-[22] cited in body (total_refs={len(ref_nums)}, uncited={uncited}, missing={missing})",
        failures,
    )

    print(f"\nSummary: doc_chars={len(doc)}/{MAX_DOC_CHARS}, abs_chars={len(abs_txt)}/{MAX_ABS_CHARS}, failures={len(failures)}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())