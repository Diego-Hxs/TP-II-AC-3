#!/usr/bin/env python3
"""Executa os jobs do ChampSim em paralelo, de forma RETOMÁVEL.

- Um job só conta como feito quando results/raw/<job_id>/DONE existe.
  Pode interromper (Ctrl+C, desligar o PC) a qualquer momento: ao rodar de novo,
  os feitos são pulados e os que estavam pela metade recomeçam.
- Duas máquinas: cada uma roda com --machine 0 ou 1 e os mesmos --weights.
  Ex.: PC forte com peso 2, PC médio com peso 1 -> --weights 2,1.
  Quem terminar primeiro dá git pull nos resultados e roda com --steal, que
  pega os jobs pendentes da outra máquina começando do FIM da fila dela
  (assim as duas não pegam o mesmo job tão cedo).

Exemplos:
  python3 scripts/run_jobs.py --machine 0 --weights 2,1 -j 14
  python3 scripts/run_jobs.py --machine 1 --weights 2,1 -j 6 --kinds classify
  python3 scripts/run_jobs.py --steal -j 14
  python3 scripts/run_jobs.py --machine 0 --weights 2,1 --dry-run
"""
import argparse
import csv
import json
import os
import signal
import subprocess
import sys
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
procs, lock, stopping = set(), threading.Lock(), threading.Event()


def assign(jobs, machine, weights):
    # sorteio determinístico por job_id: as duas máquinas chegam à mesma divisão
    # sem conversar, e GShare/TAGE ficam misturados nas duas
    pattern = []
    for m, w in enumerate(weights):
        pattern += [m] * w
    return [j for j in jobs if pattern[zlib.crc32(j["job_id"].encode()) % len(pattern)] == machine]


def run_one(j, a):
    out = Path(a.out) / j["job_id"]
    out.mkdir(parents=True, exist_ok=True)
    for f in ("DONE", "stats.json", "champsim.json", "branches.csv"):
        (out / f).unlink(missing_ok=True)
    env = dict(os.environ, TP_PRED=j["predictor"], TP_BUDGET_KB=str(j["budget_kb"]),
               TP_STATS_OUT=str(out / "stats.json"))
    if j["kind"] == "classify":
        env["TP_BRANCH_OUT"] = str(out / "branches.csv")
    trace = Path(a.trace_dir) / j["trace"]
    cmd = [a.bin, "--warmup-instructions", j["warmup"], "--simulation-instructions", j["sim"],
           "--hide-heartbeat", "--json", str(out / "champsim.json"), str(trace)]
    (out / "job.json").write_text(json.dumps(j, indent=2))
    t0 = time.time()
    with open(out / "log.txt", "w") as log:
        p = subprocess.Popen([str(c) for c in cmd], stdout=log, stderr=subprocess.STDOUT, env=env,
                             start_new_session=True)
        with lock:
            procs.add(p)
        rc = p.wait()
        with lock:
            procs.discard(p)
    dt = time.time() - t0
    ok = rc == 0 and (out / "stats.json").exists() and (out / "champsim.json").exists()
    if ok:
        (out / "DONE").write_text(f"{dt:.0f}\n")
    return j["job_id"], ok, dt, rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", default=ROOT / "jobs/jobs.csv")
    ap.add_argument("--trace-dir", default=ROOT / "traces/files")
    ap.add_argument("--bin", default=ROOT / "champsim/bin/champsim_tp")
    ap.add_argument("--out", default=ROOT / "results/raw")
    ap.add_argument("-j", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--machine", type=int, default=0)
    ap.add_argument("--weights", default="1", help="pesos das máquinas, ex.: 2,1")
    ap.add_argument("--steal", action="store_true", help="roda TODOS os pendentes, do fim para o começo")
    ap.add_argument("--kinds", default="classify,warmcheck,main,extra")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    jobs = list(csv.DictReader(open(a.jobs)))
    kinds = set(a.kinds.split(","))
    if a.steal:
        mine = list(reversed(jobs))
    else:
        mine = assign(jobs, a.machine, [int(w) for w in a.weights.split(",")])
    mine = [j for j in mine if j["kind"] in kinds and not (Path(a.out) / j["job_id"] / "DONE").exists()]

    missing = sorted({j["trace"] for j in mine if not (Path(a.trace_dir) / j["trace"]).exists()})
    if missing:
        print(f"ERRO: {len(missing)} traços não encontrados em {a.trace_dir}:", *missing[:5], sep="\n  ")
        sys.exit(1)
    if not Path(a.bin).exists():
        print(f"ERRO: binário {a.bin} não existe (rode scripts/setup.sh)")
        sys.exit(1)

    print(f"{len(mine)} jobs pendentes nesta máquina, {a.j} em paralelo")
    if a.dry_run:
        for j in mine[:20]:
            print("  ", j["priority"], j["job_id"])
        return

    def handle(sig, frame):
        stopping.set()
        print("\nInterrompendo... os jobs em andamento serão refeitos na próxima execução.")
        with lock:
            for p in procs:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)

    t_start, done, times = time.time(), 0, []
    with ThreadPoolExecutor(max_workers=a.j) as ex:
        futs = []
        for j in mine:
            futs.append(ex.submit(lambda j=j: None if stopping.is_set() else run_one(j, a)))
        for f in as_completed(futs):
            r = f.result()
            if r is None:
                continue
            jid, ok, dt, rc = r
            done += 1
            if ok:
                times.append(dt)
            elif not stopping.is_set():
                print(f"  FALHOU ({rc}): {jid} -- veja results/raw/{jid}/log.txt")
            if times:
                avg = sum(times) / len(times)
                eta = avg * (len(mine) - done) / a.j / 3600
                print(f"[{done}/{len(mine)}] {'ok ' if ok else 'ERR'} {jid}  {dt/60:.1f} min | "
                      f"média {avg/60:.1f} min/job | restante ~{eta:.1f} h", flush=True)
    print(f"Fim. {time.time() - t_start:.0f} s")


if __name__ == "__main__":
    main()
