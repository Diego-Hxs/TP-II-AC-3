{ pkgs ? import <nixpkgs> { } }:

pkgs.mkShell {
  packages = [
    (pkgs.texlive.combine {
      inherit (pkgs.texlive) scheme-small titlesec microtype babel-portuges collection-fontsrecommended;
    })
  ];
}
