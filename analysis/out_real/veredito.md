# Veredito da Hipótese — SUSTENTADA

> **Conclusão oficial (critérios congelados — Seção 3.3 do artigo):** Hipótese CORROBORADA (SUSTENTADA): há diferença relevante (>= 2 degraus de orçamento, fator >= 4x) com ordenação consistente entre perfis para todos os limiares tau em {1%, 2%, 5%}, e a conclusão se mantém em todas as 35 exclusões leave-one-out.

## 1. Auditoria de Integridade do CSV de Entrada

- **Arquivo analisado:** `results/results.csv`
- **Status da validação:** APROVADO
- **Total de execuções:** 669 ({'main': 556, 'extra': 70, 'classify': 35, 'warmcheck': 8})
- **Programas cobertos:** 35 ({'spec17': 20, 'server': 15})
- **Distribuição por perfil:** {'regular': 13, 'grande_footprint': 12, 'dependente_de_dados': 10}
- **Defasagem máxima efetivo/nominal (TAGE):** 1.95% (razão mínima = 0.9805, equivalente a 0.0284 degraus de orçamento vs margem de 2 degraus — DENTRO DA MARGEM).

## 2. Orçamento de Equilíbrio $B^*_{\mathcal{P}}$ em IPC (Critério Principal)

| Perfil | n | B* (1%) | B* (2%) | B* (5%) |
| --- | --- | --- | --- | --- |
| Regular | 13 | > 128 KB (prim: <= 1 KB) | > 128 KB (prim: <= 1 KB) | > 128 KB |
| Dependente de dados | 10 | <= 1 KB | <= 1 KB | > 128 KB (prim: <= 1 KB) |
| Grande footprint | 12 | <= 1 KB | <= 1 KB | <= 1 KB |
| Global (35 programas) | 35 | <= 1 KB | <= 1 KB | > 128 KB (prim: <= 1 KB) |

### Distância em Degraus de Orçamento ($|\log_2 B^*_C - \log_2 B^*_A|$)

Convenção conservadora para valores censurados: `<= 1 KB` = 1 KB ($\log_2 = 0$), `> 128 KB` = 256 KB ($\log_2 = 8$). Diferença relevante: $\geq 2$ degraus (fator $\geq 4\times$).

#### Limiar $\tau = 1%$ (máx. distância = 8 degraus)
| Par de perfis | B* (A) | B* (B) | Distância (degraus) | Ordenação | Relevante (>=2)? |
| --- | --- | --- | --- | --- | --- |
| Dependente de dados vs Grande footprint | <= 1 KB | <= 1 KB | 0.00 | dependente_de_dados == grande_footprint | Não |
| Dependente de dados vs Regular | <= 1 KB | > 128 KB | 8.00 | dependente_de_dados < regular | Sim |
| Grande footprint vs Regular | <= 1 KB | > 128 KB | 8.00 | grande_footprint < regular | Sim |

#### Limiar $\tau = 2%$ (máx. distância = 8 degraus)
| Par de perfis | B* (A) | B* (B) | Distância (degraus) | Ordenação | Relevante (>=2)? |
| --- | --- | --- | --- | --- | --- |
| Dependente de dados vs Grande footprint | <= 1 KB | <= 1 KB | 0.00 | dependente_de_dados == grande_footprint | Não |
| Dependente de dados vs Regular | <= 1 KB | > 128 KB | 8.00 | dependente_de_dados < regular | Sim |
| Grande footprint vs Regular | <= 1 KB | > 128 KB | 8.00 | grande_footprint < regular | Sim |

#### Limiar $\tau = 5%$ (máx. distância = 8 degraus)
| Par de perfis | B* (A) | B* (B) | Distância (degraus) | Ordenação | Relevante (>=2)? |
| --- | --- | --- | --- | --- | --- |
| Dependente de dados vs Grande footprint | > 128 KB | <= 1 KB | 8.00 | grande_footprint < dependente_de_dados | Sim |
| Dependente de dados vs Regular | > 128 KB | > 128 KB | 0.00 | dependente_de_dados == regular | Não |
| Grande footprint vs Regular | <= 1 KB | > 128 KB | 8.00 | grande_footprint < regular | Sim |

### Pares com Diferença Relevante e Ordenação Consistente em Todos os $\tau$

- **Grande footprint < Regular**: degraus por $\tau$ = {'1%': 8.0, '2%': 8.0, '5%': 8.0} (mínimo = 8 degraus).
- **Inversões de ordenação entre limiares $\tau$:** nenhuma.

## 3. Estabilidade no Leave-One-Out (LOO — 35 Exclusões)

- **Execuções LOO que sustentam a hipótese:** 35/35
- **Execuções LOO que preservam o veredito base:** 35/35
- **Preserva o mesmo par ordenado em 100% do LOO:** Sim
- **Programas cuja exclusão altera o veredito:** nenhum
- **Programas cuja exclusão desloca algum $B^*$:** ['605.mcf_s', '620.omnetpp_s', '627.cam4_s', 'server_018', 'server_038']
- **Maior distorção pontual $|\Delta G(B)|$:** 3.0798 pontos percentuais

### 5 Benchmarks Mais Influentes no LOO

| excluded_program | profile | max_abs_delta_gain_ipc_pct | bstar_changes | base_verdict_loo |
| --- | --- | --- | --- | --- |
| server_038 | grande_footprint | 3.0798 | tau=5%:2 KB | SUSTENTADA_BASE |
| server_035 | grande_footprint | 2.4413 | nenhuma | SUSTENTADA_BASE |
| server_027 | grande_footprint | 1.4189 | nenhuma | SUSTENTADA_BASE |
| server_015 | regular | 1.3886 | nenhuma | SUSTENTADA_BASE |
| 644.nab_s | dependente_de_dados | 1.3762 | nenhuma | SUSTENTADA_BASE |

## 4. Verificações de Robustez (não alteram o veredito principal)

1. **Primeiro orçamento $B^{*,\mathrm{prim}}$ (IPC):** `INCONCLUSIVA` — Não houve par de perfis com diferença relevante (>= 2 degraus) e mesma ordenação em todos os valores de tau, nem proximidade <= 1 degrau em todos os casos.
2. **Critério em redução de MPKI ($\tau_M \in \{5\%, 10\%, 20\%\}$):** `REJEITADA` — Todos os pares de perfis distam no máximo 1 degrau em todos os valores de tau.
3. **Apenas programas SPEC CPU2017:** `SUSTENTADA_BASE` (perfis elegíveis $\geq 4$: ['dependente_de_dados', 'regular']; excluídos $< 4$: ['grande_footprint']; contagens: {'regular': 10, 'dependente_de_dados': 9, 'grande_footprint': 1}).
4. **Grade alternativa de percentis de classificação (`thresholds.json`):** 150 combinações (10 partições únicas) — vereditos base: {'SUSTENTADA_BASE': 125, 'INCONCLUSIVA': 25}.

## 5. Verificação de Aquecimento (TAGE 128 KB — 50M vs 100M)

- **Pares avaliados:** 4
- **Programas acima do limiar de 1% de variação absoluta de MPKI:** 2 (['627.cam4_s', '648.exchange2_s'])
- **Maior variação absoluta observada:** 12.9123%
