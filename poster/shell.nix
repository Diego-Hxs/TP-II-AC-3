{ pkgs ? import <nixpkgs> { } }:

pkgs.mkShell {
  packages = [
    pkgs.typst
    (pkgs.python3.withPackages (ps: [ ps.matplotlib ps.numpy ]))
  ];
}
