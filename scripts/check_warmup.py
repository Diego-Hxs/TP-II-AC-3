#!/usr/bin/env python3
"""Compara o MPKI do TAGE 128 KB com aquecimento normal e dobrado."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, default=ROOT / "results/results.csv")
    ap.add_argument("--threshold", type=float, default=1.0, help="variação absoluta máxima em %%")
    ap.add_argument("--expect", type=int, default=4, help="número de pares esperados")
    a = ap.parse_args()

    with a.results.open(newline="") as f:
        rows = list(csv.DictReader(f))

    groups = defaultdict(list)
    for r in rows:
        if r["kind"] == "warmcheck" and r["predictor"] == "tage" and int(r["budget_kb"]) == 128:
            groups[(r["program"], r["suite"], int(r["sim"]))].append(r)

    print(f"{'programa':22} {'base':>10} {'dobrado':>10} {'variação':>10}  situação")
    failures = 0
    for (program, suite, sim), pair in sorted(groups.items()):
        if len(pair) != 2:
            print(f"{program:22} esperava 2 execuções, encontrou {len(pair)}")
            failures += 1
            continue
        normal, doubled = sorted(pair, key=lambda r: int(r["warmup"]))
        w0, w1 = int(normal["warmup"]), int(doubled["warmup"])
        if w1 != 2 * w0:
            print(f"{program:22} aquecimentos não formam um par dobrado: {w0} e {w1}")
            failures += 1
            continue
        m0, m1 = float(normal["mpki"]), float(doubled["mpki"])
        if m0 == 0:
            change = 0.0 if m1 == 0 else float("inf")
        else:
            change = 100 * (m1 - m0) / m0
        bad = abs(change) > a.threshold
        failures += int(bad)
        label = "ACIMA DO LIMITE" if bad else "ok"
        print(f"{program:22} {m0:10.6f} {m1:10.6f} {change:+9.4f}%  {label}")

    if len(groups) != a.expect:
        print(f"ERRO: {len(groups)} pares encontrados; esperava {a.expect}. Junte os CSVs das duas máquinas.")
        raise SystemExit(2)
    if failures:
        print(f"ERRO: {failures} problema(s). Se alguma variação exceder {a.threshold:.2f}%, revise o aquecimento.")
        print("Conforme o README: python3 scripts/make_jobs.py --warmup 100000000")
        raise SystemExit(1)
    print(f"OK: {len(groups)} pares; nenhuma variação absoluta excede {a.threshold:.2f}%.")


if __name__ == "__main__":
    main()
