#!/usr/bin/env bash
# Compila o ChampSim com as dependências fornecidas pelo shell.nix.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -z "${IN_NIX_SHELL:-}" ]]; then
  exec nix-shell --run "bash scripts/setup_nix.sh"
fi

git submodule update --init --recursive

cd champsim
# O Makefile espera um diretório de triplet. As bibliotecas vêm do Nix.
mkdir -p vcpkg_installed/x64-linux/include vcpkg_installed/x64-linux/lib
# O pacote CLI11 do Nix é somente de cabeçalhos. Este arquivo satisfaz o -lCLI11 do Makefile.
[[ -f vcpkg_installed/x64-linux/lib/libCLI11.a ]] || ar rcs vcpkg_installed/x64-linux/lib/libCLI11.a
rm -f absolute.options
./config.sh ../config/tp_config.json
make -j"${TP_BUILD_JOBS:-6}" bin/champsim_tp

echo
echo "OK: $(pwd)/bin/champsim_tp"
echo "ChampSim commit: $(git rev-parse HEAD)"
