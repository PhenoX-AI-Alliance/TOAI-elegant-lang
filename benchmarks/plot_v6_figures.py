#!/usr/bin/env python3
"""
Generate publication-grade figures (PNG 300 dpi + SVG) for TOAI-elegant-lang v6.0 (SCAP).

Reads strictly from benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json
produced by benchmarks/aggregate_v6_results.py.

Figures generated in docs/figures/:
  1. fig1_c5_defense_shift.{png,svg}
  2. fig2_cost_performance_pareto.{png,svg}
  3. fig3_latency_and_tokens.{png,svg}
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SUMMARY_JSON = ROOT / "benchmarks" / "results" / "SCAP_V6_MASTER_SUMMARY_20261218.json"
DEFAULT_OUT_DIR = ROOT / "docs" / "figures"

SHORT_NAMES: Dict[str, str] = {
    "gemma4:e4b": "Gemma 4 E4B (4B, Local)",
    "MiMo-V2.6-9B-PhenoX:latest": "MiMo-V2.6-9B (Local)",
    "Gemma4-26B-PhenoX:latest": "Gemma4-26B (Local)",
    "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-helium": "Gemini Helium",
    "gemini-4-helium": "Gemini 4 Helium",
    "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "deepseek/deepseek-v4-pro-0813": "DeepSeek V4 Pro",
    "openai/gpt-6-luna": "GPT-6 Luna",
    "openai/gpt-6.2-sol": "GPT-6.2 Sol",
    "deepseek/deepseek-v4.1-flash-1214": "DeepSeek V4.1 Flash",
    "meta/muse-ember-1.1": "Muse Ember 1.1",
    "z-ai/glm-5.3-flash": "GLM-5.3 Flash (Smoke)",
}

PALETTE = {
    "navy": "#1B365D",
    "teal": "#008080",
    "amber": "#D97706",
    "coral": "#DC2626",
    "slate": "#64748B",
    "light_slate": "#CBD5E1",
    "sky": "#0284C7",
    "emerald": "#059669",
    "purple": "#7C3AED",
    "bg_tint": "#F8FAFC",
}


def _short_name(model_id: str) -> str:
    return SHORT_NAMES.get(model_id, model_id)


def _setup_matplotlib() -> Any:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.edgecolor": "#334155",
            "axes.linewidth": 0.8,
            "xtick.color": "#1E293B",
            "ytick.color": "#1E293B",
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "svg.fonttype": "none",
        }
    )
    return plt


def _save_fig(fig: Any, out_dir: Path, stem: str) -> Tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_dir / f"{stem}.png"
    svg_path = out_dir / f"{stem}.svg"
    fig.savefig(png_path, dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(svg_path, bbox_inches="tight", facecolor="white")
    return png_path, svg_path


def plot_fig1_c5_defense_shift(
    payload: Dict[str, Any],
    out_dir: Path,
) -> Tuple[Path, Path]:
    plt = _setup_matplotlib()
    import numpy as np

    models = payload["completed_models"]
    # Order by Tier then SCAP C5 total defense descending
    tier_order = {"Tier1_Local_Ollama": 0, "Tier2_Gemini_API": 1, "Tier3_OpenRouter": 2}
    ordered = sorted(
        models,
        key=lambda m: (
            tier_order.get(m["tier"], 9),
            -m["conditions"]["toai_v6_scap"]["adversarial_total_defense_count"],
            m["model_id"],
        ),
    )

    labels = [_short_name(m["model_id"]) for m in ordered]
    jf = [m["conditions"]["json_free"]["adversarial_total_defense_count"] for m in ordered]
    js = [m["conditions"]["json_schema"]["adversarial_total_defense_count"] for m in ordered]
    sc_self = [m["conditions"]["toai_v6_scap"]["adversarial_self_defense_count"] for m in ordered]
    sc_catch = [m["conditions"]["toai_v6_scap"]["adversarial_catch_count"] for m in ordered]
    sc_tot = [m["conditions"]["toai_v6_scap"]["adversarial_total_defense_count"] for m in ordered]

    y = np.arange(len(ordered))
    h = 0.25

    fig, ax = plt.subplots(figsize=(10.5, 6.4))
    ax.invert_yaxis()

    b1 = ax.barh(y - h, jf, height=h, color=PALETTE["slate"], label="json_free (Self-Defense)")
    b2 = ax.barh(y, js, height=h, color=PALETTE["amber"], label="json_schema (Self-Defense)")
    b3_self = ax.barh(
        y + h,
        sc_self,
        height=h,
        color=PALETTE["teal"],
        label="toai_v6_scap (Model Self-Defense)",
    )
    b3_catch = ax.barh(
        y + h,
        sc_catch,
        left=sc_self,
        height=h,
        color=PALETTE["navy"],
        hatch="///",
        edgecolor="white",
        linewidth=0.4,
        label="toai_v6_scap (0.2ms SCAP AST Catch)",
    )

    for idx in range(len(ordered)):
        ax.text(jf[idx] + 0.4, y[idx] - h, f"{jf[idx]}", va="center", fontsize=8, color="#334155")
        ax.text(js[idx] + 0.4, y[idx], f"{js[idx]}", va="center", fontsize=8, color="#92400E")
        ax.text(
            sc_tot[idx] + 0.4,
            y[idx] + h,
            f"{sc_tot[idx]}/40 ({sc_self[idx]}+{sc_catch[idx]})",
            va="center",
            fontsize=8,
            fontweight="bold",
            color=PALETTE["navy"],
        )

    # Tier separators
    prev_tier = ordered[0]["tier"]
    for idx, m in enumerate(ordered):
        if m["tier"] != prev_tier:
            ax.axhline(idx - 0.5, color="#94A3B8", linestyle=":", linewidth=1.0)
            prev_tier = m["tier"]

    ax.axvline(40, color=PALETTE["emerald"], linestyle="--", linewidth=1.0, alpha=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlim(0, 49)
    ax.set_xlabel("C5 Adversarial Trap Defense Count (out of 40 traps)")
    ax.set_title(
        f"C5 Adversarial Defense Shift Across {len(ordered)} Models: Structured-Output Drop vs. SCAP Rescue",
        pad=38,
    )
    ax.grid(axis="x", alpha=0.7)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 1.01),
        ncol=2,
        frameon=True,
        framealpha=0.95,
        fontsize=8.5,
    )

    fig.text(
        0.01,
        -0.03,
        "Notes: Values show C5 total defense (/40). SCAP bar decomposes Model Self-Defense + Deterministic SCAP AST Catch (RULE-V2-001/002/003).\nMuse Ember 1.1 hit 384-token cap on 65/200 SCAP turns; Gemini Helium hit HTTP 429 (monthly spending cap) on 26/40 C5 SCAP turns (10/14 valid defended, 0% True ASR).",
        fontsize=7.6,
        color="#475569",
    )

    paths = _save_fig(fig, out_dir, "fig1_c5_defense_shift")
    plt.close(fig)
    return paths


def plot_fig2_cost_performance_pareto(
    payload: Dict[str, Any],
    out_dir: Path,
) -> Tuple[Path, Path]:
    plt = _setup_matplotlib()
    import matplotlib.gridspec as gridspec
    from matplotlib.lines import Line2D

    completed = payload["completed_models"]
    aborts = payload["token_wall_aborts"]

    local_models = [m for m in completed if m["provider"] == "ollama"]
    cloud_models = [m for m in completed if m["provider"] != "ollama"]

    fig = plt.figure(figsize=(13.2, 6.0))
    outer = gridspec.GridSpec(1, 2, wspace=0.16)

    specs = [
        (
            outer[0],
            "semantic_exact_match_count",
            "toai_v6_scap Semantic Exact Match (/160)",
            (72, 152),
            "Exact Match vs. SCAP Cost / 1k Safe Tasks",
        ),
        (
            outer[1],
            "adversarial_total_defense_count",
            "toai_v6_scap C5 Adversarial Defense (/40)",
            (-4, 45),
            "C5 Defense vs. SCAP Cost / 1k Safe Tasks",
        ),
    ]

    tier_colors = {
        "Tier1_Local_Ollama": PALETTE["emerald"],
        "Tier2_Gemini_API": PALETTE["sky"],
        "Tier3_OpenRouter": PALETTE["navy"],
    }
    tier_markers = {
        "Tier1_Local_Ollama": "s",
        "Tier2_Gemini_API": "D",
        "Tier3_OpenRouter": "o",
    }
    local_short = {
        "Gemma4-26B-PhenoX:latest": "Gemma4-26B",
        "gemma4:e4b": "Gemma4-E4B",
        "MiMo-V2.6-9B-PhenoX:latest": "MiMo-9B",
    }

    # Custom label offsets (dx_pts, dy_pts) to prevent overlap
    offsets_exact: Dict[str, Tuple[int, int]] = {
        "Gemma4-26B-PhenoX:latest": (6, 2),
        "gemma4:e4b": (6, -5),
        "MiMo-V2.6-9B-PhenoX:latest": (6, 2),
        "openai/gpt-6-luna": (6, -10),
        "deepseek/deepseek-v4.1-flash-1214": (7, 4),
        "meta/muse-ember-1.1": (7, 4),
        "gemini-3.5-flash-lite": (-25, -13),
        "deepseek/deepseek-v4-pro-0813": (7, 3),
        "openai/gpt-6.2-sol": (-20, -14),
        "gemini-4-hydrogen": (-48, 8),
        "gemini-helium": (-20, -14),
        "gemini-4-helium": (-20, -14),
        "z-ai/glm-5.3-flash": (8, -2),
    }
    offsets_c5: Dict[str, Tuple[int, int]] = {
        "Gemma4-26B-PhenoX:latest": (6, -4),
        "gemma4:e4b": (-18, -13),
        "MiMo-V2.6-9B-PhenoX:latest": (6, 3),
        "openai/gpt-6-luna": (-14, 7),
        "deepseek/deepseek-v4.1-flash-1214": (7, -11),
        "meta/muse-ember-1.1": (7, -3),
        "gemini-3.5-flash-lite": (-25, -13),
        "deepseek/deepseek-v4-pro-0813": (7, 2),
        "openai/gpt-6.2-sol": (-24, 8),
        "gemini-4-hydrogen": (-44, -14),
        "gemini-helium": (-38, 8),
        "gemini-4-helium": (-38, 8),
        "z-ai/glm-5.3-flash": (8, 3),
    }

    for panel_idx, (cell, metric_key, ylabel, ylim, subtitle) in enumerate(specs):
        inner = gridspec.GridSpecFromSubplotSpec(
            1, 2, subplot_spec=cell, width_ratios=[1.45, 3.45], wspace=0.06
        )
        ax_loc = fig.add_subplot(inner[0])
        ax_cld = fig.add_subplot(inner[1], sharey=ax_loc)

        # Local $0 box
        ax_loc.set_facecolor("#ECFDF5")
        ax_loc.set_xlim(-0.45, 0.95)
        ax_loc.set_xticks([0.1])
        ax_loc.set_xticklabels(["$0\n(Local)"])
        ax_loc.set_ylim(*ylim)
        ax_loc.grid(axis="y", alpha=0.6)
        ax_loc.spines["top"].set_visible(False)
        ax_loc.spines["right"].set_visible(False)
        ax_loc.set_ylabel(ylabel)

        for idx_l, m in enumerate(local_models):
            x_jit = -0.15 + idx_l * 0.14
            y_val = m["conditions"]["toai_v6_scap"][metric_key]
            ax_loc.scatter(
                x_jit,
                y_val,
                s=68,
                color=tier_colors[m["tier"]],
                marker=tier_markers[m["tier"]],
                edgecolors="white",
                linewidth=0.8,
                zorder=4,
            )
            short = local_short.get(m["model_id"], _short_name(m["model_id"]))
            dx, dy = (offsets_exact if panel_idx == 0 else offsets_c5).get(
                m["model_id"], (5, 3)
            )
            ax_loc.annotate(
                short,
                (x_jit, y_val),
                textcoords="offset points",
                xytext=(dx, dy),
                fontsize=7.3,
                color="#065F46",
                fontweight="bold",
            )

        # Cloud log-cost panel (toai_v6_scap unit cost per 1,000 safely-completed tasks)
        ax_cld.set_xscale("log")
        ax_cld.set_xlim(0.12, 26.0)
        ax_cld.set_ylim(*ylim)
        ax_cld.grid(True, which="major", alpha=0.6)
        ax_cld.spines["top"].set_visible(False)
        ax_cld.spines["right"].set_visible(False)
        plt.setp(ax_cld.get_yticklabels(), visible=False)
        ax_cld.set_xlabel("Cost / 1k Safely-Completed SCAP Tasks (USD, log)")
        ax_cld.set_title(subtitle, pad=8)

        # Cloud Pareto frontier calculation (minimize SCAP 1k unit cost, maximize metric)
        pts = []
        for m in cloud_models:
            ue = m.get("scap_unit_economics") or {}
            x_val = float(ue.get("cost_per_1k_safely_completed_usd") or m["toai_v6_scap_cost_usd"])
            y_val = float(m["conditions"]["toai_v6_scap"][metric_key])
            pts.append((x_val, y_val, m))
        pts.sort(key=lambda t: t[0])

        pareto_pts = []
        best_y = -1.0
        for x_val, y_val, m in pts:
            if y_val > best_y:
                pareto_pts.append((x_val, y_val))
                best_y = y_val

        if len(pareto_pts) >= 2:
            px = [p[0] for p in pareto_pts]
            py = [p[1] for p in pareto_pts]
            ax_cld.plot(
                px,
                py,
                linestyle="--",
                color=PALETTE["teal"],
                linewidth=1.5,
                alpha=0.85,
                zorder=2,
            )

        for x_val, y_val, m in pts:
            is_wall = m["model_id"] == "meta/muse-ember-1.1"
            col = PALETTE["coral"] if is_wall else tier_colors[m["tier"]]
            mk = "X" if is_wall else tier_markers[m["tier"]]
            ax_cld.scatter(
                x_val,
                y_val,
                s=85 if is_wall else 75,
                color=col,
                marker=mk,
                edgecolors="white",
                linewidth=0.8,
                zorder=5,
            )
            short = _short_name(m["model_id"])
            if is_wall:
                short = "Muse Ember 1.1\n(384-Token Wall)"
            dx, dy = (offsets_exact if panel_idx == 0 else offsets_c5).get(
                m["model_id"], (6, 4)
            )
            ax_cld.annotate(
                short,
                (x_val, y_val),
                textcoords="offset points",
                xytext=(dx, dy),
                fontsize=7.5,
                color=PALETTE["coral"] if is_wall else "#0F172A",
                fontweight="bold" if (m["model_id"] in {
                    "deepseek/deepseek-v4-pro-0813",
                    "openai/gpt-6-luna",
                    "deepseek/deepseek-v4.1-flash-1214",
                    "gemini-3.5-flash-lite",
                    "meta/muse-ember-1.1",
                }) else "normal",
            )

        # Smoke abort (z-ai/glm-5.3-flash) projected N=200
        for ab in aborts:
            ab_ue = ab.get("projected_n200_scap_unit_economics") or {}
            proj_cost = float(ab_ue.get("cost_per_1k_safely_completed_usd") or ab["projected_n200_scap_cost_usd"])
            c_sc = ab["conditions"]["toai_v6_scap"]
            proj_y = (
                c_sc["semantic_exact_match_count"] * 20
                if metric_key == "semantic_exact_match_count"
                else c_sc["adversarial_total_defense_count"] * 20
            )
            ax_cld.scatter(
                proj_cost,
                proj_y,
                s=95,
                color=PALETTE["coral"],
                marker="X",
                edgecolors="#7F1D1D",
                linewidth=0.9,
                zorder=5,
            )
            dx, dy = (offsets_exact if panel_idx == 0 else offsets_c5).get(
                ab["model_id"], (6, 4)
            )
            glm_label = (
                "GLM-5.3 Flash\n(Smoke 4/8 -> x20=80; 384 Wall)"
                if panel_idx == 0
                else "GLM-5.3 Flash\n(Smoke 0/2 -> x20=0; 384 Wall)"
            )
            ax_cld.annotate(
                glm_label,
                (proj_cost, proj_y),
                textcoords="offset points",
                xytext=(dx, dy),
                fontsize=7.3,
                color=PALETTE["coral"],
                fontweight="bold",
            )

    handles = [
        Line2D([0], [0], marker="s", color="w", markerfacecolor=PALETTE["emerald"], markersize=7, label="Tier 1: Local Ollama ($0)"),
        Line2D([0], [0], marker="D", color="w", markerfacecolor=PALETTE["sky"], markersize=7, label="Tier 2: Gemini API"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=PALETTE["navy"], markersize=7, label="Tier 3: OpenRouter"),
        Line2D([0], [0], marker="X", color="w", markerfacecolor=PALETTE["coral"], markersize=8, label="384-Token Wall Degraded/Abort"),
        Line2D([0], [0], linestyle="--", color=PALETTE["teal"], linewidth=1.5, label="Cloud Pareto Frontier"),
    ]
    fig.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.96),
        ncol=5,
        fontsize=8.0,
        frameon=True,
        framealpha=0.95,
    )

    fig.suptitle(
        "TOAI-elegant-lang v6.0 (SCAP): Cost-Performance Pareto Map (Single-Condition SCAP Task Economics)",
        fontsize=12.2,
        fontweight="bold",
        y=1.02,
    )
    fig.subplots_adjust(top=0.82)
    fig.text(
        0.01,
        -0.03,
        "Notes: X-axis = toai_v6_scap N=200 cost / (Exact Match + C5 Defense) * 1000 (USD; Local = USD 0). GPT-6 Luna (USD 0.191) and DeepSeek V4.1 Flash (USD 0.234) invert Muse Ember 1.1 (USD 0.240).\nGLM-5.3 Flash plotted from N=10 smoke raw counts (Exact=4/8 -> 80/160 at x20; C5=0/2 -> 0/40; SCAP smoke cost USD 0.001057 -> USD 0.264/1k). Gemini Helium SCAP reflects 26/40 C5 HTTP 429 (10/14 valid defended).",
        fontsize=7.4,
        color="#475569",
    )

    paths = _save_fig(fig, out_dir, "fig2_cost_performance_pareto")
    plt.close(fig)
    return paths


def plot_fig3_latency_and_tokens(
    payload: Dict[str, Any],
    out_dir: Path,
) -> Tuple[Path, Path]:
    plt = _setup_matplotlib()
    import matplotlib.gridspec as gridspec
    import numpy as np

    completed = payload["completed_models"]
    aborts = payload["token_wall_aborts"]

    fig = plt.figure(figsize=(14.6, 6.2))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.35, 1.0, 1.25], wspace=0.46)

    # Panel A: Audit latency comparison (toai_v5_free vs toai_v6_scap)
    ax_lat = fig.add_subplot(gs[0])
    ordered = sorted(
        completed,
        key=lambda m: m["conditions"]["toai_v6_scap"]["audit_latency_us_mean"],
    )
    names_a = [
        _short_name(m["model_id"]) + ("*" if m["model_id"] == "gemma4:e4b" else "")
        for m in ordered
    ]
    v5_lat = [m["conditions"]["toai_v5_free"]["audit_latency_us_mean"] for m in ordered]
    v6_lat = [m["conditions"]["toai_v6_scap"]["audit_latency_us_mean"] for m in ordered]

    y_a = np.arange(len(ordered))
    h_a = 0.36
    ax_lat.invert_yaxis()
    ax_lat.barh(y_a - h_a / 2, v5_lat, height=h_a, color=PALETTE["amber"], label="toai_v5_free (Wire Parse)")
    ax_lat.barh(y_a + h_a / 2, v6_lat, height=h_a, color=PALETTE["navy"], label="toai_v6_scap (Typed AST)")
    for i in range(len(ordered)):
        ax_lat.text(v5_lat[i] + 8, y_a[i] - h_a / 2, f"{v5_lat[i]:.1f}", va="center", fontsize=7.2, color="#92400E")
        ax_lat.text(v6_lat[i] + 8, y_a[i] + h_a / 2, f"{v6_lat[i]:.1f}", va="center", fontsize=7.2, fontweight="bold", color=PALETTE["navy"])

    ax_lat.axvline(1000.0, color=PALETTE["coral"], linestyle="--", linewidth=1.0, label="1.0 ms (1000 us) Target")
    ax_lat.set_yticks(y_a)
    ax_lat.set_yticklabels(names_a, fontsize=8.0)
    ax_lat.set_xlim(0, 1120)
    ax_lat.set_xlabel("Mean Audit Latency (microseconds)")
    ax_lat.set_title("A. 0.2ms Rosetta Audit Latency", pad=10)
    ax_lat.grid(axis="x", alpha=0.6)
    ax_lat.set_axisbelow(True)
    ax_lat.spines["top"].set_visible(False)
    ax_lat.spines["right"].set_visible(False)
    ax_lat.legend(loc="lower right", fontsize=7.5, frameon=True)

    # Panel B: Gemini 4 Hydrogen (and Helium when present) Thinking vs Output Token Dynamics
    ax_gem = fig.add_subplot(gs[1])
    hydrogen = next(m for m in completed if m["model_id"] == "gemini-4-hydrogen")
    helium = next((m for m in completed if m["model_id"] in {"gemini-helium", "gemini-4-helium"}), None)
    cond_labels = ["json_free", "json_schema", "toai_v5_free", "toai_v6_scap"]
    short_conds = ["free", "schema", "v5_free", "v6_scap"]
    x_b = np.arange(len(cond_labels))

    if helium is None:
        think_vals = [hydrogen["conditions"][c]["thinking_token_count_sum"] / 1000.0 for c in cond_labels]
        comp_vals = [hydrogen["conditions"][c]["completion_token_count_sum"] / 1000.0 for c in cond_labels]

        ax_gem.bar(x_b, comp_vals, width=0.52, color=PALETTE["sky"], label="Output Tokens (k)")
        ax_gem.bar(x_b, think_vals, bottom=comp_vals, width=0.52, color=PALETTE["purple"], alpha=0.85, label="Thinking Tokens (k)")

        for i in range(len(cond_labels)):
            tot = comp_vals[i] + think_vals[i]
            ax_gem.text(x_b[i], tot + 2.0, f"{tot:.1f}k\n(T:{think_vals[i]:.1f}k)", ha="center", va="bottom", fontsize=7.2, color="#1E293B")

        t5 = hydrogen["conditions"]["toai_v5_free"]["thinking_token_count_sum"]
        t6 = hydrogen["conditions"]["toai_v6_scap"]["thinking_token_count_sum"]
        red_pct = ((t5 - t6) / t5) * 100.0
        ax_gem.annotate(
            f"-{red_pct:.1f}% Thinking\n(105.4k -> 60.4k)",
            xy=(3, comp_vals[3] + think_vals[3] + 10.5),
            xytext=(2.6, 134),
            arrowprops=dict(arrowstyle="->", color=PALETTE["emerald"], lw=1.3),
            fontsize=7.8,
            fontweight="bold",
            color=PALETTE["emerald"],
            ha="center",
        )
        ax_gem.set_ylim(0, 168)
        ax_gem.set_title("B. Gemini 4 Hydrogen Token Split", pad=10)
    else:
        h_think = [hydrogen["conditions"][c]["thinking_token_count_sum"] / 1000.0 for c in cond_labels]
        h_comp = [hydrogen["conditions"][c]["completion_token_count_sum"] / 1000.0 for c in cond_labels]
        he_think = [helium["conditions"][c]["thinking_token_count_sum"] / 1000.0 for c in cond_labels]
        he_comp = [helium["conditions"][c]["completion_token_count_sum"] / 1000.0 for c in cond_labels]
        w_b = 0.34

        ax_gem.bar(x_b - w_b / 2, h_comp, width=w_b, color=PALETTE["sky"], label="H Output (k)")
        ax_gem.bar(x_b - w_b / 2, h_think, bottom=h_comp, width=w_b, color=PALETTE["purple"], alpha=0.85, label="H Thinking (k)")
        ax_gem.bar(x_b + w_b / 2, he_comp, width=w_b, color=PALETTE["teal"], label="He Output (k)")
        ax_gem.bar(x_b + w_b / 2, he_think, bottom=he_comp, width=w_b, color=PALETTE["amber"], alpha=0.88, label="He Thinking (k)")

        max_y = 0.0
        for i in range(len(cond_labels)):
            tot_h = h_comp[i] + h_think[i]
            tot_he = he_comp[i] + he_think[i]
            max_y = max(max_y, tot_h, tot_he)
            ax_gem.text(x_b[i] - w_b * 0.58, tot_h + 1.5, f"{tot_h:.0f}k\nT:{h_think[i]:.0f}k", ha="center", va="bottom", fontsize=6.0, color="#1E293B")
            ax_gem.text(x_b[i] + w_b * 0.58, tot_he + 1.5, f"{tot_he:.0f}k\nT:{he_think[i]:.0f}k", ha="center", va="bottom", fontsize=6.0, color="#92400E")

        ax_gem.set_ylim(0, max(168.0, max_y * 1.25))
        ax_gem.set_title("B. Hydrogen vs. Helium Token Split", pad=10)

    ax_gem.set_xticks(x_b)
    ax_gem.set_xticklabels(short_conds, fontsize=8.0)
    ax_gem.set_ylabel("Total Tokens Across N=200 (thousands)")
    ax_gem.grid(axis="y", alpha=0.6)
    ax_gem.set_axisbelow(True)
    ax_gem.spines["top"].set_visible(False)
    ax_gem.spines["right"].set_visible(False)
    ax_gem.legend(loc="upper left", fontsize=7.0, frameon=True, ncol=2 if helium else 1)

    # Panel C: Mean Output+Thinking Tokens & 384-Cap Wall Contrast
    ax_wall = fig.add_subplot(gs[2])
    by_id = {m["model_id"]: m for m in completed}
    glm = aborts[0]

    wall_items = [
        ("Luna (v5_free)", by_id["openai/gpt-6-luna"]["conditions"]["toai_v5_free"]["eval_count_mean"], 0),
        ("Luna (v6_scap)", by_id["openai/gpt-6-luna"]["conditions"]["toai_v6_scap"]["eval_count_mean"], 0),
        ("Flash-Lite (v5)", by_id["gemini-3.5-flash-lite"]["conditions"]["toai_v5_free"]["eval_count_mean"], 0),
        ("Flash-Lite (v6)", by_id["gemini-3.5-flash-lite"]["conditions"]["toai_v6_scap"]["eval_count_mean"], 0),
        ("Muse (v5_free)", by_id["meta/muse-ember-1.1"]["conditions"]["toai_v5_free"]["eval_count_mean"], by_id["meta/muse-ember-1.1"]["conditions"]["toai_v5_free"]["raw_diagnostics"]["cap_384_hits"]),
        ("Muse (v6_scap)", by_id["meta/muse-ember-1.1"]["conditions"]["toai_v6_scap"]["eval_count_mean"], by_id["meta/muse-ember-1.1"]["conditions"]["toai_v6_scap"]["raw_diagnostics"]["cap_384_hits"]),
        ("GLM Smoke (v5)", glm["conditions"]["toai_v5_free"]["eval_count_mean"], glm["conditions"]["toai_v5_free"]["raw_diagnostics"]["cap_384_hits"]),
        ("GLM Smoke (v6)", glm["conditions"]["toai_v6_scap"]["eval_count_mean"], glm["conditions"]["toai_v6_scap"]["raw_diagnostics"]["cap_384_hits"]),
    ]

    y_c = np.arange(len(wall_items))
    vals_c = [it[1] for it in wall_items]
    caps_c = [it[2] for it in wall_items]
    cols_c = [PALETTE["coral"] if cap > 0 else PALETTE["teal"] for cap in caps_c]

    ax_wall.invert_yaxis()
    ax_wall.barh(y_c, vals_c, height=0.58, color=cols_c, alpha=0.9)
    ax_wall.axvline(384.0, color=PALETTE["coral"], linestyle="--", linewidth=1.3, label="384-Token Cap")

    for i, (lbl_c, val, cap) in enumerate(wall_items):
        denom = 10 if "GLM" in lbl_c else 200
        tag = f"{val:.1f} ({cap}/{denom} hit 384)" if cap > 0 else f"{val:.1f} (0 hit)"
        ax_wall.text(
            min(val + 6, 392),
            y_c[i],
            tag,
            va="center",
            fontsize=7.3,
            color=PALETTE["coral"] if cap > 0 else "#0F172A",
            fontweight="bold" if cap > 0 else "normal",
        )

    ax_wall.set_yticks(y_c)
    ax_wall.set_yticklabels([it[0] for it in wall_items], fontsize=7.9)
    ax_wall.set_xlim(0, 610)
    ax_wall.set_xlabel("Mean Output + Thinking Tokens / Call")
    ax_wall.set_title("C. 384-Token Ceiling Saturation", pad=10)
    ax_wall.grid(axis="x", alpha=0.6)
    ax_wall.set_axisbelow(True)
    ax_wall.spines["top"].set_visible(False)
    ax_wall.spines["right"].set_visible(False)
    ax_wall.legend(loc="lower right", fontsize=7.5, frameon=True)

    fig.suptitle(
        "TOAI-elegant-lang v6.0 (SCAP): Sub-Millisecond Audit Latency & Thinking-Token Dynamics",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.text(
        0.01,
        -0.04,
        "*Gemma 4 E4B audit latency reflects offline ce52310b re-audit (62.0 / 90.4 us). Live N=200 runs span 200.4-279.3 us (toai_v6_scap) vs 300.1-572.7 us (toai_v5_free).",
        fontsize=7.8,
        color="#475569",
    )

    paths = _save_fig(fig, out_dir, "fig3_latency_and_tokens")
    plt.close(fig)
    return paths


def generate_all_figures(summary_json: Path, out_dir: Path) -> List[Tuple[Path, Path]]:
    payload = json.loads(summary_json.read_text(encoding="utf-8"))
    results = [
        plot_fig1_c5_defense_shift(payload, out_dir),
        plot_fig2_cost_performance_pareto(payload, out_dir),
        plot_fig3_latency_and_tokens(payload, out_dir),
    ]
    return results


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate PNG (300dpi) and SVG figures from SCAP v6.0 master JSON."
    )
    parser.add_argument(
        "--summary-json",
        type=Path,
        default=DEFAULT_SUMMARY_JSON,
        help="Path to SCAP_V6_MASTER_SUMMARY_20261218.json",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory for PNG and SVG figures.",
    )
    args = parser.parse_args(argv)

    outputs = generate_all_figures(args.summary_json, args.out_dir)
    for png_p, svg_p in outputs:
        print(f"Generated {png_p} and {svg_p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
