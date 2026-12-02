#!/usr/bin/env python3
"""Gera e verifica a tabela de configurações do TAGE por orçamento (Pessoa 2).

Reproduz a regra de escala da Seção 3.1 do artigo:
  - preditor base sem tags (T0): contadores de 2 bits;
  - N = 7 tabelas com tags parciais (T1..T7), L(1) = 5, L(7) = 130,
    L(i) = floor(alpha^(i-1) * L(1) + 0.5) => {5, 9, 15, 25, 44, 76, 130};
  - larguras de tag fixas: W = {9, 9, 10, 10, 11, 11, 12};
  - entrada de Ti: 3 (predição) + W[i] (tag) + 1 (utilidade) bits;
  - configuração-base (k = 0): expoentes (13, 9, 9, 9, 9, 9, 9, 9);
  - referência: base + k (maior inteiro k tal que expoentes >= 1 e bits <= B);
  - busca exaustiva em {-1, 0, +1}^8 para maximizar bits <= B; desempates:
    (1) menor soma dos módulos das diferenças em relação à referência,
    (2) menor vetor de expoentes em ordem lexicográfica.

Uso:
  python3 scripts/tage_configs.py                # imprime tabela legível
  python3 scripts/tage_configs.py --csv OUT.csv  # salva CSV
  python3 scripts/tage_configs.py --latex        # imprime linhas LaTeX
"""
import argparse
import csv
import itertools
import math
from pathlib import Path

NHIST = 7
MIN_HIST = 5
MAX_HIST = 130
BASE_EXPS = (13, 9, 9, 9, 9, 9, 9, 9)
TAG_WIDTHS = (0, 9, 9, 10, 10, 11, 11, 12)
ENTRY_WIDTHS = (2,) + tuple(3 + w + 1 for w in TAG_WIDTHS[1:])
BUDGETS_KB = (1, 2, 4, 8, 16, 32, 64, 128)


def history_lengths():
    alpha = (MAX_HIST / MIN_HIST) ** (1.0 / (NHIST - 1))
    return tuple(int(math.floor((alpha ** (i - 1)) * MIN_HIST + 0.5)) for i in range(1, NHIST + 1))


def total_bits(exps):
    return sum(ENTRY_WIDTHS[i] << exps[i] for i in range(len(exps)))


def select_config(budget_kb):
    B = budget_kb * 8192
    k = 20
    while True:
        ref = tuple(e + k for e in BASE_EXPS)
        if all(1 <= e <= 30 for e in ref) and total_bits(ref) <= B:
            break
        k -= 1
        if k < -20:
            raise ValueError(f"Orçamento pequeno demais: {budget_kb} KB")

    ref_bits = total_bits(ref)
    best = None
    for deltas in itertools.product((-1, 0, 1), repeat=len(BASE_EXPS)):
        exps = tuple(ref[i] + deltas[i] for i in range(len(BASE_EXPS)))
        if not all(1 <= e <= 30 for e in exps):
            continue
        b = total_bits(exps)
        if b > B:
            continue
        l1 = sum(abs(d) for d in deltas)
        key = (-b, l1, exps)
        if best is None or key < best[0]:
            best = (key, b, l1, exps)

    _, eff_bits, l1, exps = best
    return {
        "budget_kb": budget_kb,
        "nominal_bits": B,
        "k": k,
        "ref_exps": ref,
        "ref_bits": ref_bits,
        "ref_ratio": ref_bits / B,
        "exps": exps,
        "effective_bits": eff_bits,
        "eff_ratio": eff_bits / B,
        "l1_dist": l1,
        "config": f"tage N={NHIST} L={MIN_HIST}..{MAX_HIST} exp=" + ",".join(map(str, exps)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budgets", type=int, nargs="+", default=list(BUDGETS_KB))
    ap.add_argument("--csv", type=Path, help="salva a tabela em CSV")
    ap.add_argument("--latex", action="store_true", help="imprime linhas formatadas para LaTeX")
    a = ap.parse_args()

    L = history_lengths()
    rows = [select_config(kb) for kb in a.budgets]

    if a.csv:
        a.csv.parent.mkdir(parents=True, exist_ok=True)
        fields = [
            "budget_kb", "nominal_bits", "k", "ref_exps", "ref_bits", "ref_ratio",
            "exps", "effective_bits", "eff_ratio", "l1_dist", "config",
        ]
        with open(a.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
            w.writeheader()
            for r in rows:
                out = dict(r)
                out["ref_exps"] = ",".join(map(str, r["ref_exps"]))
                out["exps"] = ",".join(map(str, r["exps"]))
                out["ref_ratio"] = f"{r['ref_ratio']:.4f}"
                out["eff_ratio"] = f"{r['eff_ratio']:.4f}"
                w.writerow(out)
        print(f"Salvo em {a.csv}")

    if a.latex:
        def fmt_int_pt(v):
            return f"{v:,}".replace(",", ".")

        for r in rows:
            exps_str = "(" + ", ".join(map(str, r["exps"])) + ")"
            ratio_pct = f"{r['eff_ratio']*100:.2f}".replace(".", ",") + "\\%"
            k_str = "0" if r["k"] == 0 else f"{r['k']:+d}"
            print(
                f"{r['budget_kb']}~KB & {fmt_int_pt(r['nominal_bits'])} & ${k_str}$ & "
                f"${exps_str}$ & {fmt_int_pt(r['effective_bits'])} & {ratio_pct} \\\\"
            )
        return

    print(f"Históricos geométricos L(1..{NHIST}): {L}")
    print(f"Larguras de tag W(1..{NHIST}):        {TAG_WIDTHS[1:]}")
    print(f"Bits por entrada (T0..T{NHIST}):      {ENTRY_WIDTHS}")
    print()
    hdr = f"{'KB':>4} {'Nom (b)':>9} {'k':>3} {'Ref (b)':>9} {'Ref%':>7} {'Expoentes (T0..T7)':>26} {'Efet (b)':>9} {'Efet/Nom':>9}"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        es = ",".join(map(str, r["exps"]))
        print(
            f"{r['budget_kb']:4d} {r['nominal_bits']:9d} {r['k']:+3d} {r['ref_bits']:9d} "
            f"{r['ref_ratio']*100:6.2f}% {es:>26} {r['effective_bits']:9d} {r['eff_ratio']:9.4f}"
        )


if __name__ == "__main__":
    main()
