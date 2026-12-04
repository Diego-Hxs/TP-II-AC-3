#set page(width: 841mm, height: 1189mm, margin: 0mm)
#set text(font: "DejaVu Sans", size: 25pt, lang: "pt")
#set par(justify: true, leading: 0.68em, spacing: 0.9em)

#let blue = rgb("356b91")
#let darkblue = rgb("234f70")
#let pale = rgb("edf4f9")
#let orange = rgb("c9652b")
#let gray = rgb("626b72")
#let lightgray = rgb("d4dce1")

#let section(title, body) = [
  #block(width: 100%, fill: pale, inset: (x: 3mm, y: 1.5mm), below: 3mm)[
    #text(size: 29pt, weight: "bold", fill: blue)[#title]
  ]
  #block(width: 100%, below: 5mm)[#body]
]

#let small(body) = text(size: 19pt, body)
#let bullet(body) = block(inset: (left: 5mm))[• #body]

#let step(number, title, description) = block(
  width: 100%,
  height: 31mm,
  fill: rgb("f7fafc"),
  stroke: 0.8pt + lightgray,
  inset: 3mm,
)[
  #align(center)[
    #text(size: 21pt, weight: "bold", fill: darkblue)[#number. #title] \
    #text(size: 17pt)[#description]
  ]
]

#let result_figure(number, title, file, caption, height: 140mm) = [
  #block(width: 100%, below: 2mm)[
    #text(size: 26pt, weight: "bold", fill: blue)[Figura #number. #title]
  ]
  #block(width: 100%, height: height, fill: white, stroke: 0.8pt + lightgray, inset: 3mm)[
    #image(file, width: 100%, height: 100%, fit: "contain")
  ]
  #block(width: 100%, below: 5mm)[
    #small[#caption]
  ]
]

#let warmbar(label, v50, v100, t50, t100, change, alert) = [
  #block(width: 100%, below: 2mm)[
    #text(size: 18pt, weight: "bold")[#label]
    #grid(
      columns: (20mm, 1fr, 29mm),
      gutter: 1mm,
      [#text(size: 14pt)[50M]],
      [#box(width: 180mm * (v50 / 15.0), height: 3mm, fill: blue)],
      [#text(size: 14pt)[#t50]],
      [#text(size: 14pt)[100M]],
      [#box(width: 180mm * (v100 / 15.0), height: 3mm, fill: orange)],
      [#text(size: 14pt)[#t100]],
    )
    #text(size: 14pt, fill: if alert { orange } else { gray })[#change]
  ]
]

// Cabeçalho
#block(width: 100%, height: 91mm, fill: blue, inset: (x: 20mm, y: 8mm))[
  #align(center)[
    #text(size: 48pt, weight: "bold", fill: white)[
      GShare × TAGE sob diferentes \
      orçamentos de hardware
    ] \
    #v(2mm)
    #text(size: 23pt, fill: white)[
      Diego H. X. dos Santos · Filipe Nery Rabelo · Marcos Vinícius Nunes Reis · Rafael Georgetti Grossi · Vitor Daniel Silva Melo
    ] \
    #v(1.5mm)
    #text(size: 19pt, fill: white)[
      Instituto de Ciências Exatas e Informática, Pontifícia Universidade Católica de Minas Gerais (PUC Minas)
    ]
  ]
]

