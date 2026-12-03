#!/usr/bin/env bash
# Baixa e extrai os traços de servidor do IPC-1 usados no estudo.
set -euo pipefail
cd "$(dirname "$0")/.."

url="https://zenodo.org/records/10199624/files/Improved_converted_traces.tar?download=1"
expected_md5="a3f78ca6cb66887b3d640d21fa760808"
archive="traces/server_raw/Improved_converted_traces.tar"
marker="traces/server_raw/.extracted_${expected_md5}"

mkdir -p traces/server_raw traces/files

if [[ ! -f "$marker" ]]; then
  if [[ ! -f "$archive" ]] || ! echo "$expected_md5  $archive" | md5sum -c --status; then
    wget -c --progress=dot:giga -O "$archive" "$url"
  fi
  echo "$expected_md5  $archive" | md5sum -c -
  tar -xf "$archive" -C traces/server_raw
  touch "$marker"
fi

while IFS=, read -r trace program suite url; do
  [[ "$suite" == "server" ]] || continue
  src="traces/server_raw/IPC1/$trace"
  if [[ ! -f "$src" ]]; then
    echo "Traço ausente após a extração: $src" >&2
    exit 1
  fi
  if [[ ! -s "traces/files/$trace" ]]; then
    cp "$src" "traces/files/$trace"
  fi
done < <(tail -n +2 traces/selected.csv)

echo "Traços de servidor prontos em traces/files/"
