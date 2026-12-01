#!/usr/bin/env bash
# Instala dependências e compila o ChampSim com o módulo do TP.
# Testado em Ubuntu 24.04 (no Windows, use o WSL2 com Ubuntu).
# Uso: bash scripts/setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if command -v apt-get >/dev/null; then
  sudo apt-get update
  sudo apt-get install -y build-essential git curl zip unzip tar pkg-config python3 xz-utils wget
fi

git submodule update --init --recursive

cd champsim
if [ ! -d vcpkg_installed ]; then
  ./vcpkg/bootstrap-vcpkg.sh -disableMetrics
  ./vcpkg/vcpkg install
fi
./config.sh ../config/tp_config.json
make -j"$(nproc)" bin/champsim_tp
echo
echo "OK: $(pwd)/bin/champsim_tp"
echo "ChampSim commit: $(git rev-parse HEAD)"