#place(top + left, dx: 17mm, dy: 101mm)[
  #block(width: 807mm)[
  #grid(
    columns: (1fr, 1fr),
    gutter: 10mm,
    [
      #section([Introdução])[
        Processadores fora de ordem usam a predição de desvios para manter a busca de instruções durante a execução especulativa. Cada erro descarta trabalho e consome ciclos que poderiam ser usados em instruções úteis.

        O GShare combina o endereço do desvio com um histórico global em uma tabela de contadores. O TAGE usa várias tabelas com #emph[tags] e históricos de comprimentos diferentes. Essa estrutura pode capturar correlações mais longas, mas gasta bits com #emph[tags] e controle.

        A comparação depende do orçamento e da aplicação. Mais bits podem reduzir colisões, mas não garantem ganho proporcional de IPC. Este trabalho mede quando o TAGE compensa sua estrutura mais complexa.
      ]

      #section([Preditores comparados])[
        #table(
          columns: (0.22fr, 0.78fr),
          inset: 2.5mm,
          stroke: (x: none, y: 0.5pt + lightgray),
          align: left,
          [#text(weight: "bold")[Aspecto]], [#text(weight: "bold")[Implementação no estudo]],
          [GShare], [Uma tabela de contadores de 2 bits. Índice = endereço XOR histórico global.],
          [TAGE], [Base sem #emph[tags] e 7 tabelas com #emph[tags]. Históricos de 5 a 130 bits.],
          [Custo], [Contadores, #emph[tags] e bits de utilidade. O registrador de histórico fica fora da conta nos dois casos.],
        )
        O TAGE é o modelo puro, sem o corretor estatístico e sem o preditor de laços do TAGE-SC-L.
      ]

      #section([Problema e hipótese])[
        #text(weight: "bold")[Pergunta.] Como o orçamento de hardware muda a vantagem do TAGE sobre o GShare em diferentes perfis de aplicação?

        #text(weight: "bold")[Hipótese.] O orçamento a partir do qual o TAGE apresenta vantagem persistente varia entre os perfis.

        #text(weight: "bold")[Critério.] Para cada perfil, calculamos o menor orçamento $B^*$ a partir do qual o ganho de IPC atinge o limiar e permanece acima dele nos orçamentos maiores. Testamos limiares de 1%, 2% e 5%, com uma análise separada para MPKI.
      ]

      #section([Programas e perfis])[
        Um traço por programa, escolhido com semente 2026. Os perfis usam medidas de um bimodal de 8 KB, sem consultar os resultados do GShare ou do TAGE.

        #table(
          columns: (0.48fr, 0.16fr, 0.36fr),
          inset: 2.3mm,
          stroke: (x: none, y: 0.5pt + lightgray),
          align: (left, right, left),
          [#text(weight: "bold")[Perfil]], [#text(weight: "bold")[N]], [#text(weight: "bold")[Critério principal]],
          [Regular], [13], [Demais programas],
          [Dependente de dados], [10], [Alta fração de desvios pouco polarizados e MPKI elevado],
          [Grande #emph[footprint]], [12], [Muitos desvios estáticos concentram 90% das execuções],
        )
        #small[Conjunto: 20 programas do SPEC CPU2017 e 15 traços de servidor do IPC-1.]
      ]

      #section([Trabalhos correlatos])[
        #table(
          columns: (0.27fr, 0.73fr),
          inset: 2mm,
          stroke: (x: none, y: 0.5pt + lightgray),
          align: left,
          [#text(weight: "bold")[Trabalho]], [#text(weight: "bold")[Relação com este estudo]],
          [McFarling (1993)], [Apresenta o GShare e mostra que seu benefício varia com o tamanho da tabela e o programa.],
          [Seznec e Michaud (2006)], [Introduzem o TAGE e comparam sua acurácia com O-GEHL e PPM-like, sem avaliar o GShare.],
          [Michaud (2018)], [Compara preditores em 8, 32 e 64 KB. O TAGE-SC-L de 64 KB tem MPKI médio 43% menor que o GShare.],
          [Jiménez et al. (2000)], [Mostram que a latência das tabelas pode reverter o ganho de acurácia em IPC.],
          [Lin e Tarsa (2019)], [Com TAGE-SC-L, ampliar 8 KB para 64 KB rende 2,7% de IPC. O retorno varia por aplicação.],
        )
        A lacuna é a comparação entre GShare e TAGE puro em oito orçamentos, com resultados separados por perfil e análise explícita do ponto de equilíbrio.
      ]

      #section([Limitações])[
        #bullet[O ChampSim mantém a predição em um ciclo. Área, energia e latência de acesso não entram no custo em bits.]
        #bullet[Cada programa tem um traço. O recorte pode não representar todas as fases da aplicação.]
        #bullet[Os traços de servidor vêm de AArch64 e usam outro protocolo (20M + 80M).]
        #bullet[As sete tabelas do TAGE ficam fixas. Nos menores orçamentos, essa escolha reduz muito o número de entradas.]
        #bullet[Dobrar o aquecimento variou o MPKI do TAGE de 128 KB acima de 1% em 2 de 4 programas, mas também desloca a janela medida (no cam4 o MPKI subiu). Nenhum $B^*$ depende de 128 KB.]
      ]

      #section([Resultados e conclusão])[
        #text(weight: "bold")[Hipótese sustentada pelo critério.] Regular: $B^* > 128$ KB. Grande #emph[footprint]: $B^* <= 1$ KB, para τ = 1, 2 e 5%. Resiste à exclusão de cada programa e à análise só com SPEC.

        #bullet[#text(weight: "bold")[Não há um limiar "a partir do qual".] O TAGE ganha desde 1 KB em todos os perfis, e o ganho cai com mais bits. A exceção é o grande #emph[footprint], com pico de +16% de IPC em 8 KB.]
        #bullet[#text(weight: "bold")[Em MPKI, a hipótese é rejeitada.] O TAGE corta pelo menos 22% dos erros em todos os perfis e orçamentos. O que muda entre perfis é quanto isso vira IPC.]
        #bullet[#text(weight: "bold")[Bits no TAGE valem mais que no GShare.] O TAGE de 64 e 128 KB supera o GShare com 2× e 4× mais bits (+3,7% a +5,6%; menos de 1% no regular).]

        #block(width: 100%, fill: pale, inset: 3mm)[
          #text(weight: "bold", fill: darkblue)[Conclusão.] O perfil pesa mais que o orçamento. Com muitos desvios estáticos ou difíceis, o TAGE compensa em qualquer tamanho. Em código regular, fica a cerca de 1% do GShare a partir de 32 KB.
        ]
      ]

      #section([Referências])[
        #small[
          McFarling, S. #emph[Combining Branch Predictors]. WRL TN-36, 1993. ·
          Seznec, A.; Michaud, P. #emph[A case for (partially) TAgged GEometric history length branch prediction]. JILP 8, 2006. ·
          Michaud, P. #emph[An Alternative TAGE-like Conditional Branch Predictor]. ACM TACO 15(3), 2018. DOI: 10.1145/3226098. ·
          Jiménez, D. A.; Keckler, S. W.; Lin, C. #emph[The Impact of Delay on the Design of Branch Predictors]. MICRO-33, 2000. DOI: 10.1145/360128.360137. ·
          Lin, C.-K.; Tarsa, S. J. #emph[Branch Prediction Is Not a Solved Problem]. IISWC, 2019. DOI: 10.1109/IISWC47752.2019.9042108. ·
          Feliu, J. et al. #emph[Rebasing Microarchitectural Research with Industry Traces]. IISWC, 2023. DOI: 10.1109/IISWC59245.2023.00027.
        ]
      ]
    ],
    [
      #section([Metodologia])[
        #grid(
          columns: (1fr, 1fr, 1fr),
          gutter: 3mm,
          step([1], [Classificar], [bimodal de 8 KB]),
          step([2], [Configurar], [mesmo núcleo e orçamento]),
          step([3], [Aquecer], [50M ou 20M instruções]),
          step([4], [Medir], [100M ou 80M instruções]),
          step([5], [Comparar], [MPKI, IPC e $B^*$]),
          step([6], [Verificar], [robustez e aquecimento]),
        )
        #v(3mm)
        #table(
          columns: (0.34fr, 0.66fr),
          inset: 2.3mm,
          stroke: (x: none, y: 0.5pt + lightgray),
          align: left,
          [Simulador], [ChampSim 2026-04, commit 8e5f6c1],
          [Orçamentos], [1, 2, 4, 8, 16, 32, 64 e 128 KB para os dois preditores],
          [Extras], [GShare de 256 e 512 KB para comparação com TAGE de B/2 e B/4],
          [Métricas], [MPKI médio aritmético e IPC médio geométrico por perfil],
          [Aquecimento extra], [TAGE de 128 KB com 50M e 100M em quatro programas],
        )
      ]

      #result_figure(
        [1], [MPKI por orçamento e perfil], "figures/fig1_mpki.png",
        [#emph[Fonte:] results/results.csv. Média aritmética do MPKI por perfil, com escala log₂ no orçamento.]
      )

      #result_figure(
        [2], [Ganho de IPC do TAGE sobre o GShare], "figures/fig2_ganho_ipc.png",
        [#emph[Fonte:] results/results.csv. Média geométrica de IPC_TAGE/IPC_GShare menos 1, por perfil.]
      )

      #result_figure(
        [3], [Orçamento de equilíbrio $B^*$], "figures/fig3_equilibrio.png",
        [#emph[Fonte:] results/results.csv. Menor orçamento com ganho persistente de IPC. ≤1: o limiar já vale no menor orçamento. >128: o limiar não se mantém até o maior orçamento.]
      )

      #result_figure(
        [4], [TAGE contra GShare com 2× e 4× mais bits], "figures/fig4_gshare_maior.png",
        [#emph[Fonte:] results/results.csv. Ganho de IPC do TAGE de 64 e 128 KB contra o GShare de mesmo perfil com 2× e 4× mais armazenamento.]
      )

      #block(width: 100%, below: 2mm)[
        #text(size: 26pt, weight: "bold", fill: blue)[Figura 5. Efeito do aquecimento no TAGE de 128 KB]
      ]
      #block(width: 100%, height: 165mm, fill: white, stroke: 0.8pt + lightgray, inset: 4mm)[
        #text(size: 17pt)[MPKI, escala de 0 a 15. Azul: 50M de aquecimento. Laranja: 100M.]
        #v(3mm)
        #warmbar([mcf], 14.222870, 14.333340, [14,222870], [14,333340], [+0,78%. Dentro do limite de 1%.], false)
        #warmbar([cam4], 4.404240, 4.972930, [4,404240], [4,972930], [+12,91%. Acima do limite de 1%.], true)
        #warmbar([exchange2], 1.675700, 1.657740, [1,675700], [1,657740], [−1,07%. Acima do limite de 1%.], true)
        #warmbar([fotonik3d], 0.000830, 0.000830, [0,000830], [0,000830], [0,00%. Dentro do limite de 1%.], false)
      ]
      #block(width: 100%, below: 5mm)[
        #small[#emph[Fonte:] results/results.csv, quatro pares warmcheck. Mais aquecimento desloca a janela de medição. No cam4 o MPKI subiu, o que indica mudança de fase, e não subtreino. Todas as figuras usam 50M nos dois preditores.]
      ]

    ],
  )
  ]
]

#place(top + left, dx: 0mm, dy: 1161mm)[
  #block(width: 100%, height: 28mm, fill: blue, inset: (x: 18mm, y: 6mm))[
    #grid(
      columns: (1fr, 1fr, 1fr),
      align: (left, center, right),
      [#text(size: 16pt, fill: white)[Arquitetura de Computadores III, TP 2, 2026/2]],
      [#text(size: 16pt, fill: white)[Seminário Científico, PUC Minas]],
      [#text(size: 14pt, fill: white)[35 programas · 669 execuções · 5 figuras]],
    )
  ]
]
