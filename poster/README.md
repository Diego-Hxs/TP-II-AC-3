# Pôster

`poster.typ` produz um pôster A0 vertical, em duas colunas, com cinco figuras preenchidas. `poster.pdf` é a versão compilada. As quatro figuras de desempenho vêm de `results/results.csv`; a quinta mostra os quatro pares de aquecimento.

Para gerar as figuras e compilar no NixOS, execute na raiz do repositório:

```bash
nix-shell poster/shell.nix --run 'python3 poster/make_figures.py && typst compile poster/poster.typ poster/poster.pdf'
```

As figuras apresentam:

1. MPKI médio aritmético por orçamento e perfil;
2. ganho de IPC do TAGE sobre o GShare pela média geométrica das razões por programa, com os limiares τ tracejados;
3. menor orçamento com ganho de IPC persistente, para limiares de 1%, 2% e 5%;
4. ganho de IPC do TAGE de 64 e 128 KB contra o GShare com duas ou quatro vezes mais bits;
5. tabela com o MPKI do TAGE de 128 KB com 50M e 100M de aquecimento.

O script usa os resultados de 35 programas e verifica a presença das 630 execuções de avaliação necessárias. Na Figura 3, `≤1` indica que o critério já vale no menor orçamento, e `>128` que o ganho não se manteve acima do limiar até o maior orçamento (os dois são valores censurados).

A Figura 5 registra que `cam4` e `exchange2` ultrapassaram 1% de variação de MPKI. Dobrar o aquecimento também desloca a janela de medição, então essa variação mistura treino e mudança de fase; no `cam4` o MPKI subiu com mais aquecimento, o que não é compatível com subtreino. Nenhum B* depende do ponto de 128 KB. O CSV final e todas as figuras mantêm 50M de aquecimento para os dois preditores.
