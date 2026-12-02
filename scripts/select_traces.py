#!/usr/bin/env python3
"""Seleciona UM traço por programa, com semente fixa (regra registrada antes dos experimentos).

SPEC CPU2017: entre os traços de cada programa em traces/spec2017_all.txt,
escolhe um ao acaso com random.Random(SEED). Sorteio em vez de "o primeiro"
para não favorecer trechos iniciais (ex.: fotonik3d_s-1B é a inicialização).

Servidor: traços server_* do IPC-1, na conversão de Feliu et al. (2023).
Cada traço é tratado como um programa. Passe a lista dos traços com pelo
menos 100M instruções em --server-list; sorteiam-se --server-n deles.
(Os srv_* do CVP-1 têm ~30M instruções e ficam de fora.)

Saída: traces/selected.csv (trace, program, suite, url).
"""
import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path

SEED = 2026
SPEC_URL = "https://dpc3.compas.cs.stonybrook.edu/champsim-traces/speccpu/"
ROOT = Path(__file__).resolve().parent.parent


def read_list(path):
    return [l.strip() for l in open(path) if l.strip() and not l.startswith("#")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec-list", default=ROOT / "traces/spec2017_all.txt")
    ap.add_argument("--server-list", help="arquivo com um nome de traço de servidor por linha")
    ap.add_argument("--server-n", type=int, default=15)
    ap.add_argument("--out", default=ROOT / "traces/selected.csv")
    a = ap.parse_args()

    rng = random.Random(SEED)
    rows = []

    by_prog = defaultdict(list)
    for t in read_list(a.spec_list):
        by_prog[t.rsplit("-", 1)[0]].append(t)
    for prog in sorted(by_prog):
        t = rng.choice(sorted(by_prog[prog]))
        rows.append({"trace": t, "program": prog, "suite": "spec17", "url": SPEC_URL + t})

    if a.server_list:
        srv = sorted(read_list(a.server_list))
        pick = sorted(rng.sample(srv, min(a.server_n, len(srv))))
        for t in pick:
            prog = t.split(".")[0]  # ex.: server_003
            rows.append({"trace": t, "program": prog, "suite": "server", "url": ""})

    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["trace", "program", "suite", "url"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} traços -> {a.out}")
    for r in rows:
        print(f"  {r['suite']:7} {r['trace']}")


if __name__ == "__main__":
    main()
