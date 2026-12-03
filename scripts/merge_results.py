#!/usr/bin/env python3
"""Une CSVs coletados pelas máquinas, com uma linha por job_id."""
import argparse
import csv
from collections import Counter
from pathlib import Path

from collect import FIELDS

ROOT = Path(__file__).resolve().parent.parent


def read_rows(path):
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise SystemExit(f"{path}: cabeçalho diferente do formato fixo de results.csv")
        return list(reader)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+", type=Path, help="CSVs produzidos por scripts/collect.py")
    ap.add_argument("--out", type=Path, default=ROOT / "results/results.csv")
    ap.add_argument("--jobs", type=Path, default=ROOT / "jobs/jobs.csv")
    ap.add_argument("--require-complete", action="store_true", help="falha se faltar algum job de jobs.csv")
    a = ap.parse_args()

    merged = {}
    origins = {}
    for path in a.inputs:
        rows = read_rows(path)
        print(f"{path}: {len(rows)} linhas")
        for row in rows:
            jid = row["job_id"]
            if jid in merged and merged[jid] != row:
                raise SystemExit(f"job_id com resultados divergentes em {origins[jid]} e {path}: {jid}")
            merged[jid] = row
            origins[jid] = path

    jobs = list(csv.DictReader(a.jobs.open(newline="")))
    order = {j["job_id"]: i for i, j in enumerate(jobs)}
    unknown = sorted(set(merged) - set(order))
    if unknown:
        raise SystemExit(f"{len(unknown)} job_ids ausentes de {a.jobs}; primeiro: {unknown[0]}")

    rows = sorted(merged.values(), key=lambda r: order[r["job_id"]])
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    counts = Counter(r["kind"] for r in rows)
    print(f"{len(rows)} jobs únicos -> {a.out}  {dict(counts)}")

    if a.require_complete:
        missing = [j["job_id"] for j in jobs if j["job_id"] not in merged]
        if missing:
            print(f"ERRO: {len(missing)} jobs ausentes; primeiros:")
            for jid in missing[:10]:
                print(f"  {jid}")
            raise SystemExit(1)
        print(f"Cobertura completa: {len(jobs)} jobs de {a.jobs}")


if __name__ == "__main__":
    main()
