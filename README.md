# TP II – GShare × TAGE sob diferentes orçamentos de hardware

Simulação no ChampSim (versão 2026-04, commit `8e5f6c1`, submódulo em `champsim/`).

## Estrutura

```
artigo/                    artigo, bibliografia, template SBC e ambiente LaTeX para NixOS
poster/                    pôster A0 em Typst e PDF compilado
shell.nix                  ambiente de compilação e execução no NixOS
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

### NixOS

O `shell.nix` fornece compilador, bibliotecas, Python, Typst e ferramentas de download. O script usa as dependências do Nix em vez do `vcpkg`, cujo binário baixado não executa diretamente no NixOS.

```bash
bash scripts/setup_nix.sh             # entra no nix-shell e compila; TP_BUILD_JOBS=6 por padrão
nix-shell --run 'bash scripts/download_traces.sh'
nix-shell --run 'bash scripts/download_server_traces.sh'
```

As simulações também devem ser iniciadas pelo ambiente, por exemplo:

```bash
nix-shell --run 'python3 scripts/run_jobs.py --machine 1 --weights 2,1 -j 6 --kinds warmcheck,main,extra'
```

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
bash scripts/download_server_traces.sh # IPC-1 -> traces/server_raw/ e traces/files/
```

O segundo script baixa `Improved_converted_traces.tar` de https://doi.org/10.5281/zenodo.10199624,
confere o MD5 `a3f78ca6cb66887b3d640d21fa760808`, extrai o arquivo em `traces/server_raw/` e copia os
15 traços sorteados para `traces/files/`. O download usa continuação parcial. Servidor (Feliu et al., 2023):
os traços `server_*` do IPC-1 têm cerca de 100M instruções; os `srv_*` do CVP-1 têm cerca de 30M e ficam de fora.
Protocolo dos servidores: 20M de aquecimento + 80M de medição.

Para refazer a seleção de servidores a partir de uma extração já existente:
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
**Teste do aquecimento**: o protocolo comparou `w50M` e `w100M`. As diferenças de `cam4` (+12,91%) e `exchange2` (−1,07%) passaram de 1%, como registrado em `results/warmup-w50M.txt`. A bateria adicional com 100M de aquecimento não foi executada antes da entrega. O `results/results.csv` mantém o protocolo de 50M para os dois preditores, e essa limitação é explicitada no artigo e no pôster. Para reproduzir a verificação, rode `python3 scripts/check_warmup.py --results results/results.csv --threshold 1`; o código 1 indica a sensibilidade encontrada.

## 6. Classificar e coletar

```bash
python3 scripts/classify.py           # results/profiles.csv e results/thresholds.json
python3 scripts/collect.py --jobs jobs/jobs.csv --out results/results.maquina1.csv
```

Depois de reunir os CSVs das duas máquinas no mesmo checkout, gere o arquivo único da pessoa 5 e teste o aquecimento:

```bash
python3 scripts/merge_results.py \
  results/results.maquina0.csv results/results.maquina1.csv \
  --out results/results.csv --require-complete
python3 scripts/check_warmup.py --results results/results.csv --threshold 1
```

A união rejeita cabeçalhos diferentes, job IDs desconhecidos e resultados divergentes para o mesmo job. O teste de aquecimento exige os quatro pares do TAGE de 128 KB e falha se alguma variação absoluta de MPKI passar de 1%.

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

## 7. Compilar o pôster e o artigo

```bash
nix-shell poster/shell.nix --run 'python3 poster/make_figures.py && typst compile poster/poster.typ poster/poster.pdf'

cd artigo
nix-shell shell.nix --run 'pdflatex -interaction=nonstopmode -halt-on-error main.tex && bibtex main && pdflatex -interaction=nonstopmode -halt-on-error main.tex && pdflatex -interaction=nonstopmode -halt-on-error main.tex'
```

O pôster tem cinco figuras preenchidas a partir dos resultados. As definições das métricas e as instruções de compilação estão em `poster/README.md`.

## Congelamento (etapa 1 do plano)

Antes de qualquer execução de avaliação (`main`/`extra`), revisar `artigo/main.tex`, `traces/selected.csv`
e `jobs/jobs.csv` e criar a tag datada:

```bash
git tag -a congelamento -m "Metodologia congelada antes das execuções"
git push origin congelamento
```
