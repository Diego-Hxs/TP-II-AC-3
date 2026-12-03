{ pkgs ? import <nixpkgs> { } }:

pkgs.mkShell {
  nativeBuildInputs = with pkgs; [
    gcc14
    gnumake
    pkg-config
    python3
    git
    curl
    wget
    zip
    unzip
    gnutar
    xz
  ];

  buildInputs = with pkgs; [
    cli11
    nlohmann_json
    fmt
    bzip2
    xz
    zlib
    catch2_3
  ];

  packages = with pkgs; [
    typst
    poppler-utils
  ];

  shellHook = ''
    export TP_BUILD_JOBS="''${TP_BUILD_JOBS:-6}"
    echo "Ambiente do TP II pronto. Use bash scripts/setup_nix.sh para compilar."
  '';
}
