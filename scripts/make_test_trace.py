#!/usr/bin/env python3
"""Gera um traço sintético pequeno no formato do ChampSim (.champsimtrace.xz).

Serve para testar o pipeline e os preditores sem baixar os traços reais.
O "programa" é um laço com quatro desvios condicionais de comportamento
conhecido:
  A  fim de laço interno: tomado 7 vezes, não tomado 1 (padrão de período 8)
  B  alterna T, N, T, N...        -> bimodal erra ~50-100%, GShare/TAGE acertam
  C  aleatório (p = 0,5)          -> ninguém acerta mais que ~50%
  D  igual ao resultado de B      -> correlacionado com o histórico

Uso: python3 scripts/make_test_trace.py saida.champsimtrace.xz [--instr 5000000]
"""
import argparse
import lzma
import random
import struct

REG_FLAGS, REG_IP = 25, 26
# ip(Q) is_branch(B) taken(B) dst_reg[2](2B) src_reg[4](4B) dst_mem[2](2Q) src_mem[4](4Q) = 64 bytes
FMT = struct.Struct("<QBB2B4B2Q4Q")


def alu(ip):
    return FMT.pack(ip, 0, 0, 1, 0, 2, 3, 0, 0, 0, 0, 0, 0, 0, 0)


def cond(ip, taken):
    return FMT.pack(ip, 1, int(taken), REG_IP, 0, REG_IP, REG_FLAGS, 0, 0, 0, 0, 0, 0, 0, 0)


def jump(ip):
    return FMT.pack(ip, 1, 1, REG_IP, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--instr", type=int, default=5_000_000)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    rng = random.Random(a.seed)
    base = 0x400000
    n = it = 0
    b_val = False
    with lzma.open(a.out, "wb", preset=1) as f:
        buf = []
        while n < a.instr:
            ip = base
            for _ in range(3):
                buf.append(alu(ip)); ip += 4
            buf.append(cond(ip, (it % 8) != 7)); ip += 4      # A
            b_val = not b_val
            buf.append(alu(ip)); ip += 4
            buf.append(cond(ip + 0x100, b_val)); ip += 4      # B
            buf.append(cond(ip + 0x200, rng.random() < 0.5))  # C
            ip += 4
            buf.append(cond(ip + 0x300, b_val)); ip += 4      # D
            buf.append(alu(ip)); ip += 4
            buf.append(jump(ip))
            n += 10
            it += 1
            if len(buf) >= 10000:
                f.write(b"".join(buf)); buf.clear()
        f.write(b"".join(buf))
    print(f"{a.out}: {n} instruções")


if __name__ == "__main__":
    main()
