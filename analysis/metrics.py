"""Cálculo de métricas principais: MPKI, IPC, G(B), B*, B*_prim, GShare 2x/4x e warmcheck.

Implementa rigorosamente as definições congeladas em artigo/main.tex (Seção 3.3):
  - MPKI por perfil: média aritmética sobre os programas do perfil.
  - IPC por perfil: média geométrica sobre os programas do perfil.
  - Ganho de IPC G_P(B): média geométrica de (IPC_TAGE / IPC_GShare) menos 1.
  - Redução relativa de MPKI G^M_P(B): 1 - (mean_MPKI_TAGE / mean_MPKI_GShare).
  - Orçamento de equilíbrio B*_P(tau): menor B em {1..128} tal que G_P(B') >= tau
    para todo B' >= B.
  - Primeiro orçamento B*^{prim}_P(tau): menor B em {1..128} tal que G_P(B) >= tau.
  - Convenção conservadora para censura:
      <= 1 KB -> valor numérico 1 KB (log2 = 0)
       > 128 KB -> valor numérico 256 KB (log2 = 8)
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from analysis.config import (
    ALL_GSHARE_BUDGETS_KB,
    CENSORED_HIGH_KB,
    CENSORED_LOW_KB,
    GSHARE_MULTIPLIERS,
    MAIN_BUDGETS_KB,
    NORMAL_SIM,
    NORMAL_WARMUP,
    PROFILES,
    TAU_IPC,
    TAU_MPKI,
    WARMCHECK_BUDGET_KB,
    WARMCHECK_THRESHOLD_PCT,
)


def geometric_mean(values: np.ndarray | list[float]) -> float:
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        return float("nan")
    return float(np.exp(np.mean(np.log(arr))))


def extract_normal_eval(df: pd.DataFrame) -> pd.DataFrame:
    """Retorna apenas as execuções de avaliação (GShare e TAGE) com aquecimento normal."""
    mask = (
        df["predictor"].isin(["gshare", "tage"])
        & df["kind"].isin(["main", "extra", "warmcheck"])
        & df.apply(
            lambda r: (r["warmup"] == NORMAL_WARMUP[r["suite"]] and r["sim"] == NORMAL_SIM[r["suite"]]),
            axis=1,
        )
    )
    return df.loc[mask].copy()


def extract_bimodal_classify(df: pd.DataFrame) -> pd.DataFrame:
    """Retorna as 35 execuções do preditor bimodal de referência (8 KB)."""
    return df[(df["kind"] == "classify") & (df["predictor"] == "bimodal")].copy()


def format_b_star_label(raw_budget: int | None) -> tuple[int, str, float, str]:
    """Converte B* bruto em (valor_conservador_kb, rótulo, log2_b, censura)."""
    if raw_budget is None:
        return CENSORED_HIGH_KB, "> 128 KB", float(math.log2(CENSORED_HIGH_KB)), "high"
    if raw_budget <= CENSORED_LOW_KB:
        return CENSORED_LOW_KB, "<= 1 KB", float(math.log2(CENSORED_LOW_KB)), "low"
    return int(raw_budget), f"{int(raw_budget)} KB", float(math.log2(raw_budget)), "none"


def compute_equilibrium_for_curve(
    gains_by_budget: dict[int, float],
    tau: float,
    budgets: list[int] = MAIN_BUDGETS_KB,
) -> dict[str, Any]:
    """Calcula B* (persistente), B*_prim (primeiro acerto) e o conjunto S(tau)."""
    ordered_gains = [float(gains_by_budget[b]) for b in budgets]
    qualifying = [b for b, g in zip(budgets, ordered_gains) if g >= tau]

    raw_persistent = None
    for idx, b in enumerate(budgets):
        if all(g >= tau for g in ordered_gains[idx:]):
            raw_persistent = b
            break

    raw_first = qualifying[0] if qualifying else None

    b_kb, b_label, b_log2, b_cens = format_b_star_label(raw_persistent)
    p_kb, p_label, p_log2, p_cens = format_b_star_label(raw_first)

    return {
        "b_star_kb": b_kb,
        "b_star_label": b_label,
        "b_star_log2": b_log2,
        "b_star_censored": b_cens,
        "b_prim_kb": p_kb,
        "b_prim_label": p_label,
        "b_prim_log2": p_log2,
        "b_prim_censored": p_cens,
        "qualifying_budgets": qualifying,
        "qualifying_str": ",".join(str(b) for b in qualifying) if qualifying else "nenhum",
    }


def _iter_groups(df: pd.DataFrame, include_global: bool = True) -> list[tuple[str, pd.DataFrame]]:
    groups = [(p, df[df["profile"] == p]) for p in PROFILES if not df[df["profile"] == p].empty]
    if include_global and not df.empty:
        groups.append(("global", df))
    return groups


def compute_predictor_curves(
    eval_df: pd.DataFrame,
    bimodal_df: pd.DataFrame | None = None,
    include_global: bool = True,
) -> pd.DataFrame:
    """Agrega MPKI (média aritmética) e IPC (média geométrica) por perfil, preditor e orçamento."""
    frames = [eval_df]
    if bimodal_df is not None and not bimodal_df.empty:
        frames.append(bimodal_df)
    combined = pd.concat(frames, ignore_index=True)

    rows = []
    for group_name, gdf in _iter_groups(combined, include_global=include_global):
        for (pred, budget), sub in gdf.groupby(["predictor", "budget_kb"], sort=True):
            mpki_vals = sub["mpki"].to_numpy(dtype=float)
            ipc_vals = sub["ipc"].to_numpy(dtype=float)
            storage_bits = int(sub["storage_bits"].iloc[0])
            eff_ratio = float(sub["eff_ratio"].iloc[0])
            rows.append(
                {
                    "profile": group_name,
                    "n_programs": int(sub["program"].nunique()),
                    "predictor": pred,
                    "budget_kb": int(budget),
                    "storage_bits": storage_bits,
                    "eff_kb": round(storage_bits / 8192.0, 4),
                    "eff_ratio": round(eff_ratio, 4),
                    "mpki_mean": float(np.mean(mpki_vals)),
                    "mpki_std": float(np.std(mpki_vals, ddof=1)) if len(mpki_vals) > 1 else 0.0,
                    "mpki_median": float(np.median(mpki_vals)),
                    "mpki_q25": float(np.percentile(mpki_vals, 25)),
                    "mpki_q75": float(np.percentile(mpki_vals, 75)),
                    "ipc_geomean": geometric_mean(ipc_vals),
                    "ipc_median": float(np.median(ipc_vals)),
                    "ipc_min": float(np.min(ipc_vals)),
                    "ipc_max": float(np.max(ipc_vals)),
                }
            )
    return pd.DataFrame(rows).sort_values(["profile", "predictor", "budget_kb"]).reset_index(drop=True)


def compute_paired_program_gains(eval_df: pd.DataFrame, budgets: list[int] = MAIN_BUDGETS_KB) -> pd.DataFrame:
    """Computa ganho pareado (TAGE vs GShare de mesmo orçamento) por programa."""
    main = eval_df[eval_df["budget_kb"].isin(budgets)]
    gshare = main[main["predictor"] == "gshare"].set_index(["program", "budget_kb"])
    tage = main[main["predictor"] == "tage"].set_index(["program", "budget_kb"])

    joined = pd.merge(
        tage[["suite", "profile", "mpki", "ipc", "storage_bits", "eff_ratio"]],
        gshare[["mpki", "ipc", "storage_bits", "eff_ratio"]],
        left_index=True,
        right_index=True,
        suffixes=("_tage", "_gshare"),
        how="inner",
    ).reset_index()

    joined["ipc_ratio"] = joined["ipc_tage"] / joined["ipc_gshare"]
    joined["gain_ipc"] = joined["ipc_ratio"] - 1.0
    joined["gain_ipc_pct"] = 100.0 * joined["gain_ipc"]

    def _rel_mpki_red(row: pd.Series) -> float:
        mg = float(row["mpki_gshare"])
        mt = float(row["mpki_tage"])
        if mg == 0.0:
            return 0.0 if mt == 0.0 else float("-inf")
        return 1.0 - (mt / mg)

    joined["gain_mpki"] = joined.apply(_rel_mpki_red, axis=1)
    joined["gain_mpki_pct"] = 100.0 * joined["gain_mpki"]
    joined["eff_kb_tage"] = joined["storage_bits_tage"] / 8192.0
    return joined.sort_values(["profile", "program", "budget_kb"]).reset_index(drop=True)


def compute_profile_gains(
    eval_df: pd.DataFrame,
    include_global: bool = True,
    budgets: list[int] = MAIN_BUDGETS_KB,
) -> pd.DataFrame:
    """Calcula G_P(B) em IPC e redução relativa de MPKI G^M_P(B) por perfil e orçamento."""
    paired = compute_paired_program_gains(eval_df, budgets=budgets)
    rows = []
    for group_name, gdf in _iter_groups(paired, include_global=include_global):
        for budget in budgets:
            sub = gdf[gdf["budget_kb"] == budget]
            if sub.empty:
                continue
            ratios = sub["ipc_ratio"].to_numpy(dtype=float)
            g_ipc = geometric_mean(ratios) - 1.0

            mean_mpki_g = float(sub["mpki_gshare"].mean())
            mean_mpki_t = float(sub["mpki_tage"].mean())
            g_mpki = 0.0 if mean_mpki_g == 0.0 else 1.0 - (mean_mpki_t / mean_mpki_g)

            prog_gains_pct = sub["gain_ipc_pct"].to_numpy(dtype=float)
            finite_mpki_pct = sub["gain_mpki_pct"].replace([np.inf, -np.inf], np.nan).dropna().to_numpy(dtype=float)

            rows.append(
                {
                    "profile": group_name,
                    "n_programs": int(sub["program"].nunique()),
                    "budget_kb": int(budget),
                    "tage_eff_kb": round(float(sub["eff_kb_tage"].iloc[0]), 4),
                    "tage_eff_ratio": round(float(sub["eff_ratio_tage"].iloc[0]), 4),
                    "mpki_gshare_mean": mean_mpki_g,
                    "mpki_tage_mean": mean_mpki_t,
                    "ipc_gshare_geomean": geometric_mean(sub["ipc_gshare"].to_numpy(dtype=float)),
                    "ipc_tage_geomean": geometric_mean(sub["ipc_tage"].to_numpy(dtype=float)),
                    "gain_ipc": g_ipc,
                    "gain_ipc_pct": 100.0 * g_ipc,
                    "gain_ipc_prog_median_pct": float(np.median(prog_gains_pct)),
                    "gain_ipc_prog_q25_pct": float(np.percentile(prog_gains_pct, 25)),
                    "gain_ipc_prog_q75_pct": float(np.percentile(prog_gains_pct, 75)),
                    "gain_ipc_prog_min_pct": float(np.min(prog_gains_pct)),
                    "gain_ipc_prog_max_pct": float(np.max(prog_gains_pct)),
                    "gain_mpki": g_mpki,
                    "gain_mpki_pct": 100.0 * g_mpki,
                    "gain_mpki_prog_median_pct": float(np.median(finite_mpki_pct)) if finite_mpki_pct.size else float("nan"),
                }
            )
    return pd.DataFrame(rows).sort_values(["profile", "budget_kb"]).reset_index(drop=True)


def compute_equilibrium_table(
    gains_df: pd.DataFrame,
    metric: str = "ipc",
    taus: list[float] | None = None,
    budgets: list[int] = MAIN_BUDGETS_KB,
) -> pd.DataFrame:
    """Computa B* e B*_prim para cada perfil (e global) e cada limiar tau."""
    if metric not in ("ipc", "mpki"):
        raise ValueError(f"Métrica inválida: {metric}")
    col = "gain_ipc" if metric == "ipc" else "gain_mpki"
    tau_list = taus if taus is not None else (TAU_IPC if metric == "ipc" else TAU_MPKI)

    rows = []
    for profile, grp in gains_df.groupby("profile", sort=False):
        n_progs = int(grp["n_programs"].iloc[0])
        curve = {int(r["budget_kb"]): float(r[col]) for _, r in grp.iterrows()}
        for tau in tau_list:
            eq = compute_equilibrium_for_curve(curve, tau=tau, budgets=budgets)
            rows.append(
                {
                    "metric": metric,
                    "profile": profile,
                    "n_programs": n_progs,
                    "tau": tau,
                    "tau_pct": round(100.0 * tau, 2),
                    **eq,
                }
            )
    return pd.DataFrame(rows)


def compute_per_program_equilibrium(
    eval_df: pd.DataFrame,
    budgets: list[int] = MAIN_BUDGETS_KB,
) -> pd.DataFrame:
    """Calcula B* e B*_prim individualmente para cada um dos 35 programas (IPC e MPKI)."""
    paired = compute_paired_program_gains(eval_df, budgets=budgets)
    rows = []
    for (prog, suite, profile), grp in paired.groupby(["program", "suite", "profile"], sort=True):
        ipc_curve = {int(r["budget_kb"]): float(r["gain_ipc"]) for _, r in grp.iterrows()}
        mpki_curve = {int(r["budget_kb"]): float(r["gain_mpki"]) for _, r in grp.iterrows()}
        for metric, curve, taus in [("ipc", ipc_curve, TAU_IPC), ("mpki", mpki_curve, TAU_MPKI)]:
            for tau in taus:
                eq = compute_equilibrium_for_curve(curve, tau=tau, budgets=budgets)
                rows.append(
                    {
                        "program": prog,
                        "suite": suite,
                        "profile": profile,
                        "metric": metric,
                        "tau": tau,
                        "tau_pct": round(100.0 * tau, 2),
                        "gain_at_128kb_pct": round(100.0 * curve[max(budgets)], 4),
                        **eq,
                    }
                )
    return pd.DataFrame(rows)


def compute_gshare_multiplier_comparison(
    eval_df: pd.DataFrame,
    tage_budgets: list[int] = MAIN_BUDGETS_KB,
    multipliers: list[int] = GSHARE_MULTIPLIERS,
    include_global: bool = True,
) -> pd.DataFrame:
    """Compara TAGE(B) contra GShare(m * B) para m em {2, 4} (inclui GShare 256/512 KB)."""
    gshare_all = eval_df[eval_df["predictor"] == "gshare"].set_index(["program", "budget_kb"])
    tage_all = eval_df[eval_df["predictor"] == "tage"].set_index(["program", "budget_kb"])
    available_gshare = set(ALL_GSHARE_BUDGETS_KB)

    rows = []
    for b_tage in tage_budgets:
        for mult in multipliers:
            b_gshare = b_tage * mult
            if b_gshare not in available_gshare:
                continue
            t_sub = tage_all.xs(b_tage, level="budget_kb")[["suite", "profile", "mpki", "ipc"]]
            g_sub = gshare_all.xs(b_gshare, level="budget_kb")[["mpki", "ipc"]]
            joined = pd.merge(
                t_sub,
                g_sub,
                left_index=True,
                right_index=True,
                suffixes=("_tage", "_gshare"),
                how="inner",
            ).reset_index()

            for group_name, gdf in _iter_groups(joined, include_global=include_global):
                ratios = (gdf["ipc_tage"] / gdf["ipc_gshare"]).to_numpy(dtype=float)
                g_ipc = geometric_mean(ratios) - 1.0
                m_g = float(gdf["mpki_gshare"].mean())
                m_t = float(gdf["mpki_tage"].mean())
                g_mpki = 0.0 if m_g == 0.0 else 1.0 - (m_t / m_g)
                rows.append(
                    {
                        "profile": group_name,
                        "n_programs": int(gdf["program"].nunique()),
                        "tage_budget_kb": int(b_tage),
                        "gshare_multiplier": int(mult),
                        "gshare_budget_kb": int(b_gshare),
                        "uses_extra_gshare": bool(b_gshare > max(MAIN_BUDGETS_KB)),
                        "mpki_tage_mean": m_t,
                        "mpki_gshare_mean": m_g,
                        "gain_mpki": g_mpki,
                        "gain_mpki_pct": 100.0 * g_mpki,
                        "gain_ipc": g_ipc,
                        "gain_ipc_pct": 100.0 * g_ipc,
                        "tage_wins_ipc": bool(g_ipc > 0.0),
                        "tage_wins_mpki": bool(g_mpki > 0.0),
                    }
                )
    return pd.DataFrame(rows).sort_values(
        ["profile", "tage_budget_kb", "gshare_multiplier"]
    ).reset_index(drop=True)


def compute_warmcheck_analysis(
    df: pd.DataFrame,
    threshold_pct: float = WARMCHECK_THRESHOLD_PCT,
) -> pd.DataFrame:
    """Analisa os 4 pares do experimento extra de aquecimento dobrado no TAGE de 128 KB."""
    wc = df[(df["kind"] == "warmcheck") & (df["predictor"] == "tage") & (df["budget_kb"] == WARMCHECK_BUDGET_KB)]
    rows = []
    for (program, suite, sim), grp in wc.groupby(["program", "suite", "sim"], sort=True):
        grp_s = grp.sort_values("warmup")
        if len(grp_s) != 2:
            continue
        base = grp_s.iloc[0]
        doubled = grp_s.iloc[1]
        m0, m1 = float(base["mpki"]), float(doubled["mpki"])
        i0, i1 = float(base["ipc"]), float(doubled["ipc"])
        if m0 == 0.0:
            mpki_change_pct = 0.0 if m1 == 0.0 else float("inf")
        else:
            mpki_change_pct = 100.0 * (m1 - m0) / m0
        ipc_change_pct = 100.0 * (i1 - i0) / i0 if i0 != 0.0 else 0.0
        exceeds = bool(abs(mpki_change_pct) > threshold_pct)
        rows.append(
            {
                "program": program,
                "suite": suite,
                "profile": str(base["profile"]) if "profile" in base else "",
                "sim": int(sim),
                "warmup_base": int(base["warmup"]),
                "warmup_doubled": int(doubled["warmup"]),
                "mpki_base": m0,
                "mpki_doubled": m1,
                "mpki_diff": m1 - m0,
                "mpki_change_pct": mpki_change_pct,
                "ipc_base": i0,
                "ipc_doubled": i1,
                "ipc_change_pct": ipc_change_pct,
                "threshold_pct": threshold_pct,
                "exceeds_threshold": exceeds,
                "status": "ACIMA DO LIMITE" if exceeds else "ok",
            }
        )
    return pd.DataFrame(rows)
