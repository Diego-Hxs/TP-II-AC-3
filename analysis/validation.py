"""Validação rigorosa de integridade do CSV consolidado de resultados.

Audita o arquivo unificado (ex.: results/results.csv ou results/mock_results.csv)
antes de qualquer cálculo estatístico, verificando:
  - cabeçalho exato da Seção 6 do README;
  - tipos numéricos, ausência de NaN/Inf e domínios válidos;
  - unicidade de job_id e chaves experimentais;
  - cobertura completa dos 35 programas (20 SPEC17 + 15 server), perfis e 669 jobs;
  - consistência interna de MPKI, IPC, storage_bits <= budget_kb * 8192 e eff_ratio;
  - pares de warmcheck (TAGE 128 KB 50M vs 100M) e extras (GShare 256/512 KB).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from analysis.config import (
    ALL_GSHARE_BUDGETS_KB,
    CLASSIFY_BUDGET_KB,
    DEFAULT_JOBS_CSV,
    DEFAULT_PROFILES_CSV,
    DEFAULT_SELECTED_CSV,
    EXPECTED_SUITE_COUNTS,
    EXPECTED_TOTAL_JOBS,
    EXPECTED_TOTAL_PROGRAMS,
    EXTRA_GSHARE_BUDGETS_KB,
    MAIN_BUDGETS_KB,
    NORMAL_SIM,
    NORMAL_WARMUP,
    NUMERIC_COLUMNS,
    PROFILES,
    REQUIRED_COLUMNS,
    VALID_KINDS,
    VALID_PREDICTORS,
    VALID_SUITES,
    WARMCHECK_BUDGET_KB,
    WARMCHECK_EXPECTED_PAIRS,
)


@dataclass
class ValidationReport:
    input_path: str
    passed: bool
    n_rows: int
    n_programs: int
    suite_counts: dict[str, int] = field(default_factory=dict)
    profile_counts: dict[str, int] = field(default_factory=dict)
    kind_counts: dict[str, int] = field(default_factory=dict)
    predictor_budgets: dict[str, list[int]] = field(default_factory=dict)
    max_discretization_gap_pct: float = 0.0
    min_eff_ratio_tage: float = 1.0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_path": self.input_path,
            "passed": self.passed,
            "n_rows": self.n_rows,
            "n_programs": self.n_programs,
            "suite_counts": self.suite_counts,
            "profile_counts": self.profile_counts,
            "kind_counts": self.kind_counts,
            "predictor_budgets": self.predictor_budgets,
            "max_discretization_gap_pct": round(self.max_discretization_gap_pct, 4),
            "min_eff_ratio_tage": round(self.min_eff_ratio_tage, 6),
            "errors": self.errors,
            "warnings": self.warnings,
        }


def load_and_validate(
    csv_path: Path,
    profiles_path: Path = DEFAULT_PROFILES_CSV,
    selected_path: Path = DEFAULT_SELECTED_CSV,
    jobs_path: Path = DEFAULT_JOBS_CSV,
    strict: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, ValidationReport]:
    """Carrega resultados + perfis, audita integridade e retorna (df, profiles_df, report)."""
    errors: list[str] = []
    warnings: list[str] = []

    if not csv_path.exists():
        raise FileNotFoundError(f"Arquivo de resultados não encontrado: {csv_path}")
    if not profiles_path.exists():
        raise FileNotFoundError(f"Arquivo de perfis não encontrado: {profiles_path}")

    df = pd.read_csv(csv_path)
    profiles_df = pd.read_csv(profiles_path)

    # 1. Verificação de colunas obrigatórias e ordem exata
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    extra_cols = [c for c in df.columns if c not in REQUIRED_COLUMNS]
    if missing_cols:
        errors.append(f"Colunas obrigatórias ausentes: {missing_cols}")
    if extra_cols:
        warnings.append(f"Colunas extras inesperadas presentes: {extra_cols}")
    if not missing_cols and not extra_cols and list(df.columns) != REQUIRED_COLUMNS:
        warnings.append("Ordem das colunas difere do formato padrão da Seção 6 do README.")

    if missing_cols:
        report = ValidationReport(
            input_path=str(csv_path),
            passed=False,
            n_rows=len(df),
            n_programs=0,
            errors=errors,
            warnings=warnings,
        )
        if strict:
            raise ValueError("Falha na validação de schema: " + "; ".join(errors))
        return df, profiles_df, report

    # 2. Valores nulos / NaN / tipos numéricos
    null_counts = df[REQUIRED_COLUMNS].isna().sum()
    cols_with_nulls = {c: int(v) for c, v in null_counts.items() if v > 0}
    if cols_with_nulls:
        errors.append(f"Valores nulos/NaN detectados: {cols_with_nulls}")

    for col in NUMERIC_COLUMNS:
        coerced = pd.to_numeric(df[col], errors="coerce")
        bad_n = int(coerced.isna().sum() - df[col].isna().sum())
        if bad_n > 0:
            errors.append(f"Coluna numérica '{col}' contém {bad_n} valor(es) não numéricos.")
        else:
            df[col] = coerced
            if not np.isfinite(df[col].dropna().to_numpy(dtype=float)).all():
                errors.append(f"Coluna numérica '{col}' contém valores infinitos.")

    # Converter colunas inteiras conhecidas com segurança
    int_cols = [
        "budget_kb",
        "storage_bits",
        "warmup",
        "sim",
        "instructions",
        "cycles",
        "cond_branches",
        "cond_mispredicts",
    ]
    for col in int_cols:
        if df[col].notna().all():
            df[col] = df[col].astype(int)

    # 3. Domínios categóricos e valores positivos
    bad_kinds = sorted(set(df["kind"].dropna()) - set(VALID_KINDS))
    if bad_kinds:
        errors.append(f"Valores inválidos em 'kind': {bad_kinds}")
    bad_suites = sorted(set(df["suite"].dropna()) - set(VALID_SUITES))
    if bad_suites:
        errors.append(f"Valores inválidos em 'suite': {bad_suites}")
    bad_preds = sorted(set(df["predictor"].dropna()) - set(VALID_PREDICTORS))
    if bad_preds:
        errors.append(f"Valores inválidos em 'predictor': {bad_preds}")

    for col in ("budget_kb", "storage_bits", "instructions", "cycles", "ipc", "eff_ratio"):
        if (df[col] <= 0).any():
            errors.append(f"Coluna '{col}' contém valores <= 0.")
    for col in ("cond_branches", "cond_mispredicts", "mpki", "sim_seconds"):
        if (df[col] < 0).any():
            errors.append(f"Coluna '{col}' contém valores negativos.")

    # 4. Duplicatas
    dup_jids = df["job_id"][df["job_id"].duplicated()].tolist()
    if dup_jids:
        errors.append(f"{len(dup_jids)} job_id(s) duplicado(s); exemplo: {dup_jids[:5]}")

    key_cols = ["program", "predictor", "budget_kb", "warmup", "sim"]
    dup_keys = df.duplicated(subset=key_cols, keep=False)
    if dup_keys.any():
        n_dup = int(df.duplicated(subset=key_cols).sum())
        errors.append(f"{n_dup} combinação(ões) duplicada(s) em {key_cols}.")

    # 5. Restrição de orçamento e consistência matemática
    over_budget = df[df["storage_bits"] > df["budget_kb"] * 8192]
    if not over_budget.empty:
        errors.append(
            f"{len(over_budget)} execução(ões) excedem o orçamento nominal (storage_bits > budget_kb * 8192)."
        )

    expected_eff = df["storage_bits"] / (df["budget_kb"] * 8192.0)
    if (np.abs(df["eff_ratio"] - expected_eff) > 1e-3).any():
        warnings.append("Pequena discrepância (>1e-3) entre eff_ratio e storage_bits/(budget_kb*8192).")

    expected_ipc = df["instructions"] / df["cycles"]
    if (np.abs(df["ipc"] - expected_ipc) > 1e-4).any():
        warnings.append("Discrepância (>1e-4) entre coluna 'ipc' e instructions/cycles.")

    expected_mpki = 1000.0 * df["cond_mispredicts"] / df["instructions"]
    if (np.abs(df["mpki"] - expected_mpki) > 1e-3).any():
        warnings.append("Discrepância (>1e-3) entre coluna 'mpki' e 1000*cond_mispredicts/instructions.")

    if (df["cond_mispredicts"] > df["cond_branches"]).any():
        errors.append("Há linhas com cond_mispredicts > cond_branches.")

    # 6. Cobertura dos 35 programas, suites, perfis e jobs.csv
    programs_present = sorted(df["program"].unique())
    if selected_path.exists():
        sel_df = pd.read_csv(selected_path)
        expected_progs = sorted(sel_df["program"].unique())
        missing_progs = sorted(set(expected_progs) - set(programs_present))
        unknown_progs = sorted(set(programs_present) - set(expected_progs))
        if missing_progs:
            errors.append(f"Programas ausentes de {selected_path.name}: {missing_progs}")
        if unknown_progs:
            errors.append(f"Programas desconhecidos fora de {selected_path.name}: {unknown_progs}")

    if len(programs_present) != EXPECTED_TOTAL_PROGRAMS:
        errors.append(f"Esperados {EXPECTED_TOTAL_PROGRAMS} programas, encontrados {len(programs_present)}.")

    prog_suite_df = df[["program", "suite"]].drop_duplicates()
    suite_counts = prog_suite_df["suite"].value_counts().to_dict()
    for suite_name, expected_n in EXPECTED_SUITE_COUNTS.items():
        actual_n = int(suite_counts.get(suite_name, 0))
        if actual_n != expected_n:
            errors.append(f"Suite '{suite_name}': esperados {expected_n} programas, encontrados {actual_n}.")

    # Perfis
    prof_map = dict(zip(profiles_df["program"], profiles_df["profile"]))
    missing_prof = sorted(set(programs_present) - set(prof_map))
    if missing_prof:
        errors.append(f"Programas sem classificação em {profiles_path.name}: {missing_prof}")
    else:
        df["profile"] = df["program"].map(prof_map)

    profile_counts = (
        profiles_df[profiles_df["program"].isin(programs_present)]["profile"].value_counts().to_dict()
    )
    for prof in PROFILES:
        if prof not in profile_counts:
            errors.append(f"Perfil '{prof}' ausente.")

    # Cobertura por preditor, orçamento e protocolo normal de aquecimento
    if jobs_path.exists():
        jobs_df = pd.read_csv(jobs_path)
        expected_jids = set(jobs_df["job_id"])
        actual_jids = set(df["job_id"])
        missing_jids = sorted(expected_jids - actual_jids)
        extra_jids = sorted(actual_jids - expected_jids)
        if missing_jids:
            errors.append(f"{len(missing_jids)} job(s) de jobs.csv ausentes; primeiros: {missing_jids[:5]}")
        if extra_jids:
            warnings.append(f"{len(extra_jids)} job_id(s) não listados em jobs.csv; primeiros: {extra_jids[:5]}")

    if len(df) != EXPECTED_TOTAL_JOBS:
        warnings.append(f"Total de linhas={len(df)} (esperado padrão de jobs.csv={EXPECTED_TOTAL_JOBS}).")

    # Verificar cobertura completa de avaliação normal (35 x 8 TAGE + 35 x 10 GShare)
    normal_mask = df.apply(
        lambda r: (r["warmup"] == NORMAL_WARMUP.get(r["suite"]) and r["sim"] == NORMAL_SIM.get(r["suite"])),
        axis=1,
    )
    normal_df = df[normal_mask]

    for pred, expected_budgets in [
        ("bimodal", [CLASSIFY_BUDGET_KB]),
        ("tage", MAIN_BUDGETS_KB),
        ("gshare", ALL_GSHARE_BUDGETS_KB),
    ]:
        sub = normal_df[normal_df["predictor"] == pred]
        for b in expected_budgets:
            n_b = sub[sub["budget_kb"] == b]["program"].nunique()
            if n_b != EXPECTED_TOTAL_PROGRAMS:
                errors.append(
                    f"Cobertura incompleta para {pred} {b} KB (aquecimento normal): "
                    f"{n_b}/{EXPECTED_TOTAL_PROGRAMS} programas."
                )

    # Verificar pares de warmcheck (TAGE 128 KB normal vs dobrado)
    wc = df[(df["kind"] == "warmcheck") & (df["predictor"] == "tage") & (df["budget_kb"] == WARMCHECK_BUDGET_KB)]
    wc_pairs = 0
    for (_, _, _), grp in wc.groupby(["program", "suite", "sim"]):
        warmups = sorted(grp["warmup"].tolist())
        if len(warmups) == 2 and warmups[1] == 2 * warmups[0]:
            wc_pairs += 1
        else:
            errors.append(f"Par de warmcheck inválido para {grp['program'].iloc[0]}: warmups={warmups}")
    if wc_pairs != WARMCHECK_EXPECTED_PAIRS:
        errors.append(f"Esperados {WARMCHECK_EXPECTED_PAIRS} pares de warmcheck, encontrados {wc_pairs}.")

    # Estatísticas de discretização (Seção 3.1/3.3)
    tage_rows = df[df["predictor"] == "tage"]
    min_eff_ratio_tage = float(tage_rows["eff_ratio"].min()) if not tage_rows.empty else 1.0
    max_gap_pct = float((1.0 - df["eff_ratio"]).max() * 100.0) if not df.empty else 0.0

    predictor_budgets = {
        pred: sorted(int(b) for b in grp["budget_kb"].unique())
        for pred, grp in df.groupby("predictor")
    }

    report = ValidationReport(
        input_path=str(csv_path),
        passed=(len(errors) == 0),
        n_rows=int(len(df)),
        n_programs=len(programs_present),
        suite_counts={str(k): int(v) for k, v in suite_counts.items()},
        profile_counts={str(k): int(v) for k, v in profile_counts.items()},
        kind_counts={str(k): int(v) for k, v in df["kind"].value_counts().items()},
        predictor_budgets=predictor_budgets,
        max_discretization_gap_pct=max_gap_pct,
        min_eff_ratio_tage=min_eff_ratio_tage,
        errors=errors,
        warnings=warnings,
    )

    if strict and not report.passed:
        raise ValueError("Falha na validação de integridade do CSV:\n  - " + "\n  - ".join(errors))

    return df, profiles_df, report
