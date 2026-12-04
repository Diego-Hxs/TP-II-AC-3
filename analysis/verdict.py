"""Motor do veredito congelado da hipótese, análise Leave-One-Out (LOO) e robustez.

Implementa integralmente a Seção 3.3 de artigo/main.tex:
  1. Distância entre perfis A e C em degraus de orçamento:
       d_tau(A, C) = log2(B*_C(tau)) - log2(B*_A(tau))
     com convenção conservadora (<= 1 KB -> 1 KB; > 128 KB -> 256 KB).
  2. Diferença relevante: |d_tau(A, C)| >= 2 degraus (fator >= 4x).
  3. Veredito da hipótese:
     - SUSTENTADA: para todo tau em {1%, 2%, 5%}, existe ao menos um par de perfis
       com diferença relevante (>= 2 degraus) mantendo a MESMA ordenação em todos os
       valores de tau, E essa conclusão se mantém ao excluir 1 programa por vez (LOO).
     - REJEITADA: para todo tau, todos os pares de perfis distam no máximo 1 degrau.
     - INCONCLUSIVA: demais casos (ex.: diferença apenas em parte dos taus, inversão
       de ordenação entre taus, ou quebra na verificação LOO).
  4. Verificações de robustez (reportadas sem alterar o veredito principal):
     - B*_prim (primeiro orçamento que atinge tau);
     - Critério em MPKI (tau_M em {5%, 10%, 20%});
     - Apenas programas SPEC CPU2017;
     - Demais combinações da grade de percentis de classificação que mantêm >= 4
       programas em cada perfil (results/thresholds.json).
"""
from __future__ import annotations

import itertools
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from analysis.config import (
    DEFAULT_THRESHOLDS_JSON,
    MAIN_BUDGETS_KB,
    MIN_PROFILE_SIZE,
    PROFILES,
    REJECT_MAX_STEP_DIFF,
    RELEVANT_STEP_DIFF,
    TAU_IPC,
    TAU_MPKI,
)
from analysis.metrics import compute_equilibrium_table, compute_profile_gains


