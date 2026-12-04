#!/usr/bin/env python3
"""Gera as quatro figuras de desempenho da versão 2.0 do pôster (poster/figures_v2/).

Mantém rigorosamente a paleta, a tipografia e o estilo sóbrio de poster/make_figures.py,
adicionando melhorias pontuais de legibilidade (300 DPI, linhas discretas dos limiares tau
na Figura 2, rótulos explícitos nas barras da Figura 3 e valores nos pontos da Figura 4).
"""
import csv
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-tp-ac3")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "poster/figures_v2"
BUDGETS = [1, 2, 4, 8, 16, 32, 64, 128]
PROFILES = ["regular", "dependente_de_dados", "grande_footprint"]
LABELS = {
    "regular": "Regular",
    "dependente_de_dados": "Dependente de dados",
    "grande_footprint": "Grande footprint",
}
COLORS = {
    "regular": "#356b91",
    "dependente_de_dados": "#c9652b",
    "grande_footprint": "#788891",
}


def load():
    with (ROOT / "results/profiles.csv").open(newline="") as f:
        profiles = {r["program"]: r["profile"] for r in csv.DictReader(f)}
    data = {}
    with (ROOT / "results/results.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            if r["predictor"] not in {"gshare", "tage"}:
                continue
            if r["kind"] not in {"main", "extra", "warmcheck"}:
                continue
            normal_warmup = 50_000_000 if r["suite"] == "spec17" else 20_000_000
            if int(r["warmup"]) != normal_warmup:
                continue
            key = (r["program"], r["predictor"], int(r["budget_kb"]))
            if key in data:
                raise SystemExit(f"Execução duplicada: {key}")
            r = dict(r)
            for field in ["mpki", "ipc", "storage_bits"]:
                r[field] = float(r[field])
            r["profile"] = profiles[r["program"]]
            data[key] = r
    expected = 35 * (2 * len(BUDGETS) + 2)
    if len(data) != expected:
        raise SystemExit(f"Esperava {expected} execuções de avaliação, encontrei {len(data)}")
    return profiles, data


def programs(profiles, profile):
    return sorted(p for p, value in profiles.items() if value == profile)


def mean_mpki(data, profiles, profile, predictor, budget):
    values = [data[(p, predictor, budget)]["mpki"] for p in programs(profiles, profile)]
    return float(np.mean(values))


def gain_ipc(data, profiles, profile, tage_budget, gshare_budget):
    ratios = [
        data[(p, "tage", tage_budget)]["ipc"] / data[(p, "gshare", gshare_budget)]["ipc"]
        for p in programs(profiles, profile)
    ]
    return 100.0 * (float(np.exp(np.mean(np.log(ratios)))) - 1.0)


def setup_axes(ax, xlabel, ylabel):
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", color="#d4dce1", linewidth=0.7, alpha=0.75)
    ax.spines[["top", "right"]].set_visible(False)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def figure1(data, profiles):
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.0), sharey=True)
    for ax, predictor, title in zip(axes, ["gshare", "tage"], ["GShare", "TAGE"]):
        for profile in PROFILES:
            values = [mean_mpki(data, profiles, profile, predictor, b) for b in BUDGETS]
            ax.plot(
                BUDGETS,
                values,
                marker="o",
                markersize=4.2,
                linewidth=1.9,
                color=COLORS[profile],
                label=LABELS[profile],
            )
        ax.set_xscale("log", base=2)
        ax.set_xticks(BUDGETS, [str(b) for b in BUDGETS])
        ax.set_title(title, color="#234f70", fontweight="bold")
        setup_axes(ax, "Orçamento nominal (KB, escala log₂)", "MPKI")
    axes[0].legend(frameon=False, loc="upper right", fontsize=9)
    save(fig, "fig1_mpki.png")


