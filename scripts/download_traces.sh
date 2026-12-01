#!/usr/bin/env bash
# Baixa os traços do SPEC CPU2017 listados em traces/selected.csv para traces/files/.
# Retomável: pula os arquivos já completos; um download interrompido fica como
# .part e recomeça do zero na próxima vez.
# Os traços de servidor (Feliu et al., 2023) vêm de um único arquivo no Zenodo:
#   https://doi.org/10.5281/zenodo.10199624  (~1,8 GB)
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p traces/files
falhas=0
while IFS=, read -r trace program suite url; do
  url=${url%$'\r'}
  [ -z "$url" ] && continue
  dest="traces/files/$trace"
  if [ -s "$dest" ]; then
    echo "ok (já baixado) $trace"
    continue
  fi
  echo ">> $trace"
  if wget -nv --show-progress -O "$dest.part" "$url" </dev/null; then
    mv "$dest.part" "$dest"
  else
    echo "FALHOU: $trace"
    rm -f "$dest.part"
    falhas=$((falhas + 1))
  fi
done < <(tail -n +2 traces/selected.csv)
echo "Pronto. $falhas falha(s). Traços em traces/files/"
