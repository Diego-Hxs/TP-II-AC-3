# Pipeline de Análise Estatística, Veredito e Gráficos (Pessoa 5)

Esta pasta contém a suíte completa de auditoria do CSV de resultados, cálculo de métricas ($G(B)$, $B^*$, $B^{*,\mathrm{prim}}$, $\tau$), aplicação dos critérios congelados do protocolo experimental (`artigo/main.tex`, Seção 3.3), análise *leave-one-out* (35 exclusões), verificações de robustez e geração de gráficos em alta resolução (300 DPI PNG + PDF vetorial) para o artigo e para o pôster.

## 1. Dependências Python

- Python 3.10+
- `pandas`
- `numpy`
- `matplotlib`
- `seaborn`

### Instalação rápida em ambiente virtual (`.venv`)

Na raiz do repositório:

```bash
python3 -m venv .venv
.venv/bin/pip install pandas numpy matplotlib seaborn
```

## 2. Como Executar

### A. Testar o pipeline com dados sintéticos (Dias 1–3)

```bash
# 1. Gerar CSV sintético reprodutível (seed fixa = 202605, 669 linhas no formato oficial)
.venv/bin/python3 analysis/generate_mock_data.py --out results/mock_results.csv

# 2. Executar o pipeline completo apontando para os dados sintéticos
.venv/bin/python3 analysis/run_analysis.py \
  --input results/mock_results.csv \
  --output-dir analysis/out_mock
```

### B. Executar nos resultados reais consolidados (Dias 4–5)

Assim que as Pessoas 3 e 4 consolidarem as duas máquinas com `scripts/merge_results.py` em `results/results.csv`, basta rodar:

```bash
.venv/bin/python3 analysis/run_analysis.py \
  --input results/results.csv \
  --output-dir analysis/out_real
```

> Se as dependências estiverem instaladas no Python global do sistema, substitua `.venv/bin/python3` por `python3`.

### Opções da CLI (`analysis/run_analysis.py`)

| Flag | Padrão | Descrição |
| --- | --- | --- |
| `--input` | *(obrigatório)* | Caminho para o CSV consolidado no formato da Seção 6 do `README.md`. |
| `--output-dir` | *(obrigatório)* | Diretório onde serão salvos `veredito.md`, `veredito.json`, `tables/` e `figures/`. |
| `--profiles` | `results/profiles.csv` | Classificação dos 35 programas em perfis (`regular`, `dependente_de_dados`, `grande_footprint`). |
| `--selected` | `traces/selected.csv` | Lista oficial dos 35 traços selecionados (20 SPEC17 + 15 server). |
| `--jobs` | `jobs/jobs.csv` | Fila oficial de 669 execuções usada na auditoria de cobertura. |
| `--thresholds` | `results/thresholds.json` | Grade alternativa de percentis para verificação de robustez da classificação. |
| `--skip-plots` | `false` | Executa validação, métricas, veredito e tabelas sem gerar figuras. |

## 3. Estrutura dos Módulos

```text
analysis/
├── config.py              # Parâmetros congelados do protocolo (orçamentos, taus, paleta, schema)
├── generate_mock_data.py  # Gerador determinístico de results/mock_results.csv (669 execuções)
├── validation.py          # Auditoria de integridade (colunas, NaNs, duplicatas, cobertura, consistência)
├── metrics.py             # MPKI, IPC, G(B), B*, B*_prim, S(tau), por programa, GShare 2x/4x e warmcheck
├── verdict.py             # Veredito congelado, Leave-One-Out (35 runs) e 4 verificações de robustez
├── exporters.py           # Exportação em CSV, Markdown, LaTeX (SBC) e relatórios veredito.md/json
├── plots.py               # 6 figuras em 300 DPI PNG + PDF vetorial (prontas para artigo e pôster)
├── run_analysis.py        # Ponto de entrada único via CLI
└── README.md              # Esta documentação
```

## 4. Artefatos Gerados em `<output-dir>`

- `validation_report.json`: resumo da auditoria do CSV de entrada.
- `veredito.md` e `veredito.json`: veredito oficial (`SUSTENTADA`, `REJEITADA` ou `INCONCLUSIVA`) com justificativas quantitativas item a item, matriz de degraus $\log_2 B^*$, estabilidade *leave-one-out*, robustez e checagem de discretização/aquecimento.
- `tables/*.{csv,md,tex}`:
  - `curvas_mpki_ipc`: MPKI médio aritmético e IPC médio geométrico (global e por perfil).
  - `ganhos_g_b`: curvas $G_{\mathcal{P}}(B)$ em IPC e redução relativa de MPKI $G^M_{\mathcal{P}}(B)$.
  - `equilibrio_bstar_ipc` e `equilibrio_bstar_mpki`: $B^*$ e $B^{*,\mathrm{prim}}$ por perfil e global.
  - `equilibrio_por_programa`: $B^*$ individual de cada um dos 35 programas.
  - `comparacao_gshare_2x_4x`: TAGE vs GShare $2\times$ e $4\times$ maior (incluindo GShare 256/512 KB).
  - `warmcheck_tage_128kb`: sensibilidade ao aquecimento dobrado (50M vs 100M) no TAGE de 128 KB.
  - `leave_one_out`: resultado detalhado das 35 exclusões LOO.
  - `robustez_grade_classificacao`: veredito sob todas as combinações alternativas de percentis da grade.
- `figures/*.{png,pdf}` (300 DPI + vetorial):
  1. `fig01_mpki_vs_budget`: MPKI vs orçamento $B$ (Bimodal 8 KB, GShare, TAGE), geral e por perfil.
  2. `fig02_ganho_ipc_bstar`: $G(B)$ nominal e efetivo com limiares $\tau$ e destaque de $B^*$.
  3. `fig03_bstar_por_perfil`: $B^*$ por perfil em IPC ($\tau \in \{1\%, 2\%, 5\%\}$) e MPKI ($\tau_M \in \{5\%, 10\%, 20\%\}$).
  4. `fig04_comparacao_perfis`: dispersão interna por programa e curva de redução relativa de MPKI.
  5. `fig05_experimentos_extras`: GShare 256/512 KB ($2\times$/$4\times$) + aquecimento dobrado no TAGE 128 KB.
  6. `fig06_leave_one_out`: envelope min–max LOO de $G(B)$ e ranking dos 15 benchmarks mais influentes.
