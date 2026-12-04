#!/usr/bin/env python3
"""Ponto de entrada único da suíte de análise estatística e visualização (Pessoa 5).

Executa o pipeline completo a partir de um CSV consolidado no formato oficial da
Seção 6 do README (ex.: results/mock_results.csv ou results/results.csv):
  1. Validação de integridade do CSV (schema, NaNs, duplicatas, 35 programas, 669 jobs);
  2. Cálculo de MPKI, IPC, G(B), B*, B*_prim, S(tau), GShare 2x/4x e warmcheck;
  3. Aplicação dos critérios congelados de veredito da hipótese (Seção 3.3 do artigo);
  4. Análise Leave-One-Out (35 exclusões) e verificações de robustez;
  5. Exportação de tabelas (CSV, Markdown, LaTeX), relatórios (veredito.md/json) e
     gráficos em alta resolução (300 DPI PNG + PDF vetorial).

Uso:
  python3 analysis/run_analysis.py --input results/mock_results.csv --output-dir analysis/out_mock
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analysis.config import (
    DEFAULT_JOBS_CSV,
    DEFAULT_PROFILES_CSV,
    DEFAULT_SELECTED_CSV,
    DEFAULT_THRESHOLDS_JSON,
    TAU_IPC,
    TAU_MPKI,
)
from analysis.exporters import export_all_tables, export_verdict_reports
from analysis.metrics import (
    compute_equilibrium_table,
    compute_gshare_multiplier_comparison,
    compute_paired_program_gains,
    compute_per_program_equilibrium,
    compute_predictor_curves,
    compute_profile_gains,
    compute_warmcheck_analysis,
    extract_bimodal_classify,
    extract_normal_eval,
)
from analysis.plots import generate_all_figures
from analysis.validation import load_and_validate
from analysis.verdict import evaluate_hypothesis_and_robustness


def run_pipeline(
    input_csv: Path,
    output_dir: Path,
    profiles_csv: Path = DEFAULT_PROFILES_CSV,
    selected_csv: Path = DEFAULT_SELECTED_CSV,
    jobs_csv: Path = DEFAULT_JOBS_CSV,
    thresholds_json: Path = DEFAULT_THRESHOLDS_JSON,
    skip_plots: bool = False,
) -> dict:
    """Executa todas as etapas do pipeline de análise e retorna resumo estruturado."""
    output_dir.mkdir(parents=True, exist_ok=True)
    tables_dir = output_dir / "tables"
    figures_dir = output_dir / "figures"

    # Etapa 1: Validação de integridade
    df, profiles_df, val_report = load_and_validate(
        csv_path=input_csv,
        profiles_path=profiles_csv,
        selected_path=selected_csv,
        jobs_path=jobs_csv,
        strict=True,
    )
    (output_dir / "validation_report.json").write_text(
        json.dumps(val_report.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Etapa 2: Cálculo das métricas principais e complementares
    eval_df = extract_normal_eval(df)
    bimodal_df = extract_bimodal_classify(df)
    curves_df = compute_predictor_curves(eval_df, bimodal_df=bimodal_df, include_global=True)
    paired_df = compute_paired_program_gains(eval_df)
    gains_df = compute_profile_gains(eval_df, include_global=True)
    eq_ipc_df = compute_equilibrium_table(gains_df, metric="ipc", taus=TAU_IPC)
    eq_mpki_df = compute_equilibrium_table(gains_df, metric="mpki", taus=TAU_MPKI)
    per_prog_eq_df = compute_per_program_equilibrium(eval_df)
    mult_df = compute_gshare_multiplier_comparison(eval_df, include_global=True)
    warmcheck_df = compute_warmcheck_analysis(df)

    # Etapa 3 e 4: Veredito congelado, Leave-One-Out (35 runs) e robustez
    verdict_result = evaluate_hypothesis_and_robustness(
        eval_df=eval_df,
        profiles_df=profiles_df,
        full_gains_df=gains_df,
        eq_ipc_df=eq_ipc_df,
        eq_mpki_df=eq_mpki_df,
        warmcheck_df=warmcheck_df,
        thresholds_path=thresholds_json,
    )

    # Etapa 5: Exportação de tabelas e relatórios
    table_files = export_all_tables(
        curves_df=curves_df,
        gains_df=gains_df,
        eq_ipc_df=eq_ipc_df,
        eq_mpki_df=eq_mpki_df,
        per_prog_eq_df=per_prog_eq_df,
        mult_df=mult_df,
        warmcheck_df=warmcheck_df,
        verdict_result=verdict_result,
        tables_dir=tables_dir,
    )
    md_path, json_path = export_verdict_reports(
        validation_report=val_report,
        eq_ipc_df=eq_ipc_df,
        eq_mpki_df=eq_mpki_df,
        verdict_result=verdict_result,
        output_dir=output_dir,
    )

    # Etapa 6: Gráficos 300 DPI PNG + PDF vetorial
    figure_files = []
    if not skip_plots:
        figure_files = generate_all_figures(
            curves_df=curves_df,
            paired_df=paired_df,
            gains_df=gains_df,
            eq_ipc_df=eq_ipc_df,
            eq_mpki_df=eq_mpki_df,
            mult_df=mult_df,
            warmcheck_df=warmcheck_df,
            verdict_result=verdict_result,
            figures_dir=figures_dir,
        )

    return {
        "validation": val_report,
        "verdict_result": verdict_result,
        "verdict_md": md_path,
        "verdict_json": json_path,
        "table_files": table_files,
        "figure_files": figure_files,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Pipeline completo de análise estatística, veredito, LOO e gráficos do TP II (AC-3)."
    )
    parser.add_argument("--input", type=Path, required=True, help="Caminho do CSV consolidado de resultados.")
    parser.add_argument("--output-dir", type=Path, required=True, help="Diretório de saída para tabelas, relatórios e figuras.")
    parser.add_argument("--profiles", type=Path, default=DEFAULT_PROFILES_CSV, help="CSV de perfis dos 35 programas.")
    parser.add_argument("--selected", type=Path, default=DEFAULT_SELECTED_CSV, help="CSV traces/selected.csv.")
    parser.add_argument("--jobs", type=Path, default=DEFAULT_JOBS_CSV, help="CSV jobs/jobs.csv.")
    parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS_JSON, help="JSON results/thresholds.json.")
    parser.add_argument("--skip-plots", action="store_true", help="Executa apenas tabelas e veredito sem gerar gráficos.")
    args = parser.parse_args()

    res = run_pipeline(
        input_csv=args.input,
        output_dir=args.output_dir,
        profiles_csv=args.profiles,
        selected_csv=args.selected,
        jobs_csv=args.jobs,
        thresholds_json=args.thresholds,
        skip_plots=args.skip_plots,
    )

    val = res["validation"]
    vr = res["verdict_result"]
    loo = vr["loo_summary"]

    print("=" * 72)
    print(f"VALIDAÇÃO OK : {val.n_rows} execuções | {val.n_programs} programas | perfis={val.profile_counts}")
    if val.warnings:
        for w in val.warnings:
            print(f"AVISO        : {w}")
    print(f"VEREDITO     : {vr['final_verdict']}")
    print(f"JUSTIFICATIVA: {vr['final_reason']}")
    print(
        f"LEAVE-ONE-OUT: {loo['n_sustained']}/{loo['n_runs']} sustentadas | "
        f"{loo['n_bstar_changed']} mudanças em B* | máx |ΔG(B)| = {loo['max_abs_delta_gain_ipc_pct']:.4f} pp"
    )
    print(f"RELATÓRIOS   : {res['verdict_md']} e {res['verdict_json']}")
    print(f"TABELAS      : {len(res['table_files'])} arquivos em {args.output_dir / 'tables'}")
    print(f"FIGURAS      : {len(res['figure_files'])} arquivos em {args.output_dir / 'figures'}")
    print("=" * 72)


if __name__ == "__main__":
    main()
