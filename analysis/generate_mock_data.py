#!/usr/bin/env python3
"""Gera dados sintéticos reprodutíveis no formato oficial de results/results.csv.

Produz exatamente as 669 linhas esperadas de jobs/jobs.csv (35 programas reais
de traces/selected.csv):
  - 35 execuções `classify` (bimodal 8 KB)
  -  8 execuções `warmcheck` (TAGE 128 KB com aquecimento normal e dobrado em 4 SPEC17)
  - 556 execuções `main` (GShare e TAGE em 1..128 KB, sem duplicar os 4 warmcheck 50M)
  - 70 execuções `extra` (GShare em 256 e 512 KB)

As curvas de MPKI e IPC são modeladas por perfil (`regular`, `dependente_de_dados`,
`grande_footprint`) para exercitar todos os ramos lógicos de G(B), B*, B*_prim,
limiares tau, censura (<= 1 KB e > 128 KB), comparação 2x/4x, warmcheck e LOO.

Uso:
  python3 analysis/generate_mock_data.py
  python3 analysis/generate_mock_data.py --out results/mock_results.csv --seed 202605
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analysis.config import (
    DEFAULT_JOBS_CSV,
    DEFAULT_MOCK_CSV,
    DEFAULT_PROFILES_CSV,
    MOCK_DEFAULT_SEED,
    REQUIRED_COLUMNS,
    TAGE_CONFIG_MAP,
)


# Parâmetros sintéticos por perfil (projetados para refletir comportamento realista
# de preditores e exercitar B* finito, censura >128 KB, pequena não-monotonicidade
# em baixo orçamento e contraste claro entre perfis).
PROFILE_PARAMS = {
    "regular": {
        "base_mpki_range": (0.4, 4.2),
        "base_ipc_range": (1.45, 2.55),
        "branch_rate_range": (0.07, 0.14),
        "cpi_penalty_per_mpki": 0.015,
        # Fração de MPKI residual em função de log2(B) para GShare e TAGE
        "gshare_decay": 0.13,
        "gshare_floor": 0.35,
        # No perfil regular, ambos saturam cedo; TAGE tem pequena vantagem (~0.6-1.4% IPC)
        "tage_mpki_factor_by_b": {
            1: 1.04,
            2: 0.99,
            4: 0.94,
            8: 0.90,
            16: 0.87,
            32: 0.84,
            64: 0.81,
            128: 0.79,
        },
        # Ganho estrutural direto de IPC por redução de stalls de controle
        "ipc_gain_offset_by_b": {
            1: -0.004,
            2: 0.001,
            4: 0.004,
            8: 0.006,
            16: 0.008,
            32: 0.010,
            64: 0.012,
            128: 0.013,
        },
    },
    "dependente_de_dados": {
        "base_mpki_range": (9.0, 21.0),
        "base_ipc_range": (0.45, 1.35),
        "branch_rate_range": (0.11, 0.19),
        "cpi_penalty_per_mpki": 0.028,
        "gshare_decay": 0.09,
        "gshare_floor": 0.52,
        # Em 1 KB as 7 tabelas do TAGE têm poucas entradas; a partir de 4 KB o histórico
        # longo (até 130 bits) derruba o MPKI e gera ganho robusto de IPC (>5% a partir de 16 KB)
        "tage_mpki_factor_by_b": {
            1: 1.03,
            2: 0.93,
            4: 0.78,
            8: 0.67,
            16: 0.59,
            32: 0.54,
            64: 0.51,
            128: 0.49,
        },
        "ipc_gain_offset_by_b": {
            1: -0.006,
            2: 0.008,
            4: 0.025,
            8: 0.044,
            16: 0.061,
            32: 0.072,
            64: 0.080,
            128: 0.086,
        },
    },
    "grande_footprint": {
        "base_mpki_range": (5.5, 14.5),
        "base_ipc_range": (0.65, 1.40),
        "branch_rate_range": (0.12, 0.21),
        "cpi_penalty_per_mpki": 0.022,
        "gshare_decay": 0.14,
        "gshare_floor": 0.34,
        # Em grande footprint, colisões de tags penalizam TAGE até 4-8 KB;
        # vantagem de 1% aparece em 16 KB, 2% em 32 KB e não chega a 5% até 128 KB.
        # Incluímos leve pico transitório em 4 KB em alguns programas para testar B*_prim vs B*.
        "tage_mpki_factor_by_b": {
            1: 1.11,
            2: 1.05,
            4: 0.97,
            8: 0.91,
            16: 0.83,
            32: 0.76,
            64: 0.71,
            128: 0.68,
        },
        "ipc_gain_offset_by_b": {
            1: -0.014,
            2: -0.006,
            4: 0.003,
            8: 0.009,
            16: 0.017,
            32: 0.026,
            64: 0.034,
            128: 0.039,
        },
    },
}

# Variações determinísticas simuladas no warmcheck (TAGE 128 KB: 100M vs 50M)
# Exercita tanto casos dentro do limiar de 1% quanto casos acima de 1%.
MOCK_WARMCHECK_MPKI_DELTA = {
    "605.mcf_s": 0.0065,        # +0.65% -> ok
    "627.cam4_s": 0.0950,       # +9.50% -> ACIMA DO LIMITE
    "648.exchange2_s": -0.0135, # -1.35% -> ACIMA DO LIMITE
    "649.fotonik3d_s": 0.0005,  # +0.05% -> ok
}


def predictor_metadata(predictor: str, budget_kb: int) -> tuple[int, float, str]:
    """Retorna (storage_bits, eff_ratio, config) exatamente no padrão do simulador."""
    nominal_bits = budget_kb * 8192
    if predictor == "bimodal":
        n = int(round(math.log2(nominal_bits // 2)))
        return nominal_bits, 1.0, f"bimodal n={n}"
    if predictor == "gshare":
        n = int(round(math.log2(nominal_bits // 2)))
        return nominal_bits, 1.0, f"gshare n={n} hist={n}"
    if predictor == "tage":
        if budget_kb not in TAGE_CONFIG_MAP:
            raise ValueError(f"Orçamento TAGE não suportado: {budget_kb} KB")
        return TAGE_CONFIG_MAP[budget_kb]
    raise ValueError(f"Preditor desconhecido: {predictor}")


def build_program_baselines(profiles_path: Path, rng: np.random.Generator) -> dict[str, dict]:
    """Cria características sintéticas estáveis por programa respeitando seu perfil real."""
    baselines: dict[str, dict] = {}
    with profiles_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        prog = row["program"]
        profile = row["profile"]
        spec = PROFILE_PARAMS[profile]

        # Se M_ref estiver disponível no profiles.csv, ancoramos perto da ordem de grandeza real
        # somando ruído sintético para não copiar números reais.
        lo_m, hi_m = spec["base_mpki_range"]
        base_mpki = float(rng.uniform(lo_m, hi_m))
        base_ipc = float(rng.uniform(*spec["base_ipc_range"]))
        branch_rate = float(rng.uniform(*spec["branch_rate_range"]))
        prog_tage_affinity = float(rng.normal(0.0, 0.0055))
        prog_gshare_slope = float(rng.uniform(0.85, 1.15))

        baselines[prog] = {
            "profile": profile,
            "base_mpki": base_mpki,
            "base_ipc": base_ipc,
            "branch_rate": branch_rate,
            "tage_affinity": prog_tage_affinity,
            "gshare_slope": prog_gshare_slope,
        }
    return baselines


def simulate_metrics(
    job: dict,
    baseline: dict,
    rng: np.random.Generator,
    cache_50m: dict[str, tuple[float, float]],
) -> dict:
    """Computa métricas sintéticas consistentes (instructions, cycles, ipc, mpki, etc.)."""
    prog = job["program"]
    suite = job["suite"]
    predictor = job["predictor"]
    budget_kb = int(job["budget_kb"])
    warmup = int(job["warmup"])
    sim = int(job["sim"])
    profile = baseline["profile"]
    spec = PROFILE_PARAMS[profile]

    instructions = sim + int(rng.integers(0, 3))
    cond_branches = int(round(instructions * baseline["branch_rate"]))
    log_b = math.log2(budget_kb)  # 1 KB -> 0, 128 KB -> 7, 512 KB -> 9

    # Curva base do GShare para este programa e orçamento
    gshare_decay_factor = spec["gshare_floor"] + (1.0 - spec["gshare_floor"]) * math.exp(
        -spec["gshare_decay"] * baseline["gshare_slope"] * log_b
    )
    gshare_mpki_ref = baseline["base_mpki"] * gshare_decay_factor
    # Pequena melhora adicional do GShare em 256/512 KB (especialmente em grande footprint)
    if budget_kb >= 256:
        extra_gain = 0.045 if profile == "grande_footprint" else 0.018
        steps_above_128 = math.log2(budget_kb / 128)
        gshare_mpki_ref *= max(0.55, 1.0 - extra_gain * steps_above_128)

    # Relação consistente CPI = 1/IPC_base + alpha * (MPKI - MPKI_8k)
    mpki_8k = baseline["base_mpki"] * (
        spec["gshare_floor"] + (1.0 - spec["gshare_floor"]) * math.exp(
            -spec["gshare_decay"] * baseline["gshare_slope"] * 3.0
        )
    )
    cpi_gshare = max(0.22, (1.0 / baseline["base_ipc"]) + spec["cpi_penalty_per_mpki"] * (gshare_mpki_ref - mpki_8k))
    ipc_gshare = 1.0 / cpi_gshare

    if predictor == "bimodal":
        # Bimodal 8 KB tem MPKI moderadamente maior que GShare 8 KB
        bimodal_penalty = {"regular": 1.18, "dependente_de_dados": 1.32, "grande_footprint": 1.24}[profile]
        mpki = max(0.05, gshare_mpki_ref * bimodal_penalty * float(rng.uniform(0.97, 1.03)))
        cpi = max(0.22, cpi_gshare + spec["cpi_penalty_per_mpki"] * (mpki - gshare_mpki_ref))
        ipc = 1.0 / cpi
    elif predictor == "gshare":
        noise = float(rng.uniform(0.992, 1.008))
        mpki = max(0.02, gshare_mpki_ref * noise)
        # Pequena variação adicional de IPC coerente com o ganho de MPKI em 256/512 KB
        if budget_kb >= 256:
            extra_ipc_boost = (0.010 if profile == "grande_footprint" else 0.004) * math.log2(budget_kb / 128)
            ipc = ipc_gshare * (1.0 + extra_ipc_boost) * float(rng.uniform(0.998, 1.002))
        else:
            ipc = ipc_gshare * float(rng.uniform(0.998, 1.002))
    elif predictor == "tage":
        is_doubled_warmup = job["kind"] == "warmcheck" and suite == "spec17" and warmup == 100_000_000
        if is_doubled_warmup and prog in cache_50m:
            base_m, base_i = cache_50m[prog]
            delta = MOCK_WARMCHECK_MPKI_DELTA.get(prog, 0.003)
            mpki = max(0.001, base_m * (1.0 + delta))
            # IPC reage de maneira coerente à mudança de MPKI no aquecimento dobrado
            ipc = max(0.10, base_i * (1.0 - 0.12 * delta))
        else:
            mpki_factor = spec["tage_mpki_factor_by_b"][budget_kb]
            # Ruído controlado por programa/orçamento para dispersão realista no LOO
            mpki = max(0.001, gshare_mpki_ref * mpki_factor * float(rng.uniform(0.96, 1.04)))
            target_gain = spec["ipc_gain_offset_by_b"][budget_kb] + baseline["tage_affinity"]
            # Leve variação por orçamento para simular discretização das tabelas
            target_gain += float(rng.normal(0.0, 0.0025))
            ipc = max(0.10, ipc_gshare * (1.0 + target_gain))
            if job["kind"] == "warmcheck" and warmup == 50_000_000:
                cache_50m[prog] = (mpki, ipc)
    else:
        raise ValueError(f"Preditor inesperado: {predictor}")

    cond_mispredicts = max(1, int(round(mpki * instructions / 1000.0)))
    cond_mispredicts = min(cond_mispredicts, cond_branches)
    mpki_exact = round(1000.0 * cond_mispredicts / instructions, 6)

    cycles = max(1, int(round(instructions / ipc)))
    ipc_exact = round(instructions / cycles, 6)

    storage_bits, eff_ratio, config_str = predictor_metadata(predictor, budget_kb)
    base_sec = 420 if suite == "server" else 760
    pred_mult = {"bimodal": 0.9, "gshare": 1.0, "tage": 1.25}[predictor]
    sim_seconds = int(round(base_sec * pred_mult * float(rng.uniform(0.75, 1.35))))

    return {
        "job_id": job["job_id"],
        "kind": job["kind"],
        "program": prog,
        "suite": suite,
        "trace": job["trace"],
        "predictor": predictor,
        "budget_kb": budget_kb,
        "storage_bits": storage_bits,
        "eff_ratio": eff_ratio,
        "config": config_str,
        "warmup": warmup,
        "sim": sim,
        "instructions": instructions,
        "cycles": cycles,
        "ipc": ipc_exact,
        "cond_branches": cond_branches,
        "cond_mispredicts": cond_mispredicts,
        "mpki": mpki_exact,
        "sim_seconds": sim_seconds,
    }


def generate_mock_csv(
    jobs_path: Path = DEFAULT_JOBS_CSV,
    profiles_path: Path = DEFAULT_PROFILES_CSV,
    out_path: Path = DEFAULT_MOCK_CSV,
    seed: int = MOCK_DEFAULT_SEED,
) -> Path:
    """Gera o arquivo CSV sintético completo e retorna seu caminho."""
    rng = np.random.default_rng(seed)

    with jobs_path.open(newline="", encoding="utf-8") as f:
        jobs = list(csv.DictReader(f))

    baselines = build_program_baselines(profiles_path, rng)
    missing_progs = sorted({j["program"] for j in jobs} - set(baselines))
    if missing_progs:
        raise ValueError(f"Programas sem perfil em {profiles_path}: {missing_progs}")

    # Garante que warmcheck 50M venha antes de 100M para calcular variação pareada exata
    cache_50m: dict[str, tuple[float, float]] = {}
    rows = []
    for job in jobs:
        rows.append(simulate_metrics(job, baselines[job["program"]], rng, cache_50m))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=REQUIRED_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Gera results/mock_results.csv no formato oficial da Seção 6 do README."
    )
    parser.add_argument("--jobs", type=Path, default=DEFAULT_JOBS_CSV, help="Caminho para jobs/jobs.csv")
    parser.add_argument("--profiles", type=Path, default=DEFAULT_PROFILES_CSV, help="Caminho para results/profiles.csv")
    parser.add_argument("--out", type=Path, default=DEFAULT_MOCK_CSV, help="CSV sintético de saída")
    parser.add_argument("--seed", type=int, default=MOCK_DEFAULT_SEED, help="Semente aleatória fixa")
    args = parser.parse_args()

    out = generate_mock_csv(args.jobs, args.profiles, args.out, args.seed)
    with out.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    by_kind: dict[str, int] = {}
    for r in rows:
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1
    print(f"CSV sintético gerado: {out} ({len(rows)} linhas, seed={args.seed}) | por kind: {by_kind}")


if __name__ == "__main__":
    main()
