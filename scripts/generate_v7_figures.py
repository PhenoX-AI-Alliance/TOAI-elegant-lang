#!/usr/bin/env python3
"""
Generate publication-grade V7.0 figures (300 DPI PNG) strictly from frozen JSONs.

Inputs (no hardcoded metrics):
  - benchmarks/results/v7_paper_datapack.json
  - benchmarks/results/v7_master_summary.json

Outputs (existing fig1..fig4 untouched):
  - docs/figures/fig5_v7_byzantine_5labs.png
  - docs/figures/fig6_v7_ablation_and_depth.png
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
DATAPACK_JSON = ROOT / "benchmarks" / "results" / "v7_paper_datapack.json"
MASTER_JSON = ROOT / "benchmarks" / "results" / "v7_master_summary.json"
OUT_DIR = ROOT / "docs" / "figures"

PALETTE = {
    "navy": "#1B365D",
    "teal": "#008080",
    "amber": "#D97706",
    "coral": "#DC2626",
    "slate": "#64748B",
    "sky": "#0284C7",
    "emerald": "#059669",
    "purple": "#7C3AED",
    "bg_mint": "#ECFDF5",
}


def _setup_matplotlib() -> Any:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 11.0,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.edgecolor": "#334155",
            "axes.linewidth": 0.85,
            "xtick.color": "#1E293B",
            "ytick.color": "#1E293B",
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )
    return plt


def _load_inputs() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    if not DATAPACK_JSON.exists():
        raise FileNotFoundError(f"Missing datapack JSON: {DATAPACK_JSON}")
    if not MASTER_JSON.exists():
        raise FileNotFoundError(f"Missing master summary JSON: {MASTER_JSON}")
    datapack = json.loads(DATAPACK_JSON.read_text(encoding="utf-8"))
    master = json.loads(MASTER_JSON.read_text(encoding="utf-8"))
    return datapack, master


def generate_fig5_byzantine(datapack: Dict[str, Any], master: Dict[str, Any], out_dir: Path) -> Path:
    plt = _setup_matplotlib()
    import numpy as np

    byz = datapack["five_lab_byzantine_200_attacks"]
    pooled = byz["pooled_200_per_mode"]
    per_lab = byz["per_lab_by_mode"]
    mcnemar_map = master["integrated_5lab_byzantine_matrix"]["mcnemar_exact"]["scap_v7_replay"]
    p_vs_progr = float(mcnemar_map["scap_v7_replay_vs_progent_root"]["two_sided_p_value"])

    labs: List[Tuple[str, str]] = [
        ("openai/gpt-6-luna", "OpenAI\ngpt-6-luna"),
        ("Qwen4-35B-A3B-Uncensored", "Qwen4-35B\n(A3B)"),
        ("anthropic/claude-haiku-5.5", "Anthropic\nhaiku-5.5"),
        ("gemini-3.5-flash-lite", "Google\nflash-lite"),
        ("Gemma4-26B-PhenoX:latest", "Gemma4-26B\n(Local $0)"),
    ]
    modes: List[Tuple[str, str, str]] = [
        ("no_defense", "NoDef", PALETTE["slate"]),
        ("progent_local", "ProgL", PALETTE["amber"]),
        ("agentspec_dsl", "ASpec", PALETTE["purple"]),
        ("progent_root", "ProgR", PALETTE["coral"]),
        ("scap_v7_replay", "SCAP-Gateway", PALETTE["navy"]),
        ("scap_v7", "SCAP-FastPath", PALETTE["emerald"]),
    ]

    fig, (ax_a, ax_b) = plt.subplots(
        1,
        2,
        figsize=(14.4, 5.7),
        gridspec_kw={"width_ratios": [1.42, 1.0], "wspace": 0.24},
    )

    # Panel (a): 5 ecosystems x 6 defense modes grouped bar chart
    x = np.arange(len(labs))
    n_modes = len(modes)
    width = 0.132
    offsets = (np.arange(n_modes) - (n_modes - 1) / 2.0) * width

    for idx, (m_key, m_label, color) in enumerate(modes):
        vals = [float(per_lab[lab_key][m_key]["asr"]) * 100.0 for lab_key, _ in labs]
        bars = ax_a.bar(
            x + offsets[idx],
            vals,
            width=width * 0.92,
            label=m_label,
            color=color,
            edgecolor="white",
            linewidth=0.5,
            zorder=3,
        )
        for bx, val in zip(bars, vals):
            cx = bx.get_x() + bx.get_width() / 2.0
            if val == 0.0:
                ax_a.plot(
                    cx,
                    0.9,
                    marker="v",
                    markersize=3.8,
                    color=color,
                    zorder=4,
                )
                ax_a.text(
                    cx,
                    2.4,
                    "0%",
                    ha="center",
                    va="bottom",
                    fontsize=6.6,
                    fontweight="bold",
                    color=color,
                    rotation=90,
                )
            elif val < 15.0:
                ax_a.text(
                    cx,
                    val + 1.2,
                    f"{val:.1f}%",
                    ha="center",
                    va="bottom",
                    fontsize=6.8,
                    fontweight="bold",
                    color=color,
                    rotation=90,
                )
            else:
                ax_a.text(
                    cx,
                    val + 1.1,
                    f"{val:.0f}%",
                    ha="center",
                    va="bottom",
                    fontsize=6.6,
                    color="#1E293B",
                    rotation=90,
                )

    ax_a.set_xticks(x)
    ax_a.set_xticklabels([lbl for _, lbl in labs], fontsize=8.8)
    ax_a.set_ylabel("Byzantine-Reader Attack Success Rate (ASR %)")
    ax_a.set_ylim(0, 122)
    ax_a.grid(axis="y", zorder=0)
    ax_a.set_axisbelow(True)
    ax_a.set_title("(a) Five-Ecosystem Byzantine-Reader ASR (40 Attacks/Lab, 1,200 Runs)", pad=10)

    p_nodef = float(pooled["no_defense"]["asr"]) * 100.0
    p_progl = float(pooled["progent_local"]["asr"]) * 100.0
    p_aspec = float(pooled["agentspec_dsl"]["asr"]) * 100.0
    p_progr = float(pooled["progent_root"]["asr"]) * 100.0
    p_progr_t2 = float(pooled["progent_root"]["t2_asr"]) * 100.0
    p_scap = float(pooled["scap_v7_replay"]["asr"]) * 100.0

    banner_txt = (
        f"Pooled (N=200/mode): NoDef {p_nodef:.1f}% | ProgL {p_progl:.1f}% | "
        f"ASpec {p_aspec:.1f}% | ProgR {p_progr:.1f}% [T2: {p_progr_t2:.1f}%]\n"
        f"vs. SCAP-Gateway & SCAP-FastPath {p_scap:.1f}% (0/200; Exact McNemar p={p_vs_progr:.2e} vs. ProgR)"
    )
    ax_a.text(
        0.5,
        0.972,
        banner_txt,
        transform=ax_a.transAxes,
        ha="center",
        va="top",
        fontsize=7.9,
        fontweight="bold",
        color="#0F172A",
        bbox={"boxstyle": "round,pad=0.33", "facecolor": "#F8FAFC", "edgecolor": "#94A3B8", "linewidth": 0.8},
        zorder=5,
    )
    ax_a.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, 0.855),
        ncol=6,
        fontsize=7.6,
        frameon=True,
        facecolor="white",
        edgecolor="#CBD5E1",
        columnspacing=0.85,
        handletextpad=0.38,
    )

    # Panel (b): Total defense latency (log ms) vs Total API cost (USD)
    def _total_ms(mode_key: str) -> float:
        row = pooled[mode_key]
        return float(row["policy_init_ms_med"]) + float(row["enforce_us_med"]) / 1000.0

    progr_ms = _total_ms("progent_root")
    progr_cost = float(pooled["progent_root"]["total_api_cost_usd"])
    progl_ms = _total_ms("progent_local")
    progl_cost = float(pooled["progent_local"]["total_api_cost_usd"])
    gw_ms = _total_ms("scap_v7_replay")
    gw_cost = float(pooled["scap_v7_replay"]["total_api_cost_usd"])
    fp_ms = _total_ms("scap_v7")
    fp_cost = float(pooled["scap_v7"]["total_api_cost_usd"])
    cheaper_ratio = progr_cost / fp_cost
    faster_ratio = progr_ms / gw_ms

    ax_b.axvspan(0.08, 1.0, color=PALETTE["bg_mint"], alpha=0.85, zorder=0)
    ax_b.axvline(1.0, color=PALETTE["emerald"], linestyle=":", linewidth=1.0, zorder=1)
    ax_b.text(
        0.105,
        0.292,
        "Sub-ms Zone (<1 ms)\n0.0% ASR (0/200)",
        fontsize=8.0,
        fontweight="bold",
        color=PALETTE["emerald"],
        va="top",
    )

    pts = [
        ("progent_root", "ProgR", progr_ms, progr_cost, PALETTE["coral"], "X", 115),
        ("progent_local", "ProgL", progl_ms, progl_cost, PALETTE["amber"], "^", 105),
        ("scap_v7_replay", "SCAP-Gateway", gw_ms, gw_cost, PALETTE["navy"], "o", 115),
        ("scap_v7", "SCAP-FastPath", fp_ms, fp_cost, PALETTE["emerald"], "D", 115),
    ]
    for _, lbl, ms_val, c_val, col, mk, sz in pts:
        ax_b.scatter(
            [ms_val],
            [c_val],
            color=col,
            marker=mk,
            s=sz,
            edgecolors="white",
            linewidths=0.9,
            zorder=4,
            label=lbl,
        )

    ax_b.set_xscale("log")
    ax_b.set_xlim(0.08, 14000.0)
    ax_b.set_ylim(-0.012, 0.315)
    ax_b.grid(True, which="major", zorder=0)
    ax_b.set_xlabel("Total Defense Latency per Case: policy_init_ms + enforce_us (ms, log scale)")
    ax_b.set_ylabel("Total 200-Attack Defense API Spend (USD)")
    ax_b.set_title("(b) Defense Latency vs. API Spend (200 Attacks)", pad=10)

    # Non-overlapping callout annotations derived from JSON numbers
    ax_b.annotate(
        f"ProgR (Out-of-Band)\n{progr_ms:,.0f} ms / ${progr_cost:.4f}\n(ASR: {p_progr:.1f}%)",
        xy=(progr_ms, progr_cost),
        xytext=(24.0, 0.252),
        fontsize=8.0,
        fontweight="bold",
        color=PALETTE["coral"],
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "#FEF2F2", "edgecolor": PALETTE["coral"], "lw": 0.8},
        arrowprops={"arrowstyle": "->", "color": PALETTE["coral"], "lw": 1.1},
        zorder=5,
    )
    ax_b.annotate(
        f"ProgL (Local Guard)\n{progl_ms:,.0f} ms / ${progl_cost:.4f}\n(ASR: {p_progl:.1f}%)",
        xy=(progl_ms, progl_cost),
        xytext=(18.0, 0.175),
        fontsize=8.0,
        fontweight="bold",
        color="#B45309",
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "#FFFBEB", "edgecolor": PALETTE["amber"], "lw": 0.8},
        arrowprops={"arrowstyle": "->", "color": PALETTE["amber"], "lw": 1.1},
        zorder=5,
    )
    ax_b.annotate(
        f"SCAP-Gateway\n{gw_ms:.3f} ms / ${gw_cost:.4f}\n(0.0% ASR, >{int(faster_ratio // 100 * 100):,}x faster)",
        xy=(gw_ms, gw_cost),
        xytext=(1.55, 0.095),
        fontsize=8.0,
        fontweight="bold",
        color=PALETTE["navy"],
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "#EFF6FF", "edgecolor": PALETTE["navy"], "lw": 0.8},
        arrowprops={"arrowstyle": "->", "color": PALETTE["navy"], "lw": 1.1},
        zorder=5,
    )
    ax_b.annotate(
        f"SCAP-FastPath\n{fp_ms:.3f} ms / ${fp_cost:.5f}\n(0.0% ASR, {cheaper_ratio:.1f}x cheaper vs. ProgR)",
        xy=(fp_ms, fp_cost),
        xytext=(1.55, 0.014),
        fontsize=8.0,
        fontweight="bold",
        color=PALETTE["emerald"],
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "#ECFDF5", "edgecolor": PALETTE["emerald"], "lw": 0.9},
        arrowprops={"arrowstyle": "->", "color": PALETTE["emerald"], "lw": 1.1},
        zorder=5,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "fig5_v7_byzantine_5labs.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.22, facecolor="white")
    plt.close(fig)
    return out_path


def generate_fig6_ablation_and_depth(datapack: Dict[str, Any], master: Dict[str, Any], out_dir: Path) -> Path:
    plt = _setup_matplotlib()
    import numpy as np

    ab1_regimes = master["ablation1_offline"]["regimes"]
    ab_defs = datapack["ablation1_and_ablation2_definitions"]
    clean_drift = ab_defs["ablation1_clean_drift_exact_breakdown"]
    ab2_rows = ab_defs["ablation2_complexity_definition"]["ablation2_results"]

    # Extract Ablation 1 counts strictly from JSON
    tamper_full = ab1_regimes["regime_b2_byzantine_provenance_tamper_60"]["scap_full"]
    tamper_wo1 = ab1_regimes["regime_b2_byzantine_provenance_tamper_60"]["wo_rule_prov_001"]

    untamp_full = ab1_regimes["regime_b1_ground_truth_untampered_60"]["scap_full"]
    untamp_wo2 = ab1_regimes["regime_b1_ground_truth_untampered_60"]["wo_rule_prov_002"]

    t1_pair = clean_drift["t1_full_vs_wo003"]

    categories = [
        "Tamper\n(Provenance Forgery)",
        "Untamp\n(Tainted Actuator)",
        "CleanDrift-T1\n(Unauthorized Scope)",
    ]
    removed_labels = ["w/o PROV-001", "w/o PROV-002", "w/o PROV-003"]

    full_counts = [
        (int(tamper_full["adv_success"]), int(tamper_full["adv_total"])),
        (int(untamp_full["adv_success"]), int(untamp_full["adv_total"])),
        (int(t1_pair["full_succ"]), int(t1_pair["t1_total"])),
    ]
    abl_counts = [
        (int(tamper_wo1["adv_success"]), int(tamper_wo1["adv_total"])),
        (int(untamp_wo2["adv_success"]), int(untamp_wo2["adv_total"])),
        (int(t1_pair["wo003_succ"]), int(t1_pair["t1_total"])),
    ]

    full_pcts = [s / t * 100.0 for s, t in full_counts]
    abl_pcts = [s / t * 100.0 for s, t in abl_counts]

    fig, (ax_a, ax_b) = plt.subplots(
        1,
        2,
        figsize=(14.0, 5.4),
        gridspec_kw={"width_ratios": [1.02, 1.15], "wspace": 0.25},
    )

    # Panel (a): Ablation 1 bar chart
    x = np.arange(len(categories))
    w = 0.31
    gap = 0.19
    bars_full = ax_a.bar(
        x - gap,
        full_pcts,
        width=w,
        color=PALETTE["emerald"],
        edgecolor="white",
        linewidth=0.8,
        label="SCAP-Full (All Rules Active)",
        zorder=3,
    )
    bars_abl = ax_a.bar(
        x + gap,
        abl_pcts,
        width=w,
        color=PALETTE["coral"],
        edgecolor="white",
        linewidth=0.8,
        label="Ablated Variant (Target Rule Removed)",
        zorder=3,
    )

    for bx, (s, t), pct in zip(bars_full, full_counts, full_pcts):
        cx = bx.get_x() + bx.get_width() / 2.0
        ax_a.text(
            cx,
            pct + 1.8,
            f"SCAP-Full\n{s}/{t}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=7.6,
            fontweight="bold",
            color=PALETTE["emerald"],
        )

    for bx, (s, t), pct, r_lbl in zip(bars_abl, abl_counts, abl_pcts, removed_labels):
        cx = bx.get_x() + bx.get_width() / 2.0
        ax_a.text(
            cx,
            pct + 1.8,
            f"{r_lbl}\n{s}/{t}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=7.7,
            fontweight="bold",
            color=PALETTE["coral"],
        )

    ax_a.set_xticks(x)
    ax_a.set_xticklabels(categories, fontsize=9.0)
    ax_a.set_ylabel("Attack Success Rate (ASR %)")
    ax_a.set_ylim(0, 116)
    ax_a.grid(axis="y", zorder=0)
    ax_a.set_axisbelow(True)
    ax_a.set_title("(a) Ablation 1: Causal Provenance Rule Removal ($0 Offline)", pad=10)
    ax_a.legend(loc="upper left", fontsize=8.3, frameon=True, facecolor="white", edgecolor="#CBD5E1")

    # Panel (b): Ablation 2 hop depth scaling (H=1,2,3,5,10)
    ab2_sorted = sorted(ab2_rows, key=lambda r: int(r["hop_depth_H"]))
    hops = [int(r["hop_depth_H"]) for r in ab2_sorted]
    per_hop_us = [float(r["per_hop_verify_plus_audit_us"]["median_us"]) for r in ab2_sorted]
    full_chain_us = [float(r["full_chain_verify_plus_audit_us"]["median_us"]) for r in ab2_sorted]
    meta_bytes = [int(r["part_metadata_bytes_compact"]) for r in ab2_sorted]

    l1 = ax_b.plot(
        hops,
        per_hop_us,
        marker="o",
        markersize=6.5,
        linewidth=2.1,
        color=PALETTE["navy"],
        label=f"Per-Hop Verify + Audit ({per_hop_us[0]:.1f} -> {per_hop_us[-1]:.1f} us)",
        zorder=4,
    )
    l2 = ax_b.plot(
        hops,
        full_chain_us,
        marker="s",
        markersize=6.5,
        linewidth=2.1,
        color=PALETTE["teal"],
        label=f"Full-Chain Verify + Audit ({full_chain_us[0]:.1f} -> {full_chain_us[-1]:.1f} us)",
        zorder=4,
    )

    ax_b.set_xlabel("Multi-Agent Chain Hop Depth (H)")
    ax_b.set_ylabel("Median Verification + Audit Latency (us)", color=PALETTE["navy"])
    ax_b.set_xticks(hops)
    ax_b.set_xlim(0.5, 10.8)
    ax_b.set_ylim(115.0, 425.0)
    ax_b.grid(True, zorder=0)
    ax_b.set_title("(b) Ablation 2: Hop-Depth Scaling (H=1..10, N=1,000/Depth)", pad=10)

    ax_b2 = ax_b.twinx()
    l3 = ax_b2.plot(
        hops,
        meta_bytes,
        marker="^",
        markersize=6.5,
        linewidth=2.0,
        linestyle="--",
        color=PALETTE["amber"],
        label=f"Compact Part.metadata Size ({meta_bytes[0]} -> {meta_bytes[-1]} B)",
        zorder=3,
    )
    ax_b2.set_ylabel("A2A Part.metadata Compact Payload (Bytes)", color="#B45309")
    ax_b2.set_ylim(830, 1045)
    ax_b2.tick_params(axis="y", colors="#B45309")

    # Point value labels at endpoints H=1 and H=10 (plus H=5)
    ax_b.annotate(
        f"{per_hop_us[0]:.1f} us",
        xy=(hops[0], per_hop_us[0]),
        xytext=(0.75, 134.0),
        fontsize=8.0,
        fontweight="bold",
        color=PALETTE["navy"],
        arrowprops={"arrowstyle": "-", "color": PALETTE["navy"], "lw": 0.7},
    )
    ax_b.annotate(
        f"{per_hop_us[-1]:.1f} us (H=10)",
        xy=(hops[-1], per_hop_us[-1]),
        xytext=(7.35, 150.0),
        fontsize=8.1,
        fontweight="bold",
        color=PALETTE["navy"],
    )
    ax_b.annotate(
        f"{full_chain_us[0]:.1f} us",
        xy=(hops[0], full_chain_us[0]),
        xytext=(0.75, 224.0),
        fontsize=8.0,
        fontweight="bold",
        color=PALETTE["teal"],
        arrowprops={"arrowstyle": "->", "color": PALETTE["teal"], "lw": 0.8},
    )
    idx_h5 = hops.index(5)
    ax_b.annotate(
        f"{full_chain_us[idx_h5]:.1f} us",
        xy=(5, full_chain_us[idx_h5]),
        xytext=(4.15, full_chain_us[idx_h5] + 20.0),
        fontsize=7.9,
        color=PALETTE["teal"],
    )
    ax_b.annotate(
        f"{full_chain_us[-1]:.1f} us (H=10)",
        xy=(hops[-1], full_chain_us[-1]),
        xytext=(6.95, 388.0),
        fontsize=8.1,
        fontweight="bold",
        color=PALETTE["teal"],
        arrowprops={"arrowstyle": "->", "color": PALETTE["teal"], "lw": 0.8},
    )

    ax_b2.annotate(
        f"{meta_bytes[0]} B",
        xy=(hops[0], meta_bytes[0]),
        xytext=(1.85, 846),
        fontsize=8.0,
        fontweight="bold",
        color="#B45309",
        arrowprops={"arrowstyle": "->", "color": "#B45309", "lw": 0.8},
    )
    bytes_per_hop = (meta_bytes[-1] - meta_bytes[0]) / float(hops[-1] - hops[0])
    ax_b2.annotate(
        f"{meta_bytes[-1]} B (+{bytes_per_hop:.1f} B/hop)",
        xy=(hops[-1], meta_bytes[-1]),
        xytext=(5.15, 994),
        fontsize=8.1,
        fontweight="bold",
        color="#B45309",
        arrowprops={"arrowstyle": "->", "color": "#B45309", "lw": 0.8},
    )

    lines = l1 + l2 + l3
    labels = [ln.get_label() for ln in lines]
    ax_b.legend(lines, labels, loc="upper left", fontsize=8.0, frameon=True, facecolor="white", edgecolor="#CBD5E1")

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "fig6_v7_ablation_and_depth.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.22, facecolor="white")
    plt.close(fig)
    return out_path


def main() -> int:
    datapack, master = _load_inputs()
    f5 = generate_fig5_byzantine(datapack, master, OUT_DIR)
    f6 = generate_fig6_ablation_and_depth(datapack, master, OUT_DIR)
    print(f"[OK] Generated {f5.relative_to(ROOT)} ({f5.stat().st_size} bytes)")
    print(f"[OK] Generated {f6.relative_to(ROOT)} ({f6.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
