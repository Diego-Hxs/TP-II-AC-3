#!/usr/bin/env python3
"""Gera a lista de execuções (jobs/jobs.csv) a partir de traces/selected.csv.

Ordem de prioridade (o run_jobs.py executa nesta ordem):
  0  classify   bimodal 8 KB com saída por desvio (classificação dos perfis)
  0  warmcheck  TAGE 128 KB com aquecimento normal e dobrado em 4 programas
  1  main       GShare e TAGE em 1..128 KB (análise principal)
  2  extra      GShare 256 e 512 KB (comparação com GShare 2x/4x maior)

Protocolo por origem do traço:
  SPEC CPU2017  --warmup / --sim                (padrão 50M + 100M)
  servidor      --server-warmup / --server-sim  (padrão 20M + 80M; os traços
                do IPC-1 têm ~100M instruções e o ChampSim reinicia o traço no fim)

Se o teste de aquecimento mostrar diferença > 1% no MPKI, gere de novo com
--warmup 100000000; os job_ids mudam e nada antigo é reaproveitado por engano.
"""
import argparse
import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUDGETS = [1, 2, 4, 8, 16, 32, 64, 128]
EXTRA_GSHARE = [256, 512]
WARMCHECK_N = 4
SEED = 2026


def fmt(n):
    n = int(n)
    return f"{n // 1_000_000}M" if n % 1_000_000 == 0 else str(n)


def job(prio, kind, r, pred, budget, warmup, sim):
    jid = f"{r['program']}__{pred}__{budget}k__w{fmt(warmup)}_s{fmt(sim)}"
    if kind == "classify":
        jid += "__classify"
    return {"priority": prio, "job_id": jid, "kind": kind, "trace": r["trace"], "program": r["program"],
            "suite": r["suite"], "predictor": pred, "budget_kb": budget, "warmup": warmup, "sim": sim}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selected", default=ROOT / "traces/selected.csv")
    ap.add_argument("--out", default=ROOT / "jobs/jobs.csv")
    ap.add_argument("--warmup", type=int, default=50_000_000)
    ap.add_argument("--sim", type=int, default=100_000_000)
    ap.add_argument("--server-warmup", type=int, default=20_000_000)
    ap.add_argument("--server-sim", type=int, default=80_000_000)
    a = ap.parse_args()

    rows = list(csv.DictReader(open(a.selected)))
    def proto(r):
        if r["suite"] == "server":
            return a.server_warmup, a.server_sim
        return a.warmup, a.sim

    jobs = []
    for r in rows:
        jobs.append(job(0, "classify", r, "bimodal", 8, *proto(r)))
    spec = [r for r in rows if r["suite"] == "spec17"]
    for r in random.Random(SEED).sample(spec, min(WARMCHECK_N, len(spec))):
        W, S = proto(r)
        jobs.append(job(0, "warmcheck", r, "tage", 128, W, S))
        jobs.append(job(0, "warmcheck", r, "tage", 128, 2 * W, S))
    for r in rows:
        for b in BUDGETS:
            for p in ("gshare", "tage"):
                jobs.append(job(1, "main", r, p, b, *proto(r)))
    for r in rows:
        for b in EXTRA_GSHARE:
            jobs.append(job(2, "extra", r, "gshare", b, *proto(r)))

    # remove duplicatas (o TAGE 128 KB do warmcheck também é um job "main")
    seen, uniq = set(), []
    for j in jobs:
        if j["job_id"] not in seen:
            seen.add(j["job_id"])
            uniq.append(j)
    uniq.sort(key=lambda j: j["priority"])  # sort estável: mantém a ordem dentro de cada prioridade

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(uniq[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(uniq)
    from collections import Counter
    c = Counter(j["kind"] for j in uniq)
    print(f"{len(uniq)} jobs -> {a.out}  {dict(c)}")


if __name__ == "__main__":
    main()
