#!/usr/bin/env bash
# Baixa os traços do SPEC CPU2017 listados em traces/selected.csv para traces/files/.
# Retomável: wget -c continua downloads interrompidos e pula os completos.
# Os traços de servidor (Feliu et al., 2023) vêm de um único arquivo no Zenodo:
#   https://doi.org/10.5281/zenodo.10199624  (~1,8 GB)
# Baixe, extraia em traces/files/ e siga o README.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p traces/files
tail -n +2 traces/selected.csv | while IFS=, read -r trace program suite url; do
  [ -z "$url" ] && continue
  echo ">> $trace"
  wget -c -q --show-progress -O "traces/files/$trace" "$url"
done
echo "Pronto. Traços em traces/files/"
