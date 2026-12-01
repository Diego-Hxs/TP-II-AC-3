#!/usr/bin/env python3
"""Classifica os programas em perfis (Seção 3.2 do artigo), só com o bimodal de 8 KB.

Características por programa (fase de medição):
  M_ref  MPKI do bimodal de referência
  F      nº de desvios condicionais estáticos que somam 90% dos dinâmicos
  H      fração dos desvios dinâmicos em estáticos com taxa de tomados em [10%, 90%]

Regra, nesta ordem:
  1. grande footprint      F >= F_min
  2. dependente de dados   H >= H_min e M_ref >= M_min
  3. regular               demais casos

Limiares = percentis sobre todos os programas. Grade (passo 5):
  F_min em 50..75; H_min e M_min, cada um, em 40..60.
Escolhe-se a combinação que maximiza o menor perfil; empate -> mais próxima da
referência (67, 50, 50) pela soma das distâncias; persiste -> ordem lexicográfica.

Saídas: results/profiles.csv e results/thresholds.json
"""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = (67, 50, 50)
F_GRID = range(50, 76, 5)
HM_GRID = range(40, 61, 5)  # usado para H e para M
PROFILES = ("grande_footprint", "dependente_de_dados", "regular")


def percentile(values, p):
    """Interpolação linear (igual ao padrão do numpy)."""
    v = sorted(values)
    k = (len(v) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def features(job_dir):
    branches = [(int(r["exec"]), int(r["taken"])) for r in csv.DictReader(open(job_dir / "branches.csv"))]
    total = sum(e for e, _ in branches)
    acc, F = 0, 0
    for e, _ in sorted(branches, reverse=True):
        acc += e
        F += 1
        if acc >= 0.9 * total:
            break
    H = sum(e for e, t in branches if 0.1 <= t / e <= 0.9) / total
    s = json.loads((job_dir / "stats.json").read_text())
    instr = json.loads((job_dir / "champsim.json").read_text())[-1]["roi"]["cores"][0]["instructions"]
    return {"F": F, "H": H, "M_ref": 1000 * s["cond_mispredicts"] / instr, "static_branches": len(branches)}


def classify(progs, pf, ph, pm):
    fmin = percentile([p["F"] for p in progs], pf)
    hmin = percentile([p["H"] for p in progs], ph)
    mmin = percentile([p["M_ref"] for p in progs], pm)
    out = {}
    for p in progs:
        if p["F"] >= fmin:
            out[p["program"]] = PROFILES[0]
        elif p["H"] >= hmin and p["M_ref"] >= mmin:
            out[p["program"]] = PROFILES[1]
        else:
            out[p["program"]] = PROFILES[2]
    return out, {"F_min": fmin, "H_min": hmin, "M_min": mmin}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=ROOT / "results/raw")
    ap.add_argument("--out-dir", default=ROOT / "results")
    a = ap.parse_args()

    progs = []
    for d in sorted(Path(a.raw).glob("*__classify")):
        if (d / "DONE").exists():
            j = json.loads((d / "job.json").read_text())
            progs.append({"program": j["program"], "suite": j["suite"], **features(d)})
    if len(progs) < 3:
        raise SystemExit(f"só {len(progs)} programas classificáveis; rode os jobs 'classify' primeiro")

    candidates = []
    for pf in F_GRID:
        for ph in HM_GRID:
            for pm in HM_GRID:
                labels, thr = classify(progs, pf, ph, pm)
                sizes = [list(labels.values()).count(x) for x in PROFILES]
                dist = abs(pf - REF[0]) + abs(ph - REF[1]) + abs(pm - REF[2])
                candidates.append((-min(sizes), dist, (pf, ph, pm), labels, thr, sizes))
    candidates.sort(key=lambda c: c[:3])
    _, _, (pf, ph, pm), labels, thr, sizes = candidates[0]

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "profiles.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["program", "suite", "profile", "F", "H", "M_ref", "static_branches"], lineterminator="\n")
        w.writeheader()
        for p in progs:
            w.writerow({**p, "profile": labels[p["program"]], "H": round(p["H"], 4), "M_ref": round(p["M_ref"], 3)})
    # combinações alternativas que mantêm >= 4 programas por perfil (verificação de robustez)
    robust = [{"pct_F": c[2][0], "pct_H": c[2][1], "pct_M": c[2][2], "sizes": c[5]}
              for c in candidates if min(c[5]) >= 4]
    json.dump({"pct_F": pf, "pct_H": ph, "pct_M": pm, **thr, "sizes": dict(zip(PROFILES, sizes)),
               "alternativas_robustez": robust}, open(out / "thresholds.json", "w"), indent=2)

    print(f"percentis escolhidos: F={pf}, H={ph}, M={pm}  ->  {thr}")
    for x, n in zip(PROFILES, sizes):
        print(f"  {x:22} {n} programas" + ("  (< 4: fica fora da análise de equilíbrio)" if n < 4 else ""))
    for p in sorted(progs, key=lambda p: labels[p["program"]]):
        print(f"    {labels[p['program']]:22} {p['program']:22} F={p['F']:5} H={p['H']:.3f} M_ref={p['M_ref']:.2f}")


if __name__ == "__main__":
    main()
