#set page(width: 841mm, height: 1189mm, margin: 0mm)
#set text(font: "DejaVu Sans", size: 24.5pt, lang: "pt")
#set par(justify: true, leading: 0.66em, spacing: 0.85em)

#let blue = rgb("356b91")
#let darkblue = rgb("234f70")
#let pale = rgb("edf4f9")
#let orange = rgb("c9652b")
#let gray = rgb("626b72")
#let lightgray = rgb("d4dce1")

#let section(title, body) = [
  #block(width: 100%, fill: pale, inset: (x: 3mm, y: 1.5mm), below: 3mm)[
    #text(size: 28.5pt, weight: "bold", fill: blue)[#title]
  ]
  #block(width: 100%, below: 4.5mm)[#body]
]

#let small(body) = text(size: 18.5pt, body)
#let bullet(body) = block(inset: (left: 5mm), below: 2.2mm)[• #body]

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
  #block(width: 100%, below: 3.2mm)[
    #set par(spacing: 0.35em, leading: 0.45em)
    #text(size: 17.5pt, weight: "bold", fill: darkblue)[#label]
    #v(1mm)
    #grid(
      columns: (20mm, 1fr, 34mm),
      column-gutter: 2mm,
      row-gutter: 1.6mm,
      align: (left + horizon, left + horizon, right + horizon),
      [#text(size: 14pt)[50M]],
      [#box(width: calc.max(0.8mm, 275mm * (v50 / 15.0)), height: 3.4mm, fill: blue)],
      [#text(size: 14pt)[#t50]],
      [#text(size: 14pt)[100M]],
      [#box(width: calc.max(0.8mm, 275mm * (v100 / 15.0)), height: 3.4mm, fill: orange)],
      [#text(size: 14pt)[#t100]],
    )
    #v(1mm)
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
          inset: 2.3mm,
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

        #text(weight: "bold")[Critério.] Para cada perfil, calculamos o menor orçamento $B^*$ a partir do qual o ganho de IPC atinge o limiar $tau$ e permanece acima dele nos orçamentos maiores ($tau in {1%, 2%, 5%}$). A hipótese é sustentada se dois perfis distarem ao menos dois degraus de orçamento (fator $4 times$) com a mesma ordenação em todos os limiares, mantendo-se o resultado no #emph[leave-one-out].
      ]

      #section([Programas e perfis])[
        Um traço por programa, escolhido com semente 2026. Os perfis usam medidas de um bimodal de 8 KB, sem consultar os resultados do GShare ou do TAGE.

        #table(
          columns: (0.48fr, 0.14fr, 0.38fr),
          inset: 2.1mm,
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
          inset: 1.9mm,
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

      #section([Resultados e veredito])[
        #text(weight: "bold")[Veredito: hipótese sustentada.] Pelo critério congelado em IPC, o perfil #emph[Grande footprint] mantém $B^* <= 1$ KB nos três limiares ($tau in {1%, 2%, 5%}$), enquanto o perfil #emph[Regular] permanece em $B^* > 128$ KB em todos eles. Pela convenção conservadora ($<= 1$ KB como 1 KB; $> 128$ KB como 256 KB), a distância entre esses dois perfis é de 8 degraus de orçamento (fator $256 times$) com a mesma ordenação em toda a faixa. O perfil #emph[Dependente de dados] atinge $B^* <= 1$ KB em 1% e 2%, mas cai abaixo de 5% em 64 e 128 KB ($B^* > 128$ KB).

        #bullet[#text(weight: "bold")[Estabilidade (#emph[leave-one-out]).] A sustentação se manteve nas 35 exclusões individuais de programas, preservando sempre o mesmo par ordenado. A maior variação pontual de ganho de IPC foi de 3,08 pontos percentuais ao excluir `server_038`, com deslocamento de $B^*$ em cinco programas sem alterar o veredito.]
        #bullet[#text(weight: "bold")[Verificações de robustez.] A sustentação manteve-se ao restringir a amostra ao SPEC CPU2017 e em 125 das 150 combinações válidas da grade de classificação. Pelo critério do primeiro orçamento ($B^(*,"prim")$), o resultado foi inconclusivo, pois o perfil #emph[Regular] supera 1% e 2% em 1–2 KB mas cai a 0,84% em 128 KB. Pelo critério de MPKI, a hipótese seria rejeitada ($B^* <= 2$ KB em todos os perfis), indicando que a redução de erros não se traduz de forma uniforme em IPC.]
        #bullet[#text(weight: "bold")[GShare ampliado.] Mesmo frente ao GShare com quatro vezes mais armazenamento (512 KB), o TAGE de 128 KB manteve ganhos de IPC de 3,89% em #emph[Grande footprint], 3,68% em #emph[Dependente de dados] e 0,83% em #emph[Regular].]
      ]

      #section([Limitações])[
        #bullet[O ChampSim mantém a predição em um ciclo. Área, energia e latência de acesso não entram no custo em bits.]
        #bullet[Cada programa tem um traço, e os servidores do IPC-1 vêm de AArch64 com protocolo mais curto (20M + 80M). A repetição da análise apenas com SPEC CPU2017 mitigou essa diferença e manteve a sustentação.]
        #bullet[As sete tabelas do TAGE ficam fixas (aproveitamento efetivo de 98,05%), o que reduz o número de entradas em 1 e 2 KB.]
        #bullet[O TAGE de 128 KB excedeu 1% de variação de MPKI no aquecimento dobrado em dois dos quatro programas testados. As figuras de desempenho mantêm o aquecimento padrão pareado (50M no SPEC17 e 20M nos servidores) nos dois preditores.]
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
          step([6], [Verificar], [LOO, robustez e aquecimento]),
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
        [1], [MPKI por orçamento e perfil], "figures_v2/fig1_mpki.png",
        [#emph[Fonte:] results/results.csv. Média aritmética do MPKI por perfil, com escala log₂ no orçamento.]
      )

      #result_figure(
        [2], [Ganho de IPC do TAGE sobre o GShare], "figures_v2/fig2_ganho_ipc.png",
        [#emph[Fonte:] results/results.csv. Média geométrica de IPC_TAGE/IPC_GShare menos 1, por perfil, com linhas tracejadas nos limiares de 1%, 2% e 5%.]
      )

      #result_figure(
        [3], [Orçamento de equilíbrio $B^*$], "figures_v2/fig3_equilibrio.png",
        [#emph[Fonte:] results/results.csv. Menor orçamento com ganho persistente de IPC. O valor >128 indica que o limiar não se manteve até o maior orçamento.]
      )

      #result_figure(
        [4], [TAGE contra GShare com 2× e 4× mais bits], "figures_v2/fig4_gshare_maior.png",
        [#emph[Fonte:] results/results.csv. Ganho de IPC do TAGE de 64 e 128 KB contra o GShare de mesmo perfil com 2× e 4× mais armazenamento.]
      )

      #block(width: 100%, below: 2mm)[
        #text(size: 26pt, weight: "bold", fill: blue)[Figura 5. Efeito do aquecimento no TAGE de 128 KB]
      ]
      #block(width: 100%, height: 140mm, fill: white, stroke: 0.8pt + lightgray, inset: 4mm)[
        #set par(spacing: 0.45em)
        #text(size: 16.5pt)[MPKI, escala de 0 a 15. Azul: 50M de aquecimento. Laranja: 100M.]
        #v(3mm)
        #warmbar([mcf], 14.222870, 14.333340, [14,222870], [14,333340], [+0,78%. Dentro do limite de 1%.], false)
        #warmbar([cam4], 4.404240, 4.972930, [4,404240], [4,972930], [+12,91%. Acima do limite de 1%.], true)
        #warmbar([exchange2], 1.675700, 1.657740, [1,675700], [1,657740], [−1,07%. Acima do limite de 1%.], true)
        #warmbar([fotonik3d], 0.000830, 0.000830, [0,000830], [0,000830], [0,00%. Dentro do limite de 1%.], false)
      ]
      #block(width: 100%, below: 5mm)[
        #small[#emph[Fonte:] results/results.csv, quatro pares warmcheck. A bateria adicional com 100M não foi executada antes da entrega; o CSV final mantém o aquecimento padrão (50M no SPEC17 e 20M nos servidores) nos dois preditores.]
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