def evaluate_criterion(
    eq_df: pd.DataFrame,
    taus: list[float],
    use_prim: bool = False,
    min_profile_size: int | None = MIN_PROFILE_SIZE,
) -> dict[str, Any]:
    """Aplica o critério congelado de distância em degraus e ordenação entre perfis."""
    sub = eq_df[eq_df["profile"].isin(PROFILES)].copy()
    if min_profile_size is not None:
        eligible = sorted(sub[sub["n_programs"] >= min_profile_size]["profile"].unique())
        excluded = sorted(sub[sub["n_programs"] < min_profile_size]["profile"].unique())
    else:
        eligible = sorted(sub["profile"].unique())
        excluded = []

    log2_col = "b_prim_log2" if use_prim else "b_star_log2"
    label_col = "b_prim_label" if use_prim else "b_star_label"
    kb_col = "b_prim_kb" if use_prim else "b_star_kb"

    # Mapa (profile, tau) -> (log2, kb, label)
    lookup: dict[tuple[str, float], tuple[float, int, str]] = {}
    for _, r in sub[sub["profile"].isin(eligible)].iterrows():
        lookup[(str(r["profile"]), float(r["tau"]))] = (
            float(r[log2_col]),
            int(r[kb_col]),
            str(r[label_col]),
        )

    if len(eligible) < 2:
        return {
            "eligible_profiles": eligible,
            "excluded_profiles": excluded,
            "per_tau": {},
            "consistent_relevant_pairs": [],
            "order_reversals": [],
            "max_step_diff_by_tau": {},
            "base_verdict": "INCONCLUSIVA",
            "reason": "Menos de dois perfis elegíveis para comparação.",
        }

    per_tau: dict[str, Any] = {}
    max_step_diff_by_tau: dict[str, float] = {}

    for tau in taus:
        tau_key = f"{round(100.0 * tau, 2):g}%"
        pair_details = []
        max_abs_diff = 0.0
        for p1, p2 in itertools.combinations(eligible, 2):
            l1, k1, lab1 = lookup[(p1, tau)]
            l2, k2, lab2 = lookup[(p2, tau)]
            diff = l2 - l1  # positivo => B*(p1) < B*(p2)
            abs_diff = abs(diff)
            max_abs_diff = max(max_abs_diff, abs_diff)
            if diff > 0:
                smaller, larger = p1, p2
            elif diff < 0:
                smaller, larger = p2, p1
            else:
                smaller, larger = p1, p2
            pair_details.append(
                {
                    "profile_a": p1,
                    "profile_b": p2,
                    "b_a_kb": k1,
                    "b_b_kb": k2,
                    "b_a_label": lab1,
                    "b_b_label": lab2,
                    "signed_step_diff_b_minus_a": round(diff, 4),
                    "abs_step_diff": round(abs_diff, 4),
                    "relevant": bool(abs_diff >= RELEVANT_STEP_DIFF),
                    "ordering": f"{smaller} < {larger}" if diff != 0 else f"{p1} == {p2}",
                }
            )
        max_step_diff_by_tau[tau_key] = round(max_abs_diff, 4)
        per_tau[tau_key] = {
            "tau": tau,
            "max_abs_step_diff": round(max_abs_diff, 4),
            "has_relevant_pair": bool(max_abs_diff >= RELEVANT_STEP_DIFF),
            "all_within_one_step": bool(max_abs_diff <= REJECT_MAX_STEP_DIFF),
            "pairs": pair_details,
        }

    # Pares ordenados (A, C) com B*_C(tau) - B*_A(tau) >= 2 degraus para TODOS os tau
    consistent_relevant_pairs = []
    for p_low, p_high in itertools.permutations(eligible, 2):
        diffs = [lookup[(p_high, tau)][0] - lookup[(p_low, tau)][0] for tau in taus]
        if all(d >= RELEVANT_STEP_DIFF for d in diffs):
            consistent_relevant_pairs.append(
                {
                    "lower_budget_profile": p_low,
                    "higher_budget_profile": p_high,
                    "step_diffs_by_tau": {
                        f"{round(100.0 * tau, 2):g}%": round(d, 4) for tau, d in zip(taus, diffs)
                    },
                    "min_step_diff": round(min(diffs), 4),
                }
            )

    # Verifica se algum par relevante inverte de sinal entre valores de tau
    order_reversals = []
    for p1, p2 in itertools.combinations(eligible, 2):
        signs = [
            int(np.sign(lookup[(p2, tau)][0] - lookup[(p1, tau)][0]))
            for tau in taus
            if abs(lookup[(p2, tau)][0] - lookup[(p1, tau)][0]) >= RELEVANT_STEP_DIFF
        ]
        if 1 in signs and -1 in signs:
            order_reversals.append(f"{p1} vs {p2}")

    all_within_one = all(v["all_within_one_step"] for v in per_tau.values())
    if consistent_relevant_pairs:
        base_verdict = "SUSTENTADA_BASE"
        reason = (
            f"{len(consistent_relevant_pairs)} par(es) de perfis mantêm distância >= "
            f"{RELEVANT_STEP_DIFF} degraus com ordenação consistente em todos os valores de tau."
        )
    elif all_within_one:
        base_verdict = "REJEITADA"
        reason = (
            f"Todos os pares de perfis distam no máximo {REJECT_MAX_STEP_DIFF} degrau "
            "em todos os valores de tau."
        )
    else:
        base_verdict = "INCONCLUSIVA"
        reason = (
            "Não houve par de perfis com diferença relevante (>= 2 degraus) e mesma ordenação "
            "em todos os valores de tau, nem proximidade <= 1 degrau em todos os casos."
        )

    return {
        "eligible_profiles": eligible,
        "excluded_profiles": excluded,
        "per_tau": per_tau,
        "consistent_relevant_pairs": consistent_relevant_pairs,
        "order_reversals": order_reversals,
        "max_step_diff_by_tau": max_step_diff_by_tau,
        "base_verdict": base_verdict,
        "reason": reason,
    }


