# TP II – GShare × TAGE sob diferentes orçamentos de hardware

Simulação no ChampSim (versão 2026-04, commit `8e5f6c1`, submódulo em `champsim/`).

## Estrutura

```
artigo/main.tex            artigo (template SBC); falta copiar sbc-template.sty/.bib/.bst do Overleaf
config/tp_config.json      configuração do núcleo (exemplo do ChampSim + nosso preditor)
predictors/tp_bp/          módulo de preditor do ChampSim
  predictor.h              INTERFACE que GShare e TAGE implementam
  bimodal.cc               pronto (referência da classificação)
  gshare.cc                pessoa 4
  tage.cc                  pessoa 2
  tp_bp.cc                 cola com o ChampSim (não precisa mexer)
traces/spec2017_all.txt    os 95 traços SPEC17 do DPC-3
traces/selected.csv        1 traço por programa (sorteio com semente 2026)
jobs/jobs.csv              todas as execuções, em ordem de prioridade
scripts/                   setup, download, execução, coleta, classificação
results/                   resultados (raw/ por job, results.csv consolidado)
```

## 1. Instalar e compilar (Linux ou WSL2 com Ubuntu)

```bash
git clone --recursive https://github.com/Diego-Hxs/TP-II-AC-3.git
cd TP-II-AC-3
bash scripts/setup.sh                 # ~10-15 min na primeira vez (vcpkg)
```

Para recompilar depois de mudar um preditor: `cd champsim && make -j bin/champsim_tp`.

## 2. Testar sem baixar traços

```bash
python3 scripts/make_test_trace.py /tmp/teste.champsimtrace.xz --instr 3000000
TP_PRED=gshare TP_BUDGET_KB=4 TP_STATS_OUT=/tmp/s.json \
  champsim/bin/champsim_tp -w 500000 -i 2000000 --hide-heartbeat /tmp/teste.champsimtrace.xz
cat /tmp/s.json
```

O traço sintético tem 4 desvios: A (laço, período 8), B (alterna T/N), C (aleatório) e D (= B).
Bimodal 8 KB dá MPKI ≈ 262. GShare e TAGE corretos devem acertar B e D quase sempre.
O C (aleatório) sozinho gera MPKI ≈ 50, então esse é o piso. O GShare deve dar cerca de 62–65
(com histórico curto ele ainda erra a saída do laço A; conferido com uma simulação em Python). O TAGE, com histórico longo, deve chegar perto de 50.
Se der muito acima disso, há bug.

## 3. Implementar um preditor (pessoas 2 e 4)

Implemente `tp::DirPredictor` (veja `predictor.h`) e a fábrica `make_gshare` / `make_tage`.
- `predict(ip)` e `update(ip, taken)` só recebem desvios **condicionais**; `update` vem logo depois do `predict` do mesmo desvio.
- `storage_bits()` deve seguir a contagem do artigo (sem o registrador de histórico) e nunca passar do orçamento — o simulador aborta se passar.
- Variáveis de ambiente: `TP_PRED` (bimodal|gshare|tage) e `TP_BUDGET_KB`.

## 4. Baixar os traços

```bash
bash scripts/download_traces.sh       # SPEC17 -> traces/files/ (retomável)
```

Servidor (Feliu et al., 2023): baixe `Improved_converted_traces.tar` de https://doi.org/10.5281/zenodo.10199624
(MD5 `a3f78ca6cb66887b3d640d21fa760808`) e extraia em `traces/server_raw/` (fica fora do git).
Usam-se só os `server_*` do IPC-1 (~100M instruções; os `srv_*` do CVP-1 têm ~30M e ficam de fora).
Protocolo dos servidores: 20M de aquecimento + 80M de medição.

```bash
ls traces/server_raw/IPC1/server_*.xz | xargs -P 6 -n 1 python3 scripts/trace_length.py --min 100000000 \
  | grep -v '^trace,' | sort > traces/server_lengths.csv
awk -F, '$3==1 {n=split($1,p,"/"); print p[n]}' traces/server_lengths.csv > traces/server_ok.txt
python3 scripts/select_traces.py --server-list traces/server_ok.txt   # sorteia até 15
cp $(tail -n +2 traces/selected.csv | awk -F, '$3=="server"{print "traces/server_raw/IPC1/"$1}') traces/files/
python3 scripts/make_jobs.py
```

## 5. Rodar (pessoas 3 e 4)

```bash
# PC forte = máquina 0 (peso 2), PC médio = máquina 1 (peso 1)
python3 scripts/run_jobs.py --machine 0 --weights 2,1 -j 16
python3 scripts/run_jobs.py --machine 1 --weights 2,1 -j 6
```

- **Pausar**: Ctrl+C a qualquer momento. Ao rodar de novo, o que tem `DONE` é pulado.
  Também dá para suspender/hibernar o PC, ou `pkill -STOP champsim_tp` / `pkill -CONT champsim_tp`.
- Faça commit de `results/raw/` de tempos em tempos (sem os logs).
- Quem terminar primeiro: `git pull` e `python3 scripts/run_jobs.py --steal -j 16`.
- `--kinds classify` roda só a classificação (já funciona, só precisa do bimodal).
- `--dry-run` mostra o que seria rodado.

Ordem da fila: `classify` e `warmcheck` → `main` (1–128 KB) → `extra` (GShare 256/512 KB).
**Teste do aquecimento**: compare o MPKI do TAGE 128 KB com `w50M` e `w100M` nos 4 programas do
`warmcheck`. Se a diferença passar de 1%, rode `python3 scripts/make_jobs.py --warmup 100000000`.

## 6. Classificar e coletar

```bash
python3 scripts/classify.py           # results/profiles.csv e results/thresholds.json
python3 scripts/collect.py            # results/results.csv
```

### Formato de `results/results.csv` (fixo)

| coluna | significado |
|---|---|
| job_id, kind | identificador e tipo (classify, warmcheck, main, extra) |
| program, suite, trace | programa, `spec17` ou `server`, arquivo do traço |
| predictor, budget_kb | bimodal/gshare/tage, orçamento nominal em KB |
| storage_bits, eff_ratio | bits efetivos e razão efetivo/nominal |
| config | descrição da configuração do preditor |
| warmup, sim | instruções de aquecimento e medição |
| instructions, cycles, ipc | da fase de medição (ChampSim) |
| cond_branches, cond_mispredicts, mpki | desvios condicionais, erros de direção, erros por mil instruções |
| sim_seconds | duração da simulação |

## Congelamento (etapa 1 do plano)

Antes de qualquer execução de avaliação (`main`/`extra`), revisar `artigo/main.tex`, `traces/selected.csv`
e `jobs/jobs.csv` e criar a tag datada:

```bash
git tag -a congelamento -m "Metodologia congelada antes das execuções"
git push origin congelamento
```
