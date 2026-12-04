# Veredito da Hipótese — SUSTENTADA

> **Conclusão oficial (critérios congelados — Seção 3.3 do artigo):** Hipótese CORROBORADA (SUSTENTADA): há diferença relevante (>= 2 degraus de orçamento, fator >= 4x) com ordenação consistente entre perfis para todos os limiares tau em {1%, 2%, 5%}, e a conclusão se mantém em todas as 35 exclusões leave-one-out.

## 1. Auditoria de Integridade do CSV de Entrada

- **Arquivo analisado:** `results/mock_results.csv`
- **Status da validação:** APROVADO
- **Total de execuções:** 669 ({'main': 556, 'extra': 70, 'classify': 35, 'warmcheck': 8})
- **Programas cobertos:** 35 ({'spec17': 20, 'server': 15})
- **Distribuição por perfil:** {'regular': 13, 'grande_footprint': 12, 'dependente_de_dados': 10}
- **Defasagem máxima efetivo/nominal (TAGE):** 1.95% (razão mínima = 0.9805, equivalente a 0.0284 degraus de orçamento vs margem de 2 degraus — DENTRO DA MARGEM).

## 2. Orçamento de Equilíbrio $B^*_{\mathcal{P}}$ em IPC (Critério Principal)

| Perfil | n | B* (1%) | B* (2%) | B* (5%) |
| --- | --- | --- | --- | --- |
| Regular | 13 | 64 KB | > 128 KB | > 128 KB |
| Dependente de dados | 10 | 4 KB | 4 KB | 16 KB |
| Grande footprint | 12 | 8 KB | 32 KB | > 128 KB |
| Global (35 programas) | 35 | 8 KB | 16 KB | > 128 KB |

### Distância em Degraus de Orçamento ($|\log_2 B^*_C - \log_2 B^*_A|$)

Convenção conservadora para valores censurados: `<= 1 KB` = 1 KB ($\log_2 = 0$), `> 128 KB` = 256 KB ($\log_2 = 8$). Diferença relevante: $\geq 2$ degraus (fator $\geq 4\times$).

#### Limiar $\tau = 1%$ (máx. distância = 4 degraus)
| Par de perfis | B* (A) | B* (B) | Distância (degraus) | Ordenação | Relevante (>=2)? |
| --- | --- | --- | --- | --- | --- |
| Dependente de dados vs Grande footprint | 4 KB | 8 KB | 1.00 | dependente_de_dados < grande_footprint | Não |
| Dependente de dados vs Regular | 4 KB | 64 KB | 4.00 | dependente_de_dados < regular | Sim |
| Grande footprint vs Regular | 8 KB | 64 KB | 3.00 | grande_footprint < regular | Sim |

#### Limiar $\tau = 2%$ (máx. distância = 6 degraus)
| Par de perfis | B* (A) | B* (B) | Distância (degraus) | Ordenação | Relevante (>=2)? |
| --- | --- | --- | --- | --- | --- |
| Dependente de dados vs Grande footprint | 4 KB | 32 KB | 3.00 | dependente_de_dados < grande_footprint | Sim |
| Dependente de dados vs Regular | 4 KB | > 128 KB | 6.00 | dependente_de_dados < regular | Sim |
| Grande footprint vs Regular | 32 KB | > 128 KB | 3.00 | grande_footprint < regular | Sim |

#### Limiar $\tau = 5%$ (máx. distância = 4 degraus)
| Par de perfis | B* (A) | B* (B) | Distância (degraus) | Ordenação | Relevante (>=2)? |
| --- | --- | --- | --- | --- | --- |
| Dependente de dados vs Grande footprint | 16 KB | > 128 KB | 4.00 | dependente_de_dados < grande_footprint | Sim |
| Dependente de dados vs Regular | 16 KB | > 128 KB | 4.00 | dependente_de_dados < regular | Sim |
| Grande footprint vs Regular | > 128 KB | > 128 KB | 0.00 | grande_footprint == regular | Não |

### Pares com Diferença Relevante e Ordenação Consistente em Todos os $\tau$

- **Dependente de dados < Regular**: degraus por $\tau$ = {'1%': 4.0, '2%': 6.0, '5%': 4.0} (mínimo = 4 degraus).
- **Inversões de ordenação entre limiares $\tau$:** nenhuma.

## 3. Estabilidade no Leave-One-Out (LOO — 35 Exclusões)

- **Execuções LOO que sustentam a hipótese:** 35/35
- **Execuções LOO que preservam o veredito base:** 35/35
- **Preserva o mesmo par ordenado em 100% do LOO:** Sim
- **Programas cuja exclusão altera o veredito:** nenhum
- **Programas cuja exclusão desloca algum $B^*$:** ['602.gcc_s', 'server_018', 'server_025', 'server_038']
- **Maior distorção pontual $|\Delta G(B)|$:** 0.1777 pontos percentuais

### 5 Benchmarks Mais Influentes no LOO

| excluded_program | profile | max_abs_delta_gain_ipc_pct | bstar_changes | base_verdict_loo |
| --- | --- | --- | --- | --- |
| 641.leela_s | dependente_de_dados | 0.1777 | nenhuma | SUSTENTADA_BASE |
| server_018 | dependente_de_dados | 0.1691 | tau=1%:2 KB | SUSTENTADA_BASE |
| 620.omnetpp_s | dependente_de_dados | 0.1564 | nenhuma | SUSTENTADA_BASE |
| 627.cam4_s | dependente_de_dados | 0.1312 | nenhuma | SUSTENTADA_BASE |
| server_015 | regular | 0.1197 | nenhuma | SUSTENTADA_BASE |

## 4. Verificações de Robustez (não alteram o veredito principal)

1. **Primeiro orçamento $B^{*,\mathrm{prim}}$ (IPC):** `SUSTENTADA_BASE` — 1 par(es) de perfis mantêm distância >= 2 degraus com ordenação consistente em todos os valores de tau.
2. **Critério em redução de MPKI ($\tau_M \in \{5\%, 10\%, 20\%\}$):** `SUSTENTADA_BASE` — 1 par(es) de perfis mantêm distância >= 2 degraus com ordenação consistente em todos os valores de tau.
3. **Apenas programas SPEC CPU2017:** `SUSTENTADA_BASE` (perfis elegíveis $\geq 4$: ['dependente_de_dados', 'regular']; excluídos $< 4$: ['grande_footprint']; contagens: {'regular': 10, 'dependente_de_dados': 9, 'grande_footprint': 1}).
4. **Grade alternativa de percentis de classificação (`thresholds.json`):** 150 combinações (10 partições únicas) — vereditos base: {'SUSTENTADA_BASE': 150}.

## 5. Verificação de Aquecimento (TAGE 128 KB — 50M vs 100M)

- **Pares avaliados:** 4
- **Programas acima do limiar de 1% de variação absoluta de MPKI:** 2 (['627.cam4_s', '648.exchange2_s'])
- **Maior variação absoluta observada:** 9.4999%
