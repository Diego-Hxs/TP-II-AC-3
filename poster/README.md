# Pôster

`poster.typ` produz um pôster A0 vertical, em duas colunas, com cinco espaços reservados para gráficos. `poster.pdf` é a versão compilada. Nenhum resultado experimental foi inventado para preencher os espaços.

Para compilar no NixOS, execute na raiz do repositório:

```bash
nix-shell --run 'typst compile poster/poster.typ poster/poster.pdf'
```

Os espaços correspondem a:

1. MPKI por orçamento e perfil;
2. ganho de IPC do TAGE sobre o GShare;
3. orçamento de equilíbrio B* por perfil e limiar;
4. TAGE contra GShare com duas ou quatro vezes mais bits;
5. efeito do aquecimento no TAGE de 128 KB.

Depois da análise, substitua os blocos `figure_slot` pelas figuras geradas a partir de `results/results.csv`. As contagens de perfis já vêm de `results/profiles.csv`.
