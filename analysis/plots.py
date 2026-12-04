"""Geração de gráficos de alta resolução (300 DPI PNG + PDF vetorial) para artigo e pôster.

Figuras produzidas:
  1. fig01_mpki_vs_budget.(png|pdf)        -- MPKI vs orçamento B (Bimodal, GShare, TAGE), geral e por perfil
  2. fig02_ganho_ipc_bstar.(png|pdf)       -- G(B) nominal e efetivo com limiares tau e destaque de B*
  3. fig03_bstar_por_perfil.(png|pdf)      -- B* por perfil e limiar (IPC e MPKI)
  4. fig04_comparacao_perfis.(png|pdf)     -- Dispersão por perfil (programas individuais) e redução de MPKI
  5. fig05_experimentos_extras.(png|pdf)   -- GShare 256/512 KB (2x/4x) + TAGE 128 KB aquecimento dobrado
  6. fig06_leave_one_out.(png|pdf)         -- Envelope LOO de G(B) e programas mais influentes
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-tp-ac3")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from analysis.config import (
    CENSORED_HIGH_KB,
    FIGURE_DPI,
    FIGURE_FORMATS,
    GSHARE_EXTRA_FOCUS_TAGE_BUDGETS,
    MAIN_BUDGETS_KB,
    PREDICTOR_COLORS,
    PROFILE_COLORS,
    PROFILE_LABELS,
    PROFILE_SHORT_LABELS,
    PROFILES,
    TAU_IPC,
    TAU_MPKI,
    THRESHOLD_COLORS,
    WARMCHECK_THRESHOLD_PCT,
)


def _configure_style() -> None:
    sns.set_theme(style="whitegrid", context="paper")
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8.5,
            "axes.edgecolor": "#b0bcc4",
            "axes.linewidth": 0.8,
            "grid.color": "#dce3e8",
            "grid.linewidth": 0.65,
            "grid.alpha": 0.85,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )


def _clean_spines(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _save_figure(fig: plt.Figure, out_dir: Path, stem: str) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for ext in FIGURE_FORMATS:
        path = out_dir / f"{stem}.{ext}"
        fig.savefig(path, dpi=FIGURE_DPI, bbox_inches="tight", facecolor="white")
        saved.append(path)
    plt.close(fig)
    return saved


def plot_mpki_vs_budget(curves_df: pd.DataFrame, out_dir: Path) -> list[Path]:
    """Figura 1: MPKI médio aritmético vs Orçamento B (Bimodal 8 KB, GShare e TAGE)."""
    panels = ["global"] + PROFILES
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.6), sharex=True)
    axes_flat = axes.ravel()

    for ax, group in zip(axes_flat, panels):
        sub = curves_df[curves_df["profile"] == group]
        for pred, label, marker in [("gshare", "GShare", "s"), ("tage", "TAGE", "o")]:
            p_sub = sub[(sub["predictor"] == pred) & (sub["budget_kb"].isin(MAIN_BUDGETS_KB))].sort_values("budget_kb")
            ax.plot(
                p_sub["budget_kb"],
                p_sub["mpki_mean"],
                marker=marker,
                markersize=5,
                linewidth=2.0,
                color=PREDICTOR_COLORS[pred],
                label=label,
            )

        bim = sub[sub["predictor"] == "bimodal"]
        if not bim.empty:
            b_mpki = float(bim["mpki_mean"].iloc[0])
            ax.axhline(
                b_mpki,
                color=PREDICTOR_COLORS["bimodal"],
                linestyle="--",
                linewidth=1.2,
                alpha=0.85,
            )
            ax.scatter(
                [8],
                [b_mpki],
                marker="D",
                s=52,
                zorder=5,
                color=PREDICTOR_COLORS["bimodal"],
                edgecolor="white",
                linewidth=0.7,
                label="Bimodal 8 KB (ref.)",
            )

        n_progs = int(sub["n_programs"].iloc[0]) if not sub.empty else 0
        title_txt = PROFILE_LABELS[group] if group == "global" else f"{PROFILE_LABELS[group]} (n={n_progs})"
        ax.set_title(title_txt, color="#234f70", pad=6)
        ax.set_xscale("log", base=2)
        ax.set_xticks(MAIN_BUDGETS_KB)
        ax.set_xticklabels([str(b) for b in MAIN_BUDGETS_KB])
        ax.set_ylabel("MPKI médio aritmético")
        ax.set_ylim(bottom=0)
        _clean_spines(ax)

    for ax in axes[1, :]:
        ax.set_xlabel("Orçamento nominal de armazenamento (KB, escala log₂)")

    handles, labels = axes_flat[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.995),
        ncol=3,
        frameon=False,
        fontsize=9.5,
    )
    fig.suptitle("MPKI por Orçamento de Hardware: Bimodal (ref.), GShare e TAGE", fontsize=12.5, fontweight="bold", y=1.03)
    fig.tight_layout(rect=[0, 0, 1, 0.955])
    return _save_figure(fig, out_dir, "fig01_mpki_vs_budget")


def plot_gain_ipc_and_bstar(
    gains_df: pd.DataFrame,
    eq_ipc_df: pd.DataFrame,
    out_dir: Path,
) -> list[Path]:
    """Figura 2: Curva G(B) nominal e efetiva com limiares tau e destaque de B*."""
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.9), sharey=True)
    groups = PROFILES + ["global"]

    for group in groups:
        sub = gains_df[gains_df["profile"] == group].sort_values("budget_kb")
        is_global = group == "global"
        ls = "--" if is_global else "-"
        lw = 1.6 if is_global else 2.2
        ms = 4.2 if is_global else 5.2
        alpha = 0.85 if is_global else 1.0

        axes[0].plot(
            sub["budget_kb"],
            sub["gain_ipc_pct"],
            marker="o",
            markersize=ms,
            linestyle=ls,
            linewidth=lw,
            alpha=alpha,
            color=PROFILE_COLORS[group],
            label=PROFILE_LABELS[group],
        )
        axes[1].plot(
            sub["tage_eff_kb"],
            sub["gain_ipc_pct"],
            marker="o",
            markersize=ms,
            linestyle=ls,
            linewidth=lw,
            alpha=alpha,
            color=PROFILE_COLORS[group],
            label=PROFILE_LABELS[group],
        )

        # Destacar B* para tau = 2% (limiar central) quando finito no painel nominal
        if not is_global:
            row_tau2 = eq_ipc_df[(eq_ipc_df["profile"] == group) & (np.isclose(eq_ipc_df["tau"], 0.02))]
            if not row_tau2.empty:
                b_star = int(row_tau2["b_star_kb"].iloc[0])
                if b_star <= max(MAIN_BUDGETS_KB):
                    g_val = float(sub[sub["budget_kb"] == b_star]["gain_ipc_pct"].iloc[0])
                    axes[0].scatter(
                        [b_star],
                        [g_val],
                        s=125,
                        facecolors="none",
                        edgecolors=PROFILE_COLORS[group],
                        linewidths=2.0,
                        zorder=6,
                    )
                    axes[0].annotate(
                        f"B*(2%)={b_star}K",
                        xy=(b_star, g_val),
                        xytext=(6, 9),
                        textcoords="offset points",
                        fontsize=7.8,
                        fontweight="bold",
                        color=PROFILE_COLORS[group],
                        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor=PROFILE_COLORS[group], alpha=0.88, lw=0.7),
                    )

    for idx, (ax, xlabel) in enumerate(
        [
            (axes[0], "Orçamento nominal B (KB, escala log₂)"),
            (axes[1], "Armazenamento efetivo do TAGE (KB, escala log₂)"),
        ]
    ):
        ax.set_xscale("log", base=2)
        ax.axhline(0.0, color="#525b61", linewidth=1.0, zorder=1)
        for tau, t_color in zip(TAU_IPC, THRESHOLD_COLORS):
            t_pct = 100.0 * tau
            ax.axhline(t_pct, color=t_color, linestyle=":", linewidth=1.25, zorder=2)
            x_right = max(MAIN_BUDGETS_KB) * 1.12 if idx == 0 else float(gains_df["tage_eff_kb"].max()) * 1.12
            ax.text(
                x_right,
                t_pct,
                f"τ={t_pct:g}%",
                va="center",
                ha="left",
                fontsize=8.0,
                color=t_color,
                fontweight="bold",
                bbox=dict(facecolor="white", edgecolor="none", pad=1.0),
            )
        ax.set_xlabel(xlabel)
        _clean_spines(ax)

    axes[0].set_ylabel("Ganho de IPC do TAGE sobre o GShare, G(B) (%)")
    axes[0].set_xticks(MAIN_BUDGETS_KB)
    axes[0].set_xticklabels([str(b) for b in MAIN_BUDGETS_KB])
    axes[0].set_xlim(0.8, 210)
    axes[0].set_title("Orçamento Nominal (círculos destacam B* em τ=2%)", color="#234f70")

    eff_ticks = sorted(gains_df["tage_eff_kb"].unique())
    axes[1].set_xticks(eff_ticks)
    axes[1].set_xticklabels([f"{v:.1f}" if v < 10 else f"{v:.0f}" for v in eff_ticks])
    axes[1].set_xlim(0.78, 205)
    axes[1].set_title("Armazenamento Efetivo do TAGE (98,05% do nominal)", color="#234f70")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.995), ncol=4, frameon=False)
    fig.suptitle("Curvas de Ganho de IPC G(B) e Orçamento de Equilíbrio B*", fontsize=12.5, fontweight="bold", y=1.04)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    return _save_figure(fig, out_dir, "fig02_ganho_ipc_bstar")


def plot_bstar_comparison(
    eq_ipc_df: pd.DataFrame,
    eq_mpki_df: pd.DataFrame,
    out_dir: Path,
) -> list[Path]:
    """Figura 3: Orçamento de equilíbrio B* por perfil (IPC e MPKI)."""
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.8), sharey=True)
    groups = PROFILES + ["global"]
    x = np.arange(len(groups))
    width = 0.25

    configs = [
        (axes[0], eq_ipc_df, TAU_IPC, "B* em IPC (critério principal)"),
        (axes[1], eq_mpki_df, TAU_MPKI, "B* em redução de MPKI (robustez)"),
    ]

    for ax, eq_df, taus, title in configs:
        for j, (tau, color) in enumerate(zip(taus, THRESHOLD_COLORS)):
            vals = []
            labels_txt = []
            for grp in groups:
                row = eq_df[(eq_df["profile"] == grp) & (np.isclose(eq_df["tau"], tau))]
                val = int(row["b_star_kb"].iloc[0])
                lbl = str(row["b_star_label"].iloc[0]).replace(" KB", "").replace("> ", ">").replace("<= ", "≤")
                vals.append(val)
                labels_txt.append(lbl)
            positions = x + (j - 1) * width
            bars = ax.bar(
                positions,
                vals,
                width=width * 0.90,
                color=color,
                edgecolor="white",
                linewidth=0.6,
                label=f"τ = {round(100 * tau, 1):g}%",
            )
            for bar, txt in zip(bars, labels_txt):
                h = bar.get_height()
                ax.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    h * 1.12,
                    txt,
                    ha="center",
                    va="bottom",
                    fontsize=7.0,
                    fontweight="bold",
                    color="#2c3539",
                )
        ax.set_yscale("log", base=2)
        ax.set_ylim(0.7, 560)
        ax.set_yticks(MAIN_BUDGETS_KB + [CENSORED_HIGH_KB])
        ax.set_yticklabels([str(b) for b in MAIN_BUDGETS_KB] + [">128"])
        ax.set_xticks(x)
        ax.set_xticklabels([PROFILE_SHORT_LABELS[g] for g in groups])
        ax.set_title(title, color="#234f70", pad=8)
        ax.set_xlabel("Perfil de aplicação")
        ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.0))
        _clean_spines(ax)

    axes[0].set_ylabel("Orçamento de equilíbrio B* em KB (escala log₂)")
    fig.suptitle("Comparação do Orçamento de Equilíbrio Persistente B* por Perfil", fontsize=12.5, fontweight="bold", y=1.02)
    fig.tight_layout()
    return _save_figure(fig, out_dir, "fig03_bstar_por_perfil")


def plot_profile_dispersion_and_mpki_gain(
    paired_df: pd.DataFrame,
    gains_df: pd.DataFrame,
    out_dir: Path,
) -> list[Path]:
    """Figura 4: Dispersão interna de G_p(B) por perfil e curva de redução relativa de MPKI."""
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.8))

    # Painel esquerdo: boxplot + pontos individuais dos 35 programas em B = 8, 32 e 128 KB
    focus_budgets = [8, 32, 128]
    rng = np.random.default_rng(2026)
    offsets = [-0.25, 0.0, 0.25]
    box_width = 0.21
    for p_idx, profile in enumerate(PROFILES):
        color = PROFILE_COLORS[profile]
        positions = [b_idx + offsets[p_idx] for b_idx in range(len(focus_budgets))]
        datasets = [
            paired_df[(paired_df["profile"] == profile) & (paired_df["budget_kb"] == b)]["gain_ipc_pct"].to_numpy(dtype=float)
            for b in focus_budgets
        ]
        bp = axes[0].boxplot(
            datasets,
            positions=positions,
            widths=box_width,
            patch_artist=True,
            showfliers=False,
            orientation="vertical",
            medianprops={"color": "#1d2428", "linewidth": 1.3},
            whiskerprops={"color": color, "linewidth": 1.0},
            capprops={"color": color, "linewidth": 1.0},
            boxprops={"facecolor": color, "edgecolor": color, "alpha": 0.28, "linewidth": 1.0},
        )
        _ = bp
        for pos, vals in zip(positions, datasets):
            jitter = rng.uniform(-0.055, 0.055, size=len(vals))
            axes[0].scatter(
                np.full(len(vals), pos) + jitter,
                vals,
                s=20,
                color=color,
                alpha=0.85,
                edgecolor="white",
                linewidth=0.35,
                zorder=4,
            )
        # Entrada limpa de legenda por perfil
        axes[0].scatter([], [], s=36, color=color, label=PROFILE_SHORT_LABELS[profile])

    axes[0].axhline(0.0, color="#525b61", linewidth=0.9)
    axes[0].set_xticks(range(len(focus_budgets)))
    axes[0].set_xticklabels([f"{b} KB" for b in focus_budgets])
    axes[0].set_xlim(-0.55, len(focus_budgets) - 0.45)
    axes[0].set_title("Dispersão do Ganho de IPC por Programa", color="#234f70")
    axes[0].set_xlabel("Orçamento nominal selecionado")
    axes[0].set_ylabel("Ganho individual de IPC do TAGE (%)")
    axes[0].legend(title=None, frameon=False, loc="upper left")
    _clean_spines(axes[0])

    # Painel direito: Redução relativa de MPKI G^M_P(B) por perfil
    for group in PROFILES + ["global"]:
        g_sub = gains_df[gains_df["profile"] == group].sort_values("budget_kb")
        is_global = group == "global"
        axes[1].plot(
            g_sub["budget_kb"],
            g_sub["gain_mpki_pct"],
            marker="o",
            markersize=4.5 if is_global else 5.2,
            linestyle="--" if is_global else "-",
            linewidth=1.5 if is_global else 2.2,
            color=PROFILE_COLORS[group],
            label=PROFILE_LABELS[group],
        )
    axes[1].axhline(0.0, color="#525b61", linewidth=0.9)
    for tau_m, t_col in zip(TAU_MPKI, THRESHOLD_COLORS):
        t_pct = 100.0 * tau_m
        axes[1].axhline(t_pct, color=t_col, linestyle=":", linewidth=1.2)
        axes[1].text(
            max(MAIN_BUDGETS_KB) * 1.1,
            t_pct,
            f"τM={t_pct:g}%",
            va="center",
            ha="left",
            fontsize=7.8,
            color=t_col,
            fontweight="bold",
            bbox=dict(facecolor="white", edgecolor="none", pad=1.0),
        )
    axes[1].set_xscale("log", base=2)
    axes[1].set_xticks(MAIN_BUDGETS_KB)
    axes[1].set_xticklabels([str(b) for b in MAIN_BUDGETS_KB])
    axes[1].set_xlim(0.8, 220)
    axes[1].set_title("Redução Relativa de MPKI do TAGE por Perfil", color="#234f70")
    axes[1].set_xlabel("Orçamento nominal B (KB, escala log₂)")
    axes[1].set_ylabel("Redução relativa de MPKI (%)")
    axes[1].legend(frameon=False, loc="lower right", fontsize=8.0)
    _clean_spines(axes[1])

    fig.suptitle("Comparação Estratificada por Perfil de Workload", fontsize=12.5, fontweight="bold", y=1.02)
    fig.tight_layout()
    return _save_figure(fig, out_dir, "fig04_comparacao_perfis")


def plot_extra_experiments(
    mult_df: pd.DataFrame,
    warmcheck_df: pd.DataFrame,
    out_dir: Path,
) -> list[Path]:
    """Figura 5: Impacto dos experimentos extras (GShare 256/512 KB e Warmcheck 100M)."""
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.9))

    # Painel esquerdo: TAGE 64 e 128 KB vs GShare 2x e 4x maior (inclui 256 e 512 KB)
    focus = mult_df[
        (mult_df["tage_budget_kb"].isin(GSHARE_EXTRA_FOCUS_TAGE_BUDGETS))
        & (mult_df["profile"].isin(PROFILES))
    ].copy()
    combos = [
        (64, 2, "TAGE 64K\nvs GShare 128K"),
        (64, 4, "TAGE 64K\nvs GShare 256K"),
        (128, 2, "TAGE 128K\nvs GShare 256K"),
        (128, 4, "TAGE 128K\nvs GShare 512K"),
    ]
    x = np.arange(len(combos))
    width = 0.25

    for idx, profile in enumerate(PROFILES):
        vals = []
        for tb, mult, _ in combos:
            row = focus[
                (focus["profile"] == profile)
                & (focus["tage_budget_kb"] == tb)
                & (focus["gshare_multiplier"] == mult)
            ]
            vals.append(float(row["gain_ipc_pct"].iloc[0]) if not row.empty else 0.0)
        bars = axes[0].bar(
            x + (idx - 1) * width,
            vals,
            width=width * 0.92,
            color=PROFILE_COLORS[profile],
            label=PROFILE_SHORT_LABELS[profile],
        )
        for bar, v in zip(bars, vals):
            offset = 0.12 if v >= 0 else -0.15
            va = "bottom" if v >= 0 else "top"
            axes[0].text(
                bar.get_x() + bar.get_width() / 2.0,
                v + offset,
                f"{v:+.1f}%",
                ha="center",
                va=va,
                fontsize=7.2,
                color="#2c3539",
            )

    axes[0].axhline(0.0, color="#525b61", linewidth=1.0)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([c[2] for c in combos], fontsize=8.2)
    axes[0].set_ylabel("Ganho de IPC do TAGE sobre GShare ampliado (%)")
    axes[0].set_title("TAGE 64/128 KB vs GShare 2× e 4× Maior (256/512 KB)", color="#234f70")
    axes[0].legend(frameon=False, loc="upper right", fontsize=8.2)
    _clean_spines(axes[0])

    # Painel direito: Warmcheck TAGE 128 KB (50M vs 100M)
    if not warmcheck_df.empty:
        wc = warmcheck_df.sort_values("mpki_base", ascending=True).reset_index(drop=True)
        y = np.arange(len(wc))
        h = 0.34
        axes[1].barh(y - h / 2, wc["mpki_base"], height=h, color="#356b91", label="Aquecimento 50M (padrão)")
        axes[1].barh(y + h / 2, wc["mpki_doubled"], height=h, color="#c9652b", label="Aquecimento 100M (dobrado)")
        max_x = float(max(wc["mpki_base"].max(), wc["mpki_doubled"].max()))
        for i, row in wc.iterrows():
            delta = float(row["mpki_change_pct"])
            exceeds = bool(row["exceeds_threshold"])
            txt_color = "#b83a14" if exceeds else "#2f7d68"
            badge = " (>1%)" if exceeds else " (ok)"
            x_pos = max(float(row["mpki_base"]), float(row["mpki_doubled"])) + max_x * 0.025
            axes[1].text(
                x_pos,
                i,
                f"{delta:+.2f}%{badge}",
                va="center",
                ha="left",
                fontsize=8.2,
                fontweight="bold",
                color=txt_color,
            )
        axes[1].set_yticks(y)
        axes[1].set_yticklabels(wc["program"].tolist())
        axes[1].set_xlim(0, max_x * 1.38 if max_x > 0 else 1.0)
        axes[1].set_xlabel("MPKI do TAGE de 128 KB")
        axes[1].set_title(
            f"Aquecimento Dobrado no TAGE 128 KB (limiar = {WARMCHECK_THRESHOLD_PCT:g}%)",
            color="#234f70",
        )
        axes[1].legend(frameon=False, loc="lower right", fontsize=8.2)
        _clean_spines(axes[1])

    fig.suptitle("Experimentos Complementares: GShare 256/512 KB e Aquecimento Dobrado", fontsize=12.5, fontweight="bold", y=1.02)
    fig.tight_layout()
    return _save_figure(fig, out_dir, "fig05_experimentos_extras")


def plot_leave_one_out_stability(
    gains_df: pd.DataFrame,
    loo_df: pd.DataFrame,
    loo_gains_df: pd.DataFrame,
    verdict_result: dict[str, Any],
    out_dir: Path,
) -> list[Path]:
    """Figura 6: Estabilidade no Leave-One-Out (envelope de G(B) + top programas influentes)."""
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.9))

    # Painel esquerdo: envelope min-max de G(B) ao remover cada programa
    for profile in PROFILES:
        full_sub = gains_df[gains_df["profile"] == profile].sort_values("budget_kb")
        loo_sub = loo_gains_df[loo_gains_df["profile"] == profile]
        env = loo_sub.groupby("budget_kb")["gain_ipc_pct_loo"].agg(["min", "max"]).reindex(MAIN_BUDGETS_KB)

        axes[0].fill_between(
            MAIN_BUDGETS_KB,
            env["min"].to_numpy(),
            env["max"].to_numpy(),
            color=PROFILE_COLORS[profile],
            alpha=0.20,
        )
        axes[0].plot(
            full_sub["budget_kb"],
            full_sub["gain_ipc_pct"],
            marker="o",
            markersize=4.5,
            linewidth=2.0,
            color=PROFILE_COLORS[profile],
            label=PROFILE_SHORT_LABELS[profile],
        )

    axes[0].axhline(0.0, color="#525b61", linewidth=0.9)
    for tau, t_col in zip(TAU_IPC, THRESHOLD_COLORS):
        axes[0].axhline(100.0 * tau, color=t_col, linestyle=":", linewidth=1.15)
    axes[0].set_xscale("log", base=2)
    axes[0].set_xticks(MAIN_BUDGETS_KB)
    axes[0].set_xticklabels([str(b) for b in MAIN_BUDGETS_KB])
    axes[0].set_xlabel("Orçamento nominal B (KB, escala log₂)")
    axes[0].set_ylabel("Ganho de IPC G(B) (%) — faixa min–max LOO")
    axes[0].set_title("Envelope Leave-One-Out das Curvas G(B)", color="#234f70")
    axes[0].legend(frameon=False, loc="upper left", fontsize=8.5)
    _clean_spines(axes[0])

    # Painel direito: top 15 benchmarks por impacto máximo em G(B)
    top_n = min(15, len(loo_df))
    top = loo_df.sort_values("max_abs_delta_gain_ipc_pct", ascending=False).head(top_n).iloc[::-1]
    y = np.arange(len(top))
    bar_colors = [PROFILE_COLORS[p] for p in top["profile"]]
    bars = axes[1].barh(y, top["max_abs_delta_gain_ipc_pct"], color=bar_colors, alpha=0.9)

    max_val = float(top["max_abs_delta_gain_ipc_pct"].max()) if not top.empty else 1.0
    for bar, (_, row) in zip(bars, top.iterrows()):
        w = bar.get_width()
        tag = ""
        if not bool(row["preserves_base_verdict"]):
            tag = " [ALTERA VEREDITO]"
        elif bool(row["bstar_changed"]):
            tag = " [muda B*]"
        axes[1].text(
            w + max_val * 0.02,
            bar.get_y() + bar.get_height() / 2.0,
            f"{w:.2f} pp{tag}",
            va="center",
            ha="left",
            fontsize=7.6,
            color="#b83a14" if tag else "#2c3539",
            fontweight="bold" if tag else "normal",
        )

    loo_sum = verdict_result["loo_summary"]
    status_box = (
        f"Veredito final: {verdict_result['final_verdict']}\n"
        f"LOO sustentado: {loo_sum['n_sustained']}/{loo_sum['n_runs']}\n"
        f"Mudanças em B*: {loo_sum['n_bstar_changed']}/{loo_sum['n_runs']}"
    )
    axes[1].text(
        0.97,
        0.05,
        status_box,
        transform=axes[1].transAxes,
        ha="right",
        va="bottom",
        fontsize=8.2,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f4f8fb", edgecolor="#356b91", lw=0.9),
    )

    axes[1].set_yticks(y)
    axes[1].set_yticklabels(top["excluded_program"].tolist(), fontsize=8.0)
    max_val = float(top["max_abs_delta_gain_ipc_pct"].max()) if not top.empty else 1.0
    axes[1].set_xlim(0, max_val * 1.45 if max_val > 0 else 1.0)
    axes[1].set_xlabel("Máxima variação absoluta |ΔG(B)| no perfil (pontos percentuais)")
    axes[1].set_title(f"Top {top_n} Benchmarks Mais Influentes no LOO", color="#234f70")
    _clean_spines(axes[1])

    fig.suptitle("Análise de Estabilidade Leave-One-Out (35 Exclusões)", fontsize=12.5, fontweight="bold", y=1.02)
    fig.tight_layout()
    return _save_figure(fig, out_dir, "fig06_leave_one_out")


def generate_all_figures(
    curves_df: pd.DataFrame,
    paired_df: pd.DataFrame,
    gains_df: pd.DataFrame,
    eq_ipc_df: pd.DataFrame,
    eq_mpki_df: pd.DataFrame,
    mult_df: pd.DataFrame,
    warmcheck_df: pd.DataFrame,
    verdict_result: dict[str, Any],
    figures_dir: Path,
) -> list[Path]:
    """Gera todas as figuras (PNG 300 DPI + PDF vetorial) e retorna os arquivos criados."""
    _configure_style()
    saved: list[Path] = []
    saved.extend(plot_mpki_vs_budget(curves_df, figures_dir))
    saved.extend(plot_gain_ipc_and_bstar(gains_df, eq_ipc_df, figures_dir))
    saved.extend(plot_bstar_comparison(eq_ipc_df, eq_mpki_df, figures_dir))
    saved.extend(plot_profile_dispersion_and_mpki_gain(paired_df, gains_df, figures_dir))
    saved.extend(plot_extra_experiments(mult_df, warmcheck_df, figures_dir))
    saved.extend(
        plot_leave_one_out_stability(
            gains_df=gains_df,
            loo_df=verdict_result["loo_df"],
            loo_gains_df=verdict_result["loo_gains_df"],
            verdict_result=verdict_result,
            out_dir=figures_dir,
        )
    )
    return saved
