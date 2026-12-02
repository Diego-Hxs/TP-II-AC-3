#!/usr/bin/env python3
"""Referência independente do GShare (Seção 3.5, passo 2 do artigo).

Lê o traço do ChampSim, simula um GShare de 2^n contadores de 2 bits (índice =
ip XOR GHR de n bits, contadores iniciando em 1) e conta os erros de direção
só na fase de medição. Opcionalmente roda o champsim_tp e compara o MPKI.

Uso:
  python3 scripts/ref.py TRACO --kb 1 4 16 --warmup 500000 --sim 2000000 --run
  python3 scripts/ref.py TRACO --kb 4 --cpp-json /tmp/s4.json   # usa um stats.json já gerado

Sai com código 1 se alguma diferença relativa de MPKI for >= 5%.
"""
import argparse
import gzip
import json
import lzma
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REC = struct.Struct("<QBB2B4B2Q4Q")  # 64 bytes: ip, is_branch, taken, dst_reg[2], src_reg[4], dst_mem[2], src_mem[4]
REG_SP, REG_FLAGS, REG_IP = 6, 25, 26
TOL = 0.05


def is_conditional(is_branch, dst, src):
    """Mesma classificação do ChampSim (por registradores lidos/escritos)."""
    if not is_branch:
        return False
    reads_sp = REG_SP in src
    reads_flags = REG_FLAGS in src
    reads_ip = REG_IP in src
    reads_other = any(r not in (0, REG_SP, REG_FLAGS, REG_IP) for r in src)
    writes_ip = REG_IP in dst
    return writes_ip and reads_ip and reads_flags and not reads_sp and not reads_other


def n_from_kb(kb):
    bits = kb * 8192
    return (bits // 2).bit_length() - 1  # maior n com 2 * 2^n <= bits


def open_trace(path):
    if path.endswith(".xz"):
        return lzma.open(path, "rb")
    if path.endswith(".gz"):
        return gzip.open(path, "rb")
    return open(path, "rb")


def simulate(path, n, warmup, sim):
    size = 1 << n
    mask = size - 1
    table = [1] * size
    ghr = 0
    total = warmup + sim
    i = cond = miss = 0
    with open_trace(path) as f:
        while i < total:
            buf = f.read(REC.size * 65536)
            if len(buf) < REC.size:
                break
            buf = buf[: len(buf) // REC.size * REC.size]
            for r in REC.iter_unpack(buf):
                i += 1
                if r[1] and is_conditional(r[1], r[3:5], r[5:9]):
                    taken = bool(r[2])
                    k = (r[0] ^ ghr) & mask
                    c = table[k]
                    if i > warmup:
                        cond += 1
                        if (c >= 2) != taken:
                            miss += 1
                    if taken:
                        if c < 3:
                            table[k] = c + 1
                    elif c > 0:
                        table[k] = c - 1
                    ghr = ((ghr << 1) | int(taken)) & mask
                if i >= total:
                    break
    if i < total:
        print(f"AVISO: traço acabou em {i} instruções (< {total}); o ChampSim reiniciaria o traço.", file=sys.stderr)
    return {"cond": cond, "miss": miss, "instr": max(0, min(i, total) - warmup)}


def run_cpp(binary, trace, kb, warmup, sim):
    out = tempfile.mktemp(suffix=".json")
    env = dict(os.environ, TP_PRED="gshare", TP_BUDGET_KB=str(kb), TP_STATS_OUT=out)
    subprocess.run([str(binary), "-w", str(warmup), "-i", str(sim), "--hide-heartbeat", trace],
                   env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace")
    ap.add_argument("--kb", type=int, nargs="+", default=[1, 4, 16])
    ap.add_argument("--warmup", type=int, default=500_000)
    ap.add_argument("--sim", type=int, default=2_000_000)
    ap.add_argument("--run", action="store_true", help="roda o champsim_tp para cada orçamento")
    ap.add_argument("--bin", default=ROOT / "champsim/bin/champsim_tp")
    ap.add_argument("--cpp-json", help="stats.json já gerado (vale para um único --kb)")
    a = ap.parse_args()

    print(f"{'KB':>5} {'n':>3} {'MPKI ref':>10} {'MPKI C++':>10} {'dif. rel.':>10}  veredito")
    ok_all = True
    for kb in a.kb:
        n = n_from_kb(kb)
        ref = simulate(a.trace, n, a.warmup, a.sim)
        mpki_ref = 1000 * ref["miss"] / ref["instr"]

        js = None
        if a.run:
            js = run_cpp(a.bin, a.trace, kb, a.warmup, a.sim)
        elif a.cpp_json and len(a.kb) == 1:
            js = a.cpp_json
        if js is None:
            print(f"{kb:>5} {n:>3} {mpki_ref:>10.3f} {'-':>10} {'-':>10}  (sem comparação; use --run ou --cpp-json)")
            continue

        s = json.load(open(js))
        mpki_cpp = 1000 * s["cond_mispredicts"] / a.sim
        diff = abs(mpki_cpp - mpki_ref) / max(mpki_ref, 1e-9)
        ok = diff < TOL
        ok_all &= ok
        print(f"{kb:>5} {n:>3} {mpki_ref:>10.3f} {mpki_cpp:>10.3f} {diff*100:>9.2f}%  {'OK' if ok else 'FALHOU'}"
              f"   (erros: ref={ref['miss']} C++={s['cond_mispredicts']}; cond: ref={ref['cond']} C++={s['cond_branches']})")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