def figure2(data, profiles):
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.0), sharey=True)
    effective_ticks = [data[(programs(profiles, PROFILES[0])[0], "tage", b)]["storage_bits"] / 8192 for b in BUDGETS]

    for profile in PROFILES:
        gains = [gain_ipc(data, profiles, profile, b, b) for b in BUDGETS]
        effective = [data[(programs(profiles, profile)[0], "tage", b)]["storage_bits"] / 8192 for b in BUDGETS]
        for ax, xvalues in [(axes[0], BUDGETS), (axes[1], effective)]:
            ax.plot(
                xvalues,
                gains,
                marker="o",
                markersize=4.2,
                linewidth=1.9,
                color=COLORS[profile],
                label=LABELS[profile],
            )

    for ax, xlabel, right_x in [
        (axes[0], "Orçamento nominal (KB)", 148),
        (axes[1], "Armazenamento efetivo do TAGE (KB)", effective_ticks[-1] * 1.15),
    ]:
        ax.set_xscale("log", base=2)
        ax.axhline(0, color="#626b72", linewidth=0.9)
        for thr in (1, 2, 5):
            ax.axhline(thr, color="#9ba7af", linestyle="--", linewidth=0.9, alpha=0.85)
            ax.text(
                right_x,
                thr,
                f"τ={thr}%",
                va="center",
                ha="left",
                fontsize=7.8,
                color="#626b72",
                bbox=dict(facecolor="white", edgecolor="none", pad=0.6),
            )
        setup_axes(ax, xlabel + " (escala log₂)", "Ganho de IPC do TAGE (%)")

    axes[0].set_xticks(BUDGETS, [str(b) for b in BUDGETS])
    axes[0].set_xlim(0.8, 220)
    axes[1].set_xticks(effective_ticks, [f"{value:.2f}" for value in effective_ticks])
    axes[1].set_xlim(0.78, effective_ticks[-1] * 1.72)
    axes[0].legend(frameon=False, loc="upper right", fontsize=9)
    save(fig, "fig2_ganho_ipc.png")


def equilibrium(gains, threshold):
    for i, budget in enumerate(BUDGETS):
        if all(value >= threshold for value in gains[i:]):
            return budget
    return 256


def figure3(data, profiles):
    thresholds = [1, 2, 5]
    x = np.arange(len(PROFILES))
    width = 0.23
    fig, ax = plt.subplots(figsize=(11.4, 4.3))
    bar_colors = ["#9bb4c5", "#356b91", "#c9652b"]

    for j, threshold in enumerate(thresholds):
        values = []
        for profile in PROFILES:
            gains = [gain_ipc(data, profiles, profile, b, b) for b in BUDGETS]
            values.append(equilibrium(gains, threshold))
        bars = ax.bar(x + (j - 1) * width, values, width, label=f"τ = {threshold}%", color=bar_colors[j])
        for bar, val in zip(bars, values):
            lbl = ">128" if val == 256 else ("≤1" if val == 1 else str(val))
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                val * 1.16,
                lbl,
                ha="center",
                va="bottom",
                fontsize=8.2,
                fontweight="bold",
                color="#234f70" if val != 256 else "#626b72",
            )

    ax.set_yscale("log", base=2)
    ax.set_ylim(0.55, 620)
    ax.set_yticks(BUDGETS + [256], ["≤1"] + [str(b) for b in BUDGETS[1:]] + [">128"])
    ax.set_xticks(x, [LABELS[p] for p in PROFILES])
    setup_axes(ax, "Perfil e limiar de ganho persistente", "$B^*$ em KB (escala log₂)")
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.02))
    save(fig, "fig3_equilibrio.png")


def figure4(data, profiles):
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.0), sharey=True)
    for ax, budget in zip(axes, [64, 128]):
        for profile in PROFILES:
            multipliers = [2, 4]
            gains = [gain_ipc(data, profiles, profile, budget, budget * m) for m in multipliers]
            ax.plot(
                multipliers,
                gains,
                marker="o",
                markersize=6,
                linewidth=1.9,
                color=COLORS[profile],
                label=LABELS[profile],
            )
            for m, g in zip(multipliers, gains):
                dy = 7 if profile != "dependente_de_dados" else -12
                va = "bottom" if dy > 0 else "top"
                ax.annotate(
                    f"{g:.2f}%".replace(".", ","),
                    xy=(m, g),
                    xytext=(0, dy),
                    textcoords="offset points",
                    ha="center",
                    va=va,
                    fontsize=8.0,
                    color=COLORS[profile],
                    fontweight="bold",
                )
        ax.set_xticks([2, 4], ["2×", "4×"])
        ax.set_xlim(1.65, 4.35)
        ax.set_ylim(-0.3, 6.4)
        ax.axhline(0, color="#626b72", linewidth=0.9)
        ax.set_title(f"TAGE de {budget} KB", color="#234f70", fontweight="bold")
        setup_axes(ax, "Armazenamento do GShare, em múltiplos do TAGE", "Ganho de IPC do TAGE (%)")
    axes[0].legend(frameon=False, loc="center", bbox_to_anchor=(0.48, 0.42), fontsize=9)
    save(fig, "fig4_gshare_maior.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.labelsize": 10,
            "axes.titlesize": 12,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
        }
    )
    profiles, data = load()
    figure1(data, profiles)
    figure2(data, profiles)
    figure3(data, profiles)
    figure4(data, profiles)
    for path in sorted(OUT.glob("fig*.png")):
        print(f"{path.relative_to(ROOT)}: {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
