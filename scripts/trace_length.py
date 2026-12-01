#!/usr/bin/env python3
"""Conta quantas instruções cada traço tem (registros de 64 bytes).

Importante: o ChampSim REINICIA o traço do começo quando ele acaba, sem avisar.
Por isso a metodologia exclui traços com menos de 150M instruções
(50M de aquecimento + 100M de medição).

Uso: python3 scripts/trace_length.py traces/*.xz [--min 150000000] [--ok-list ok.txt]
"""
import argparse
import gzip
import lzma
import sys

RECORD = 64
CHUNK = 1 << 24


def count(path):
    opener = lzma.open if path.endswith(".xz") else gzip.open if path.endswith(".gz") else open
    n = 0
    with opener(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            n += len(b)
    return n // RECORD


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("traces", nargs="+")
    ap.add_argument("--min", type=int, default=150_000_000)
    ap.add_argument("--ok-list", help="grava aqui os nomes dos traços com comprimento >= --min")
    a = ap.parse_args()

    ok = []
    print("trace,instructions,ok")
    for t in a.traces:
        n = count(t)
        good = n >= a.min
        print(f"{t},{n},{int(good)}", flush=True)
        if good:
            ok.append(t.rsplit("/", 1)[-1])
    if a.ok_list:
        with open(a.ok_list, "w") as f:
            f.write("\n".join(ok) + "\n")
        print(f"{len(ok)} traços ok -> {a.ok_list}", file=sys.stderr)


if __name__ == "__main__":
    main()