def run_leave_one_out(
    eval_df: pd.DataFrame,
    full_gains_df: pd.DataFrame,
    full_eq_ipc_df: pd.DataFrame,
    full_base_eval: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Reexecuta G(B), B*, tau e veredito removendo 1 dos 35 programas por vez.

    Conforme artigo/main.tex (Seção 3.3), o mínimo de 4 programas por perfil NÃO
    se aplica durante o leave-one-out.
    """
    programs = sorted(eval_df["program"].unique())
    full_bstar_map = {
        (r["profile"], float(r["tau"])): int(r["b_star_kb"])
        for _, r in full_eq_ipc_df[full_eq_ipc_df["profile"].isin(PROFILES)].iterrows()
    }
    full_gain_map = {
        (r["profile"], int(r["budget_kb"])): float(r["gain_ipc_pct"])
        for _, r in full_gains_df[full_gains_df["profile"].isin(PROFILES)].iterrows()
    }
    full_pairs = {
        (p["lower_budget_profile"], p["higher_budget_profile"])
        for p in full_base_eval["consistent_relevant_pairs"]
    }

    loo_rows = []
    loo_gain_records = []

    for prog in programs:
        prog_meta = eval_df[eval_df["program"] == prog].iloc[0]
        prog_profile = str(prog_meta["profile"])
        prog_suite = str(prog_meta["suite"])

        sub_df = eval_df[eval_df["program"] != prog]
        gains_loo = compute_profile_gains(sub_df, include_global=True)
        eq_ipc_loo = compute_equilibrium_table(gains_loo, metric="ipc", taus=TAU_IPC)
        ev_loo = evaluate_criterion(eq_ipc_loo, taus=TAU_IPC, use_prim=False, min_profile_size=None)

        # Medir distorção no perfil do programa removido
        max_delta_g_pct = 0.0
        for _, gr in gains_loo[gains_loo["profile"] == prog_profile].iterrows():
            b = int(gr["budget_kb"])
            g_pct = float(gr["gain_ipc_pct"])
            delta = abs(g_pct - full_gain_map[(prog_profile, b)])
            max_delta_g_pct = max(max_delta_g_pct, delta)
            loo_gain_records.append(
                {
                    "excluded_program": prog,
                    "profile": prog_profile,
                    "budget_kb": b,
                    "gain_ipc_pct_loo": g_pct,
                    "gain_ipc_pct_full": full_gain_map[(prog_profile, b)],
                    "delta_gain_ipc_pct": g_pct - full_gain_map[(prog_profile, b)],
                }
            )

        # Checar mudanças de B* no perfil afetado
        changed_bstars = []
        bstar_snapshot: dict[str, str] = {}
        for _, er in eq_ipc_loo[eq_ipc_loo["profile"] == prog_profile].iterrows():
            tau = float(er["tau"])
            tau_key = f"{round(100.0 * tau, 2):g}%"
            bstar_snapshot[f"bstar_profile_tau_{tau_key}"] = str(er["b_star_label"])
            if int(er["b_star_kb"]) != full_bstar_map[(prog_profile, tau)]:
                changed_bstars.append(f"tau={tau_key}:{er['b_star_label']}")

        loo_pairs = {
            (p["lower_budget_profile"], p["higher_budget_profile"])
            for p in ev_loo["consistent_relevant_pairs"]
        }
        preserves_base_verdict = ev_loo["base_verdict"] == full_base_eval["base_verdict"]
        preserves_exact_pair = bool(full_pairs & loo_pairs) if full_pairs else preserves_base_verdict

        loo_rows.append(
            {
                "excluded_program": prog,
                "suite": prog_suite,
                "profile": prog_profile,
                "base_verdict_loo": ev_loo["base_verdict"],
                "preserves_base_verdict": preserves_base_verdict,
                "preserves_same_ordered_pair": preserves_exact_pair,
                "n_consistent_pairs": len(loo_pairs),
                "consistent_pairs": "; ".join(f"{a} < {b}" for a, b in sorted(loo_pairs)) or "nenhum",
                "bstar_changed": bool(changed_bstars),
                "bstar_changes": "; ".join(changed_bstars) if changed_bstars else "nenhuma",
                "max_abs_delta_gain_ipc_pct": round(max_delta_g_pct, 4),
                **bstar_snapshot,
            }
        )

    loo_df = pd.DataFrame(loo_rows)
    loo_gains_df = pd.DataFrame(loo_gain_records)

    n_total = len(loo_df)
    n_sustain = int((loo_df["base_verdict_loo"] == "SUSTENTADA_BASE").sum())
    n_preserve = int(loo_df["preserves_base_verdict"].sum())
    n_bstar_changed = int(loo_df["bstar_changed"].sum())
    breakers = loo_df[~loo_df["preserves_base_verdict"]]["excluded_program"].tolist()
    bstar_shifters = loo_df[loo_df["bstar_changed"]]["excluded_program"].tolist()
    most_influential = loo_df.sort_values("max_abs_delta_gain_ipc_pct", ascending=False).head(5)[
        ["excluded_program", "profile", "max_abs_delta_gain_ipc_pct", "bstar_changes", "base_verdict_loo"]
    ].to_dict(orient="records")

    summary = {
        "n_runs": n_total,
        "n_sustained": n_sustain,
        "n_preserves_base_verdict": n_preserve,
        "all_sustained": bool(n_sustain == n_total),
        "all_preserve_base_verdict": bool(n_preserve == n_total),
        "all_preserve_same_ordered_pair": bool(loo_df["preserves_same_ordered_pair"].all()),
        "n_bstar_changed": n_bstar_changed,
        "verdict_breakers": breakers,
        "bstar_shifters": bstar_shifters,
        "max_abs_delta_gain_ipc_pct": round(float(loo_df["max_abs_delta_gain_ipc_pct"].max()), 4),
        "top_influential_programs": most_influential,
    }
    return loo_df, loo_gains_df, summary


def _percentile_linear(values: list[float], p: float) -> float:
    """Replica exatamente scripts/classify.py:percentile (interpolação linear)."""
    v = sorted(values)
    k = (len(v) - 1) * p / 100.0
    lo = int(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def run_classification_grid_robustness(
    eval_df: pd.DataFrame,
    profiles_df: pd.DataFrame,
    thresholds_path: Path = DEFAULT_THRESHOLDS_JSON,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Testa todas as combinações alternativas de percentis da grade com >= 4 programas/perfil."""
    if not thresholds_path.exists() or not {"F", "H", "M_ref"}.issubset(profiles_df.columns):
        return pd.DataFrame(), {"available": False, "reason": "thresholds.json ou F/H/M_ref ausentes."}

    thr_data = json.loads(thresholds_path.read_text(encoding="utf-8"))
    alternatives = thr_data.get("alternativas_robustez", [])
    if not alternatives:
        return pd.DataFrame(), {"available": False, "reason": "Sem alternativas em thresholds.json."}

    f_vals = profiles_df["F"].astype(float).tolist()
    h_vals = profiles_df["H"].astype(float).tolist()
    m_vals = profiles_df["M_ref"].astype(float).tolist()

    # Evitar reprocessar partições idênticas de programas mantendo contagem real das combinações
    partition_cache: dict[tuple[tuple[str, str], ...], dict[str, Any]] = {}
    rows = []
    for alt in alternatives:
        pf, ph, pm = int(alt["pct_F"]), int(alt["pct_H"]), int(alt["pct_M"])
        fmin = _percentile_linear(f_vals, pf)
        hmin = _percentile_linear(h_vals, ph)
        mmin = _percentile_linear(m_vals, pm)

        new_map = {}
        for _, r in profiles_df.iterrows():
            if float(r["F"]) >= fmin:
                new_map[r["program"]] = "grande_footprint"
            elif float(r["H"]) >= hmin and float(r["M_ref"]) >= mmin:
                new_map[r["program"]] = "dependente_de_dados"
            else:
                new_map[r["program"]] = "regular"

        part_key = tuple(sorted(new_map.items()))
        if part_key not in partition_cache:
            tmp_df = eval_df.copy()
            tmp_df["profile"] = tmp_df["program"].map(new_map)
            g_alt = compute_profile_gains(tmp_df, include_global=False)
            eq_alt = compute_equilibrium_table(g_alt, metric="ipc", taus=TAU_IPC)
            ev_alt = evaluate_criterion(eq_alt, taus=TAU_IPC, use_prim=False, min_profile_size=MIN_PROFILE_SIZE)
            partition_cache[part_key] = ev_alt
        ev_alt = partition_cache[part_key]

        sizes = {p: list(new_map.values()).count(p) for p in PROFILES}
        rows.append(
            {
                "pct_F": pf,
                "pct_H": ph,
                "pct_M": pm,
                "n_grande_footprint": sizes["grande_footprint"],
                "n_dependente_de_dados": sizes["dependente_de_dados"],
                "n_regular": sizes["regular"],
                "base_verdict": ev_alt["base_verdict"],
                "consistent_pairs": "; ".join(
                    f"{p['lower_budget_profile']} < {p['higher_budget_profile']}"
                    for p in ev_alt["consistent_relevant_pairs"]
                ) or "nenhum",
            }
        )

    grid_df = pd.DataFrame(rows)
    counts = grid_df["base_verdict"].value_counts().to_dict()
    summary = {
        "available": True,
        "n_combinations": len(grid_df),
        "n_unique_partitions": len(partition_cache),
        "verdict_counts": {str(k): int(v) for k, v in counts.items()},
        "all_sustained_base": bool((grid_df["base_verdict"] == "SUSTENTADA_BASE").all()),
    }
    return grid_df, summary


def evaluate_hypothesis_and_robustness(
    eval_df: pd.DataFrame,
    profiles_df: pd.DataFrame,
    full_gains_df: pd.DataFrame,
    eq_ipc_df: pd.DataFrame,
    eq_mpki_df: pd.DataFrame,
    warmcheck_df: pd.DataFrame,
    thresholds_path: Path = DEFAULT_THRESHOLDS_JSON,
) -> dict[str, Any]:
    """Executa o veredito oficial, o LOO completo e todas as verificações de robustez."""
    # 1. Critério principal (IPC, B* persistente, perfis com >= 4 programas)
    base_eval = evaluate_criterion(eq_ipc_df, taus=TAU_IPC, use_prim=False, min_profile_size=MIN_PROFILE_SIZE)

    # 2. Leave-One-Out (35 programas)
    loo_df, loo_gains_df, loo_summary = run_leave_one_out(
        eval_df=eval_df,
        full_gains_df=full_gains_df,
        full_eq_ipc_df=eq_ipc_df,
        full_base_eval=base_eval,
    )

    # 3. Veredito final congelado (Seção 3.3)
    if base_eval["base_verdict"] == "SUSTENTADA_BASE" and loo_summary["all_sustained"]:
        final_verdict = "SUSTENTADA"
        final_reason = (
            "Hipótese CORROBORADA (SUSTENTADA): há diferença relevante (>= 2 degraus de orçamento, "
            "fator >= 4x) com ordenação consistente entre perfis para todos os limiares tau em "
            "{1%, 2%, 5%}, e a conclusão se mantém em todas as 35 exclusões leave-one-out."
        )
    elif base_eval["base_verdict"] == "REJEITADA":
        final_verdict = "REJEITADA"
        final_reason = (
            "Hipótese REFUTADA (REJEITADA): para todos os limiares tau em {1%, 2%, 5%}, todos os "
            "perfis elegíveis distam no máximo 1 degrau de orçamento entre si."
        )
    else:
        final_verdict = "INCONCLUSIVA"
        if base_eval["base_verdict"] == "SUSTENTADA_BASE" and not loo_summary["all_sustained"]:
            final_reason = (
                "Hipótese INCONCLUSIVA: o critério principal foi atendido no conjunto completo, "
                f"mas falhou no leave-one-out ao remover {loo_summary['verdict_breakers']}."
            )
        else:
            final_reason = f"Hipótese INCONCLUSIVA: {base_eval['reason']}"

    # 4. Verificação do pressuposto de discretização (defasagem efetivo vs nominal < 2 degraus)
    tage_rows = eval_df[eval_df["predictor"] == "tage"]
    min_eff = float(tage_rows["eff_ratio"].min()) if not tage_rows.empty else 1.0
    max_gap_steps = abs(math.log2(min_eff)) if min_eff > 0 else float("inf")
    discretization_check = {
        "min_eff_ratio_tage": round(min_eff, 4),
        "max_gap_pct": round((1.0 - min_eff) * 100.0, 2),
        "max_gap_budget_steps": round(max_gap_steps, 4),
        "margin_budget_steps": RELEVANT_STEP_DIFF,
        "within_margin": bool(max_gap_steps < RELEVANT_STEP_DIFF),
    }

    # 5. Verificações de robustez (sem alterar o veredito principal)
    rob_bprim = evaluate_criterion(eq_ipc_df, taus=TAU_IPC, use_prim=True, min_profile_size=MIN_PROFILE_SIZE)
    rob_mpki = evaluate_criterion(eq_mpki_df, taus=TAU_MPKI, use_prim=False, min_profile_size=MIN_PROFILE_SIZE)

    spec_df = eval_df[eval_df["suite"] == "spec17"]
    gains_spec = compute_profile_gains(spec_df, include_global=True)
    eq_spec = compute_equilibrium_table(gains_spec, metric="ipc", taus=TAU_IPC)
    rob_spec = evaluate_criterion(eq_spec, taus=TAU_IPC, use_prim=False, min_profile_size=MIN_PROFILE_SIZE)

    grid_df, rob_grid = run_classification_grid_robustness(
        eval_df=eval_df,
        profiles_df=profiles_df,
        thresholds_path=thresholds_path,
    )

    warmcheck_failures = (
        warmcheck_df[warmcheck_df["exceeds_threshold"]]["program"].tolist()
        if not warmcheck_df.empty
        else []
    )

    return {
        "final_verdict": final_verdict,
        "final_reason": final_reason,
        "primary_criterion": base_eval,
        "discretization_check": discretization_check,
        "loo_summary": loo_summary,
        "loo_df": loo_df,
        "loo_gains_df": loo_gains_df,
        "robustness": {
            "b_prim_ipc": rob_bprim,
            "mpki_criterion": rob_mpki,
            "spec17_only": {
                **rob_spec,
                "profile_counts": {
                    str(k): int(v)
                    for k, v in spec_df[["program", "profile"]].drop_duplicates()["profile"].value_counts().items()
                },
            },
            "classification_grid": rob_grid,
        },
        "robustness_grid_df": grid_df,
        "robustness_spec_eq_df": eq_spec,
        "warmcheck_summary": {
            "n_pairs": int(len(warmcheck_df)),
            "n_exceeds_threshold": len(warmcheck_failures),
            "exceeding_programs": warmcheck_failures,
            "max_abs_change_pct": round(float(warmcheck_df["mpki_change_pct"].abs().max()), 4)
            if not warmcheck_df.empty
            else 0.0,
        },
    }
