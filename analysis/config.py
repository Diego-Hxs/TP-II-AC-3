"""Configuração centralizada e parâmetros congelados do protocolo experimental.

Todas as constantes abaixo foram extraídas diretamente de:
  - README.md (Seções 2, 4, 5 e 6)
  - artigo/main.tex (Seções 3.1, 3.2, 3.3 e 4)
  - scripts/make_jobs.py, scripts/collect.py, scripts/classify.py, scripts/check_warmup.py
  - poster/make_figures.py

Eventuais convenções operacionais complementares (ex.: tratamento de MPKI=0 em
redução relativa e opção de verificação de robustez) estão explicitamente documentadas.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Caminhos padrão do repositório
DEFAULT_SELECTED_CSV = ROOT / "traces" / "selected.csv"
DEFAULT_JOBS_CSV = ROOT / "jobs" / "jobs.csv"
DEFAULT_PROFILES_CSV = ROOT / "results" / "profiles.csv"
DEFAULT_THRESHOLDS_JSON = ROOT / "results" / "thresholds.json"
DEFAULT_TAGE_CONFIGS_CSV = ROOT / "results" / "tage_configs.csv"
DEFAULT_MOCK_CSV = ROOT / "results" / "mock_results.csv"

# Schema fixo de results/results.csv (README Seção 6 e scripts/collect.py)
REQUIRED_COLUMNS = [
    "job_id",
    "kind",
    "program",
    "suite",
    "trace",
    "predictor",
    "budget_kb",
    "storage_bits",
    "eff_ratio",
    "config",
    "warmup",
    "sim",
    "instructions",
    "cycles",
    "ipc",
    "cond_branches",
    "cond_mispredicts",
    "mpki",
    "sim_seconds",
]

NUMERIC_COLUMNS = [
    "budget_kb",
    "storage_bits",
    "eff_ratio",
    "warmup",
    "sim",
    "instructions",
    "cycles",
    "ipc",
    "cond_branches",
    "cond_mispredicts",
    "mpki",
    "sim_seconds",
]

VALID_KINDS = ("classify", "warmcheck", "main", "extra")
VALID_SUITES = ("spec17", "server")
VALID_PREDICTORS = ("bimodal", "gshare", "tage")

# Estrutura do experimento (jobs/jobs.csv e artigo Seção 3.1/4)
MAIN_BUDGETS_KB = [1, 2, 4, 8, 16, 32, 64, 128]
EXTRA_GSHARE_BUDGETS_KB = [256, 512]
ALL_GSHARE_BUDGETS_KB = MAIN_BUDGETS_KB + EXTRA_GSHARE_BUDGETS_KB
CLASSIFY_BUDGET_KB = 8
WARMCHECK_BUDGET_KB = 128
WARMCHECK_EXPECTED_PAIRS = 4
WARMCHECK_THRESHOLD_PCT = 1.0  # variação absoluta máxima de MPKI (%)

NORMAL_WARMUP = {"spec17": 50_000_000, "server": 20_000_000}
NORMAL_SIM = {"spec17": 100_000_000, "server": 80_000_000}

EXPECTED_TOTAL_PROGRAMS = 35
EXPECTED_SUITE_COUNTS = {"spec17": 20, "server": 15}
EXPECTED_TOTAL_JOBS = 669  # 35 classify + 8 warmcheck + 556 main + 70 extra

# Perfis de workload (Seção 3.2 do artigo e results/profiles.csv)
PROFILES = ["regular", "dependente_de_dados", "grande_footprint"]
PROFILE_LABELS = {
    "regular": "Regular",
    "dependente_de_dados": "Dependente de dados",
    "grande_footprint": "Grande footprint",
    "global": "Global (35 programas)",
}
PROFILE_SHORT_LABELS = {
    "regular": "Regular",
    "dependente_de_dados": "Dep. de dados",
    "grande_footprint": "Grande footprint",
    "global": "Global",
}

# Critérios congelados do protocolo (artigo Seção 3.3)
# Limiares de ganho de IPC (frações; equivalentes a 1%, 2%, 5%)
TAU_IPC = [0.01, 0.02, 0.05]
# Limiares de redução relativa de MPKI (frações; equivalentes a 5%, 10%, 20%)
TAU_MPKI = [0.05, 0.10, 0.20]

# Convenção conservadora para valores censurados de B* (artigo Seção 3.3):
#   "<= 1 KB" -> 1 KB (log2 = 0)
#   "> 128 KB" -> 256 KB (log2 = 8)
CENSORED_LOW_KB = 1
CENSORED_HIGH_KB = 256

# Diferença relevante entre perfis em degraus de orçamento (diferença em log2 B*):
# >= 2 degraus equivale a um fator >= 4x no orçamento.
RELEVANT_STEP_DIFF = 2
REJECT_MAX_STEP_DIFF = 1

# Mínimo de programas por perfil na análise principal de equilíbrio.
# Nota (artigo Seção 3.3): no Leave-One-Out (LOO), esse mínimo NÃO se aplica.
MIN_PROFILE_SIZE = 4

# Comparação TAGE vs GShare 2x e 4x maior (Seção 3.3)
GSHARE_MULTIPLIERS = [2, 4]
GSHARE_EXTRA_FOCUS_TAGE_BUDGETS = [64, 128]

# Paleta consistente com o pôster (poster/make_figures.py e poster/poster.typ)
PROFILE_COLORS = {
    "regular": "#356b91",
    "dependente_de_dados": "#c9652b",
    "grande_footprint": "#2f7d68",
    "global": "#2c3539",
}
PREDICTOR_COLORS = {
    "bimodal": "#7d8b94",
    "gshare": "#c9652b",
    "tage": "#234f70",
}
THRESHOLD_COLORS = ["#9bb4c5", "#356b91", "#c9652b"]

# Configurações de exportação de gráficos
FIGURE_DPI = 300
FIGURE_FORMATS = ("png", "pdf")

# Parâmetros de fallback para o gerador de dados sintéticos
MOCK_DEFAULT_SEED = 202605

# Especificação exata dos bits efetivos do TAGE (results/tage_configs.csv)
TAGE_CONFIG_MAP = {
    1: (8032, 0.9805, "tage N=7 L=5..130 exp=10,5,6,6,6,6,6,6"),
    2: (16064, 0.9805, "tage N=7 L=5..130 exp=11,6,7,7,7,7,7,7"),
    4: (32128, 0.9805, "tage N=7 L=5..130 exp=12,7,8,8,8,8,8,8"),
    8: (64256, 0.9805, "tage N=7 L=5..130 exp=13,8,9,9,9,9,9,9"),
    16: (128512, 0.9805, "tage N=7 L=5..130 exp=14,9,10,10,10,10,10,10"),
    32: (257024, 0.9805, "tage N=7 L=5..130 exp=15,10,11,11,11,11,11,11"),
    64: (514048, 0.9805, "tage N=7 L=5..130 exp=16,11,12,12,12,12,12,12"),
    128: (1028096, 0.9805, "tage N=7 L=5..130 exp=17,12,13,13,13,13,13,13"),
}
