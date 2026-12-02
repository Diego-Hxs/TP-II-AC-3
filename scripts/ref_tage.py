#!/usr/bin/env python3
"""Referência independente do TAGE (Seção 3.5, passo 2 do artigo).

Implementa o TAGE puro de Seznec & Michaud (2006) de forma independente em
Python (com opção de usar o índice clássico de dobramento simples do CBP-2/gem5
para validação cruzada contra implementação canônica, ou dobramento duplo),
lê um traço no formato do ChampSim e compara o MPKI obtido com o binário
champsim_tp (TP_PRED=tage).

Uso:
  python3 scripts/ref_tage.py TRACO --kb 1 4 8 32 --warmup 500000 --sim 2000000 --run
  python3 scripts/ref_tage.py TRACO --kb 8 --mode classic --run

Sai com código 1 se alguma diferença relativa de MPKI for >= 5% ou se
storage_bits / config divergirem da tabela de configurações.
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

from tage_configs import NHIST, TAG_WIDTHS, history_lengths, select_config

ROOT = Path(__file__).resolve().parent.parent
REC = struct.Struct("<QBB2B4B2Q4Q")
REG_SP, REG_FLAGS, REG_IP = 6, 25, 26
PATH_HIST_BITS = 16
PATH_HIST_MASK = (1 << PATH_HIST_BITS) - 1
U_RESET_PERIOD = 1 << 18
TOL = 0.05


def is_conditional(is_branch, dst, src):
    if not is_branch:
        return False
    reads_sp = REG_SP in src
    reads_flags = REG_FLAGS in src
    reads_ip = REG_IP in src
    reads_other = any(r not in (0, REG_SP, REG_FLAGS, REG_IP) for r in src)
    writes_ip = REG_IP in dst
    return writes_ip and reads_ip and reads_flags and not reads_sp and not reads_other


def open_trace(path):
    if path.endswith(".xz"):
        return lzma.open(path, "rb")
    if path.endswith(".gz"):
        return gzip.open(path, "rb")
    return open(path, "rb")


class FoldedHistory:
    __slots__ = ("comp", "clen", "olen", "outpoint", "mask")

    def __init__(self, olen, clen):
        self.comp = 0
        self.olen = olen
        self.clen = clen
        self.outpoint = olen % clen
        self.mask = (1 << clen) - 1

    def update(self, new_bit, old_bit):
        c = (self.comp << 1) | new_bit
        c ^= old_bit << self.outpoint
        c ^= c >> self.clen
        self.comp = c & self.mask


class RefTage:
    """Implementação independente de referência do TAGE puro (Seznec & Michaud, 2006)."""

    def __init__(self, exps, mode="match"):
        self.exps = exps
        self.mode = mode  # "classic" = dobramento simples CBP-2/gem5; "match" = dobramento duplo de tage.cc
        self.L = (0,) + history_lengths()
        self.base_mask = (1 << exps[0]) - 1
        self.base = [1] * (1 << exps[0])
        self.masks = [0] + [(1 << exps[i]) - 1 for i in range(1, NHIST + 1)]
        self.tmasks = [0] + [(1 << TAG_WIDTHS[i]) - 1 for i in range(1, NHIST + 1)]

        # Cada entrada: [ctr, tag, u]
        self.ctr = [None] + [[0] * (1 << exps[i]) for i in range(1, NHIST + 1)]
        self.tag = [None] + [[0] * (1 << exps[i]) for i in range(1, NHIST + 1)]
        self.u = [None] + [[0] * (1 << exps[i]) for i in range(1, NHIST + 1)]

        self.ghist = [0] * 512
        self.pt = 0
        self.phist = 0
        self.ch_i0 = [None] + [FoldedHistory(self.L[i], exps[i]) for i in range(1, NHIST + 1)]
        self.ch_i1 = [None]
        for i in range(1, NHIST + 1):
            c2 = (exps[i] + 1) if (exps[i] + 1 != TAG_WIDTHS[i]) else (exps[i] - 1)
            self.ch_i1.append(FoldedHistory(self.L[i], c2))
        self.ch_t0 = [None] + [FoldedHistory(self.L[i], TAG_WIDTHS[i]) for i in range(1, NHIST + 1)]
        self.ch_t1 = [None] + [FoldedHistory(self.L[i], TAG_WIDTHS[i] - 1) for i in range(1, NHIST + 1)]

        self.use_alt_on_na = 0
        self.tick = 0
        self.reset_odd = False
        self.rng = 0x9E3779B9

    def _next_rand(self):
        x = self.rng
        x = (x ^ (x << 13)) & 0xFFFFFFFF
        x = (x ^ (x >> 17)) & 0xFFFFFFFF
        x = (x ^ (x << 5)) & 0xFFFFFFFF
        self.rng = x
        return x

    def _path_mix(self, A, size, bank):
        logg = self.exps[bank]
        mask = self.masks[bank]
        A &= (1 << size) - 1
        A1 = A & mask
        A2 = (A >> logg) & mask
        if size > 2 * logg:
            A2 ^= (A >> (2 * logg)) & mask
        rot = bank % logg
        if rot:
            A2 = ((A2 << rot) & mask) | (A2 >> (logg - rot))
            A = A1 ^ A2
            A = ((A << rot) & mask) | (A >> (logg - rot))
        else:
            A = A1 ^ A2
        return A & mask

    def track_other(self, ip):
        pb = ((ip >> 2) ^ ip) & 1
        self.phist = ((self.phist << 1) | pb) & PATH_HIST_MASK

    def predict_and_update(self, ip, taken):
        b_idx = (ip ^ (ip >> self.exps[0])) & self.base_mask
        base_pred = self.base[b_idx] >= 2

        pc = (ip ^ (ip >> 32)) & 0xFFFFFFFF
        gi = [0] * (NHIST + 1)
        gt = [0] * (NHIST + 1)
        for i in range(1, NHIST + 1):
            logg = self.exps[i]
            m = min(self.L[i], PATH_HIST_BITS)
            idx = pc ^ (pc >> (abs(logg - i) + 1)) ^ self.ch_i0[i].comp ^ self._path_mix(self.phist, m, i)
            if self.mode == "match":
                c1 = self.ch_i1[i]
                idx ^= (c1.comp >> 1) if (c1.clen > logg) else (c1.comp << 1)
            gi[i] = idx & self.masks[i]
            gt[i] = (pc ^ self.ch_t0[i].comp ^ (self.ch_t1[i].comp << 1)) & self.tmasks[i]

        prov = alt = 0
        for i in range(NHIST, 0, -1):
            if self.tag[i][gi[i]] == gt[i]:
                if prov == 0:
                    prov = i
                else:
                    alt = i
                    break

        if prov == 0:
            prov_pred = alt_pred = pred = base_pred
            weak = False
        else:
            pctr = self.ctr[prov][gi[prov]]
            prov_pred = pctr >= 0
            alt_pred = (self.ctr[alt][gi[alt]] >= 0) if alt > 0 else base_pred
            weak = pctr in (0, -1)
            pred = alt_pred if (self.use_alt_on_na >= 0 and weak) else prov_pred

        alloc = (pred != taken) and (prov < NHIST)
        if prov > 0 and weak:
            if prov_pred == taken:
                alloc = False
            if prov_pred != alt_pred:
                if alt_pred == taken:
                    if self.use_alt_on_na < 7:
                        self.use_alt_on_na += 1
                else:
                    if self.use_alt_on_na > -8:
                        self.use_alt_on_na -= 1

        if alloc:
            free = [i for i in range(prov + 1, NHIST + 1) if self.u[i][gi[i]] == 0]
            if not free:
                for i in range(prov + 1, NHIST + 1):
                    self.u[i][gi[i]] = 0
            else:
                chosen = free[0]
                if len(free) >= 2 and (self._next_rand() % 3) == 0:
                    chosen = free[1]
                self.tag[chosen][gi[chosen]] = gt[chosen]
                self.ctr[chosen][gi[chosen]] = 0 if taken else -1
                self.u[chosen][gi[chosen]] = 0

        if prov > 0:
            c = self.ctr[prov][gi[prov]]
            if taken:
                if c < 3:
                    self.ctr[prov][gi[prov]] = c + 1
            elif c > -4:
                self.ctr[prov][gi[prov]] = c - 1

            if self.u[prov][gi[prov]] == 0:
                if alt > 0:
                    ac = self.ctr[alt][gi[alt]]
                    if taken:
                        if ac < 3:
                            self.ctr[alt][gi[alt]] = ac + 1
                    elif ac > -4:
                        self.ctr[alt][gi[alt]] = ac - 1
                else:
                    bc = self.base[b_idx]
                    if taken:
                        if bc < 3:
                            self.base[b_idx] = bc + 1
                    elif bc > 0:
                        self.base[b_idx] = bc - 1

            if prov_pred != alt_pred:
                self.u[prov][gi[prov]] = 1 if (prov_pred == taken) else 0
        else:
            bc = self.base[b_idx]
            if taken:
                if bc < 3:
                    self.base[b_idx] = bc + 1
            elif bc > 0:
                self.base[b_idx] = bc - 1

        self.tick += 1
        if self.tick >= U_RESET_PERIOD:
            self.tick = 0
            par = 1 if self.reset_odd else 0
            self.reset_odd = not self.reset_odd
            for i in range(1, NHIST + 1):
                if (i & 1) == par:
                    self.u[i] = [0] * (1 << self.exps[i])

        nb = 1 if taken else 0
        self.pt = (self.pt - 1) & 511
        self.ghist[self.pt] = nb
        for i in range(1, NHIST + 1):
            ob = self.ghist[(self.pt + self.L[i]) & 511]
            self.ch_i0[i].update(nb, ob)
            self.ch_i1[i].update(nb, ob)
            self.ch_t0[i].update(nb, ob)
            self.ch_t1[i].update(nb, ob)
        self.track_other(ip)
        return pred


def simulate(path, exps, warmup, sim, mode="match"):
    pred = RefTage(exps, mode=mode)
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
                if r[1]:
                    if is_conditional(r[1], r[3:5], r[5:9]):
                        taken = bool(r[2])
                        p = pred.predict_and_update(r[0], taken)
                        if i > warmup:
                            cond += 1
                            if p != taken:
                                miss += 1
                    else:
                        pred.track_other(r[0])
                if i >= total:
                    break
    return {"cond": cond, "miss": miss, "instr": max(0, min(i, total) - warmup)}


def run_cpp(binary, trace, kb, warmup, sim):
    out = tempfile.mktemp(suffix=".json")
    env = dict(os.environ, TP_PRED="tage", TP_BUDGET_KB=str(kb), TP_STATS_OUT=out)
    subprocess.run(
        [str(binary), "-w", str(warmup), "-i", str(sim), "--hide-heartbeat", trace],
        env=env,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace")
    ap.add_argument("--kb", type=int, nargs="+", default=[1, 4, 8, 32])
    ap.add_argument("--warmup", type=int, default=500_000)
    ap.add_argument("--sim", type=int, default=2_000_000)
    ap.add_argument("--mode", choices=("match", "classic"), default="match",
                    help="match=espelha tage.cc; classic=índice clássico CBP-2/gem5 de dobramento simples")
    ap.add_argument("--run", action="store_true", help="roda o champsim_tp para cada orçamento")
    ap.add_argument("--bin", default=ROOT / "champsim/bin/champsim_tp")
    ap.add_argument("--cpp-json", help="stats.json já gerado (vale para um único --kb)")
    a = ap.parse_args()

    print(f"Modo referência: {a.mode}")
    print(f"{'KB':>5} {'Efet/Nom':>9} {'MPKI ref':>10} {'MPKI C++':>10} {'dif. rel.':>10}  veredito")
    ok_all = True
    for kb in a.kb:
        cfg = select_config(kb)
        ref = simulate(a.trace, cfg["exps"], a.warmup, a.sim, mode=a.mode)
        mpki_ref = 1000.0 * ref["miss"] / max(ref["instr"], 1)

        js = None
        if a.run:
            js = run_cpp(a.bin, a.trace, kb, a.warmup, a.sim)
        elif a.cpp_json and len(a.kb) == 1:
            js = a.cpp_json
        if js is None:
            print(f"{kb:>5} {cfg['eff_ratio']:>9.4f} {mpki_ref:>10.3f} {'-':>10} {'-':>10}  (sem comparação)")
            continue

        s = json.load(open(js))
        if a.run:
            os.unlink(js)

        mpki_cpp = 1000.0 * s["cond_mispredicts"] / a.sim
        diff = abs(mpki_cpp - mpki_ref) / max(mpki_ref, 1e-9)
        bits_ok = (s["storage_bits"] == cfg["effective_bits"]) and (s["storage_bits"] <= cfg["nominal_bits"])
        ok = (diff < TOL) and bits_ok
        ok_all &= ok
        print(
            f"{kb:>5} {cfg['eff_ratio']:>9.4f} {mpki_ref:>10.3f} {mpki_cpp:>10.3f} {diff*100:>9.2f}%  "
            f"{'OK' if ok else 'FALHOU'}   (erros: ref={ref['miss']} C++={s['cond_mispredicts']}; "
            f"bits={s['storage_bits']})"
        )
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
