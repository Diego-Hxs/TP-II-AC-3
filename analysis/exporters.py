"""Exportação estruturada de tabelas (CSV, Markdown, LaTeX) e relatórios do veredito."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from analysis.config import (
    GSHARE_EXTRA_FOCUS_TAGE_BUDGETS,
    PROFILE_LABELS,
    PROFILES,
    RELEVANT_STEP_DIFF,
    TAU_IPC,
    TAU_MPKI,
)
from analysis.validation import ValidationReport


def _escape_latex(text: Any) -> str:
    s = str(text)
    replacements = [
        ("\\", r"\textbackslash{}"),
        ("_", r"\_"),
        ("%", r"\%"),
        ("&", r"\&"),
        ("#", r"\#"),
        ("<=", r"$\leq$ "),
        ("> ", r"$>$ "),
    ]
    for old, new in replacements:
        s = s.replace(old, new)
    return s


def dataframe_to_markdown(df: pd.DataFrame, float_fmt: str = "{:.3f}") -> str:
    """Converte um DataFrame em tabela Markdown limpa sem depender de tabulate."""
    headers = [str(c) for c in df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in df.iterrows():
        cells = []
        for col in df.columns:
            val = row[col]
            if isinstance(val, float):
                cells.append("NaN" if pd.isna(val) else float_fmt.format(val))
            else:
                cells.append(str(val))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _escape_latex_caption(text: str) -> str:
    s = str(text)
    for old, new in [("%", r"\%"), ("_", r"\_"), ("&", r"\&"), ("#", r"\#"), ("{", r"\{"), ("}", r"\}")]:
        s = s.replace(old, new)
    return s


def dataframe_to_latex(
    df: pd.DataFrame,
    caption: str,
    label: str,
    float_fmt: str = "{:.2f}",
) -> str:
    """Gera tabela LaTeX compatível com o template SBC de artigo/main.tex."""
    col_spec = []
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            col_spec.append("r")
        else:
            col_spec.append("l")

    lines = [
        r"\begin{table}[htb]",
        r"\centering",
        f"\\caption{{{_escape_latex_caption(caption)}}}",
        f"\\label{{{label}}}",
        r"\small",
        f"\\begin{{tabular}}{{{' '.join(col_spec)}}}",
        r"\hline",
        " & ".join(_escape_latex(c) for c in df.columns) + r" \\",
        r"\hline",
    ]
    for _, row in df.iterrows():
        cells = []
        for col in df.columns:
            val = row[col]
            if isinstance(val, float):
                s = "--" if pd.isna(val) else float_fmt.format(val).replace(".", ",")
                cells.append(s)
            else:
                cells.append(_escape_latex(val))
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([r"\hline", r"\end{tabular}", r"\end{table}", ""])
    return "\n".join(lines)


def save_table_bundle(
    df: pd.DataFrame,
    tables_dir: Path,
    stem: str,
    caption: str,
    latex_label: str,
    md_df: pd.DataFrame | None = None,
    float_fmt: str = "{:.3f}",
) -> dict[str, Path]:
    """Salva uma tabela simultaneamente em CSV, Markdown (.md) e LaTeX (.tex)."""
    tables_dir.mkdir(parents=True, exist_ok=True)
    csv_path = tables_dir / f"{stem}.csv"
    md_path = tables_dir / f"{stem}.md"
    tex_path = tables_dir / f"{stem}.tex"

    df.to_csv(csv_path, index=False)
    disp = md_df if md_df is not None else df
    md_path.write_text(f"# {caption}\n\n" + dataframe_to_markdown(disp, float_fmt=float_fmt), encoding="utf-8")
    tex_path.write_text(dataframe_to_latex(disp, caption=caption, label=latex_label, float_fmt="{:.2f}"), encoding="utf-8")
    return {"csv": csv_path, "md": md_path, "tex": tex_path}


def _pivot_equilibrium_summary(eq_df: pd.DataFrame, taus: list[float]) -> pd.DataFrame:
    """Formata tabela compacta Perfil x limiares tau exibindo B* (e B*_prim quando difere)."""
    rows = []
    for grp in PROFILES + ["global"]:
        sub = eq_df[eq_df["profile"] == grp]
        if sub.empty:
            continue
        row: dict[str, Any] = {
            "Perfil": PROFILE_LABELS[grp],
            "n": int(sub["n_programs"].iloc[0]),
        }
        for tau in taus:
            t_label = f"{round(100.0 * tau, 2):g}%"
            r_tau = sub[sub["tau"].sub(tau).abs() < 1e-9].iloc[0]
            b_star = str(r_tau["b_star_label"])
            b_prim = str(r_tau["b_prim_label"])
            row[f"B* ({t_label})"] = b_star if b_star == b_prim else f"{b_star} (prim: {b_prim})"
        rows.append(row)
    return pd.DataFrame(rows)


def export_all_tables(
    curves_df: pd.DataFrame,
    gains_df: pd.DataFrame,
    eq_ipc_df: pd.DataFrame,
    eq_mpki_df: pd.DataFrame,
    per_prog_eq_df: pd.DataFrame,
    mult_df: pd.DataFrame,
    warmcheck_df: pd.DataFrame,
    verdict_result: dict[str, Any],
    tables_dir: Path,
) -> list[Path]:
    """Exporta todas as tabelas estruturadas em CSV, Markdown e LaTeX."""
    created: list[Path] = []

    # 1. Curvas MPKI e IPC por perfil, preditor e orçamento
    curves_disp = curves_df[
        ["profile", "n_programs", "predictor", "budget_kb", "eff_kb", "eff_ratio", "mpki_mean", "ipc_geomean"]
    ].copy()
    curves_disp["profile"] = curves_disp["profile"].map(PROFILE_LABELS)
    curves_disp.columns = ["Perfil", "n", "Preditor", "B (KB)", "B efetivo (KB)", "Razão ef.", "MPKI médio", "IPC geom."]
    created.extend(
        save_table_bundle(
            curves_df,
            tables_dir,
            "curvas_mpki_ipc",
            "MPKI médio aritmético e IPC médio geométrico por perfil, preditor e orçamento.",
            "tab:curvas-mpki-ipc",
            md_df=curves_disp,
        ).values()
    )

    # 2. Tabela principal de G(B) (IPC e redução de MPKI)
    gains_disp = gains_df[
        ["profile", "n_programs", "budget_kb", "tage_eff_kb", "gain_ipc_pct", "gain_mpki_pct", "gain_ipc_prog_median_pct"]
    ].copy()
    gains_disp["profile"] = gains_disp["profile"].map(PROFILE_LABELS)
    gains_disp.columns = ["Perfil", "n", "B (KB)", "TAGE ef. (KB)", "G(B) IPC (%)", "Red. MPKI (%)", "Mediana prog. IPC (%)"]
    created.extend(
        save_table_bundle(
            gains_df,
            tables_dir,
            "ganhos_g_b",
            "Ganho relativo G(B) do TAGE sobre o GShare de mesmo orçamento nominal (IPC e MPKI).",
            "tab:ganhos-gb",
            md_df=gains_disp,
        ).values()
    )

    # 3. Tabela de B* (IPC)
    eq_ipc_compact = _pivot_equilibrium_summary(eq_ipc_df, TAU_IPC)
    created.extend(
        save_table_bundle(
            eq_ipc_df,
            tables_dir,
            "equilibrio_bstar_ipc",
            "Orçamento de equilíbrio B* em IPC por perfil para os limiares tau em {1%, 2%, 5%}.",
            "tab:bstar-ipc",
            md_df=eq_ipc_compact,
        ).values()
    )

    # 4. Tabela de B* (MPKI)
    eq_mpki_compact = _pivot_equilibrium_summary(eq_mpki_df, TAU_MPKI)
    created.extend(
        save_table_bundle(
            eq_mpki_df,
            tables_dir,
            "equilibrio_bstar_mpki",
            "Orçamento de equilíbrio B* em redução relativa de MPKI para tau_M em {5%, 10%, 20%}.",
            "tab:bstar-mpki",
            md_df=eq_mpki_compact,
        ).values()
    )

    # 5. B* por programa (dispersão interna)
    per_prog_ipc = per_prog_eq_df[per_prog_eq_df["metric"] == "ipc"]
    piv = per_prog_ipc.pivot_table(
        index=["profile", "program", "suite", "gain_at_128kb_pct"],
        columns="tau_pct",
        values="b_star_label",
        aggfunc="first",
    ).reset_index()
    piv["profile"] = piv["profile"].map(PROFILE_LABELS)
    piv.columns = ["Perfil", "Programa", "Suite", "G(128K) IPC (%)", "B*(1%)", "B*(2%)", "B*(5%)"]
    created.extend(
        save_table_bundle(
            per_prog_eq_df,
            tables_dir,
            "equilibrio_por_programa",
            "Orçamento de equilíbrio B* em IPC calculado individualmente para cada um dos 35 programas.",
            "tab:bstar-programa",
            md_df=piv,
        ).values()
    )

    # 6. Comparação TAGE vs GShare 2x e 4x maior (inclui 256/512 KB)
    mult_focus = mult_df[mult_df["tage_budget_kb"].isin(GSHARE_EXTRA_FOCUS_TAGE_BUDGETS)].copy()
    mult_disp = mult_focus[
        ["profile", "tage_budget_kb", "gshare_multiplier", "gshare_budget_kb", "gain_ipc_pct", "gain_mpki_pct"]
    ].copy()
    mult_disp["profile"] = mult_disp["profile"].map(PROFILE_LABELS)
    mult_disp.columns = ["Perfil", "TAGE (KB)", "Mult.", "GShare (KB)", "Ganho IPC (%)", "Red. MPKI (%)"]
    created.extend(
        save_table_bundle(
            mult_df,
            tables_dir,
            "comparacao_gshare_2x_4x",
            "Ganho do TAGE de 64 KB e 128 KB frente ao GShare com 2x e 4x mais armazenamento (até 512 KB).",
            "tab:gshare-ampliado",
            md_df=mult_disp,
        ).values()
    )

    # 7. Warmcheck (TAGE 128 KB 50M vs 100M)
    if not warmcheck_df.empty:
        wc_disp = warmcheck_df[["program", "mpki_base", "mpki_doubled", "mpki_change_pct", "ipc_change_pct", "status"]].copy()
        wc_disp.columns = ["Programa", "MPKI 50M", "MPKI 100M", "Var. MPKI (%)", "Var. IPC (%)", "Situação"]
        created.extend(
            save_table_bundle(
                warmcheck_df,
                tables_dir,
                "warmcheck_tage_128kb",
                "Sensibilidade do TAGE de 128 KB ao dobrar o aquecimento de 50M para 100M instruções.",
                "tab:warmcheck",
                md_df=wc_disp,
                float_fmt="{:.4f}",
            ).values()
        )

    # 8. Leave-One-Out (35 programas)
    loo_df = verdict_result["loo_df"]
    loo_disp = loo_df[
        [
            "excluded_program",
            "profile",
            "base_verdict_loo",
            "preserves_base_verdict",
            "bstar_changes",
            "max_abs_delta_gain_ipc_pct",
        ]
    ].copy()
    loo_disp["profile"] = loo_disp["profile"].map(PROFILE_LABELS)
    loo_disp.columns = [
        "Programa excluído",
        "Perfil",
        "Veredito LOO",
        "Mantém veredito?",
        "Mudanças em B*",
        "Máx |ΔG(B)| (pp)",
    ]
    created.extend(
        save_table_bundle(
            loo_df,
            tables_dir,
            "leave_one_out",
            "Análise de estabilidade leave-one-out excluindo 1 dos 35 programas por vez.",
            "tab:loo",
            md_df=loo_disp,
            float_fmt="{:.3f}",
        ).values()
    )

    # 9. Robustez: grade alternativa de classificação (quando disponível)
    grid_df = verdict_result["robustness_grid_df"]
    if not grid_df.empty:
        grid_disp = grid_df.head(25).copy()
        created.extend(
            save_table_bundle(
                grid_df,
                tables_dir,
                "robustez_grade_classificacao",
                "Robustez do veredito nas combinações alternativas da grade de classificação (primeiras 25 linhas no LaTeX/MD).",
                "tab:robustez-grade",
                md_df=grid_disp,
            ).values()
        )

    return created


def export_verdict_reports(
    validation_report: ValidationReport,
    eq_ipc_df: pd.DataFrame,
    eq_mpki_df: pd.DataFrame,
    verdict_result: dict[str, Any],
    output_dir: Path,
) -> tuple[Path, Path]:
    """Gera veredito.json e veredito.md com justificativas quantitativas item a item."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "veredito.json"
    md_path = output_dir / "veredito.md"

    payload = {
        "veredito_final": verdict_result["final_verdict"],
        "resumo": verdict_result["final_reason"],
        "validacao_integridade": validation_report.to_dict(),
        "criterio_principal_ipc": verdict_result["primary_criterion"],
        "verificacao_discretizacao": verdict_result["discretization_check"],
        "leave_one_out": verdict_result["loo_summary"],
        "robustez": verdict_result["robustness"],
        "warmcheck": verdict_result["warmcheck_summary"],
        "tabela_bstar_ipc": eq_ipc_df.to_dict(orient="records"),
        "tabela_bstar_mpki": eq_mpki_df.to_dict(orient="records"),
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # Montagem do relatório Markdown legível e auditável
    prim = verdict_result["primary_criterion"]
    disc = verdict_result["discretization_check"]
    loo = verdict_result["loo_summary"]
    rob = verdict_result["robustness"]
    wc = verdict_result["warmcheck_summary"]

    lines = [
        f"# Veredito da Hipótese — {verdict_result['final_verdict']}",
        "",
        f"> **Conclusão oficial (critérios congelados — Seção 3.3 do artigo):** {verdict_result['final_reason']}",
        "",
        "## 1. Auditoria de Integridade do CSV de Entrada",
        "",
        f"- **Arquivo analisado:** `{validation_report.input_path}`",
        f"- **Status da validação:** {'APROVADO' if validation_report.passed else 'COM ERROS'}",
        f"- **Total de execuções:** {validation_report.n_rows} ({validation_report.kind_counts})",
        f"- **Programas cobertos:** {validation_report.n_programs} ({validation_report.suite_counts})",
        f"- **Distribuição por perfil:** {validation_report.profile_counts}",
        f"- **Defasagem máxima efetivo/nominal (TAGE):** {disc['max_gap_pct']:.2f}% "
        f"(razão mínima = {disc['min_eff_ratio_tage']:.4f}, equivalente a {disc['max_gap_budget_steps']:.4f} degraus de orçamento vs margem de {disc['margin_budget_steps']} degraus — "
        f"{'DENTRO DA MARGEM' if disc['within_margin'] else 'EXCEDE A MARGEM'}).",
        "",
        "## 2. Orçamento de Equilíbrio $B^*_{\\mathcal{P}}$ em IPC (Critério Principal)",
        "",
        dataframe_to_markdown(_pivot_equilibrium_summary(eq_ipc_df, TAU_IPC)),
        "### Distância em Degraus de Orçamento ($|\\log_2 B^*_C - \\log_2 B^*_A|$)",
        "",
        f"Convenção conservadora para valores censurados: `<= 1 KB` = 1 KB ($\\log_2 = 0$), `> 128 KB` = 256 KB ($\\log_2 = 8$). "
        f"Diferença relevante: $\\geq {RELEVANT_STEP_DIFF}$ degraus (fator $\\geq 4\\times$).",
        "",
    ]

    for tau_key, info in prim["per_tau"].items():
        lines.append(f"#### Limiar $\\tau = {tau_key}$ (máx. distância = {info['max_abs_step_diff']:g} degraus)")
        pair_rows = [
            {
                "Par de perfis": f"{PROFILE_LABELS[p['profile_a']]} vs {PROFILE_LABELS[p['profile_b']]}",
                "B* (A)": p["b_a_label"],
                "B* (B)": p["b_b_label"],
                "Distância (degraus)": p["abs_step_diff"],
                "Ordenação": p["ordering"],
                "Relevante (>=2)?": "Sim" if p["relevant"] else "Não",
            }
            for p in info["pairs"]
        ]
        lines.append(dataframe_to_markdown(pd.DataFrame(pair_rows), float_fmt="{:.2f}"))

    lines.extend(
        [
            "### Pares com Diferença Relevante e Ordenação Consistente em Todos os $\\tau$",
            "",
        ]
    )
    if prim["consistent_relevant_pairs"]:
        for pair in prim["consistent_relevant_pairs"]:
            p_lo = PROFILE_LABELS[pair["lower_budget_profile"]]
            p_hi = PROFILE_LABELS[pair["higher_budget_profile"]]
            lines.append(
                f"- **{p_lo} < {p_hi}**: degraus por $\\tau$ = {pair['step_diffs_by_tau']} "
                f"(mínimo = {pair['min_step_diff']:g} degraus)."
            )
    else:
        lines.append("- Nenhum par de perfis manteve distância $\\geq 2$ degraus com a mesma ordenação em todos os valores de $\\tau$.")

    if prim["order_reversals"]:
        lines.append(f"- **Inversões de ordenação detectadas:** {', '.join(prim['order_reversals'])}.")
    else:
        lines.append("- **Inversões de ordenação entre limiares $\\tau$:** nenhuma.")

    lines.extend(
        [
            "",
            "## 3. Estabilidade no Leave-One-Out (LOO — 35 Exclusões)",
            "",
            f"- **Execuções LOO que sustentam a hipótese:** {loo['n_sustained']}/{loo['n_runs']}",
            f"- **Execuções LOO que preservam o veredito base:** {loo['n_preserves_base_verdict']}/{loo['n_runs']}",
            f"- **Preserva o mesmo par ordenado em 100% do LOO:** {'Sim' if loo['all_preserve_same_ordered_pair'] else 'Não'}",
            f"- **Programas cuja exclusão altera o veredito:** {loo['verdict_breakers'] or 'nenhum'}",
            f"- **Programas cuja exclusão desloca algum $B^*$:** {loo['bstar_shifters'] or 'nenhum'}",
            f"- **Maior distorção pontual $|\\Delta G(B)|$:** {loo['max_abs_delta_gain_ipc_pct']:.4f} pontos percentuais",
            "",
            "### 5 Benchmarks Mais Influentes no LOO",
            "",
            dataframe_to_markdown(pd.DataFrame(loo["top_influential_programs"]), float_fmt="{:.4f}"),
            "## 4. Verificações de Robustez (não alteram o veredito principal)",
            "",
            f"1. **Primeiro orçamento $B^{{*,\\mathrm{{prim}}}}$ (IPC):** `{rob['b_prim_ipc']['base_verdict']}` — {rob['b_prim_ipc']['reason']}",
            f"2. **Critério em redução de MPKI ($\\tau_M \\in \\{{5\\%, 10\\%, 20\\%\\}}$):** `{rob['mpki_criterion']['base_verdict']}` — {rob['mpki_criterion']['reason']}",
            f"3. **Apenas programas SPEC CPU2017:** `{rob['spec17_only']['base_verdict']}` "
            f"(perfis elegíveis $\\geq 4$: {rob['spec17_only']['eligible_profiles']}; excluídos $< 4$: {rob['spec17_only']['excluded_profiles']}; contagens: {rob['spec17_only']['profile_counts']}).",
        ]
    )

    grid = rob["classification_grid"]
    if grid.get("available"):
        lines.append(
            f"4. **Grade alternativa de percentis de classificação (`thresholds.json`):** "
            f"{grid['n_combinations']} combinações ({grid['n_unique_partitions']} partições únicas) — "
            f"vereditos base: {grid['verdict_counts']}."
        )
    else:
        lines.append(f"4. **Grade alternativa de classificação:** indisponível ({grid.get('reason')}).")

    lines.extend(
        [
            "",
            "## 5. Verificação de Aquecimento (TAGE 128 KB — 50M vs 100M)",
            "",
            f"- **Pares avaliados:** {wc['n_pairs']}",
            f"- **Programas acima do limiar de 1% de variação absoluta de MPKI:** "
            f"{wc['n_exceeds_threshold']} ({wc['exceeding_programs'] or 'nenhum'})",
            f"- **Maior variação absoluta observada:** {wc['max_abs_change_pct']:.4f}%",
            "",
        ]
    )

    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path, json_path
