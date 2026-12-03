#!/usr/bin/env python3
"""Junta todos os jobs concluídos em results/results.csv (o CSV que a pessoa 5 usa).

Colunas (formato fixo, combinado no dia 1):
  job_id, kind, program, suite, trace, predictor, budget_kb, storage_bits,
  eff_ratio, config, warmup, sim, instructions, cycles, ipc,
  cond_branches, cond_mispredicts, mpki, sim_seconds

- mpki = erros de DIREÇÃO em desvios condicionais por mil instruções (fase de medição)
- eff_ratio = storage_bits / (budget_kb * 8192)  (razão efetivo/nominal)
"""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIELDS = ["job_id", "kind", "program", "suite", "trace", "predictor", "budget_kb", "storage_bits", "eff_ratio",
          "config", "warmup", "sim", "instructions", "cycles", "ipc", "cond_branches", "cond_mispredicts", "mpki",
          "sim_seconds"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=ROOT / "results/raw")
    ap.add_argument("--out", default=ROOT / "results/results.csv")
    ap.add_argument("--jobs", type=Path, default=None,
                    help="se informado, coleta apenas os job_ids deste CSV de jobs")
    a = ap.parse_args()

    expected = None
    if a.jobs:
        expected = {j["job_id"] for j in csv.DictReader(a.jobs.open(newline=""))}

    rows = []
    for d in sorted(Path(a.raw).iterdir()):
        if expected is not None and d.name not in expected:
            continue
        if not (d / "DONE").exists():
            continue
        j = json.loads((d / "job.json").read_text())
        s = json.loads((d / "stats.json").read_text())
        c = json.loads((d / "champsim.json").read_text())[-1]["roi"]["cores"][0]
        instr, cyc = c["instructions"], c["cycles"]
        rows.append({
            "job_id": j["job_id"], "kind": j["kind"], "program": j["program"], "suite": j["suite"],
            "trace": j["trace"], "predictor": j["predictor"], "budget_kb": int(j["budget_kb"]),
            "storage_bits": s["storage_bits"], "eff_ratio": round(s["storage_bits"] / (int(j["budget_kb"]) * 8192), 4),
            "config": s["config"], "warmup": j["warmup"], "sim": j["sim"], "instructions": instr, "cycles": cyc,
            "ipc": round(instr / cyc, 6), "cond_branches": s["cond_branches"],
            "cond_mispredicts": s["cond_mispredicts"], "mpki": round(1000 * s["cond_mispredicts"] / instr, 6),
            "sim_seconds": (d / "DONE").read_text().strip(),
        })
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} jobs concluídos -> {a.out}")


if __name__ == "__main__":
    main()
