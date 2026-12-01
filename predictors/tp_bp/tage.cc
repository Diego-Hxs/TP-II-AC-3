// TAGE -- RESPONSÁVEL: pessoa 2.
//
// Especificação (Seção 3.1 do artigo):
//  - preditor base sem tags (contadores de 2 bits indexados pelo endereço);
//  - N tabelas com tags parciais, históricos em série geométrica
//    L(i) = floor(alpha^(i-1) * L(1) + 0.5);
//  - entrada: contador de 3 bits + tag + 1 bit de utilidade;
//  - TAGE puro (sem corretor estatístico nem preditor de laços);
//  - regra de escala por orçamento: configuração-base * 2^k, ajuste de +-1 no
//    expoente de cada tabela, maior tamanho <= orçamento, desempates fixos;
//  - storage_bits() = base + soma(entradas * (3 + tag + 1)). Sem histórico.
//
// Sugestão: portar o código do CBP de Seznec e parametrizar os tamanhos.
// Se precisar do histórico de caminho, use track_other() em predictor.h.
//
// Enquanto não estiver implementado, rodar com TP_PRED=tage aborta com erro.
#include <stdexcept>

#include "predictor.h"

std::unique_ptr<tp::DirPredictor> tp::make_tage(uint64_t /*budget_bits*/)
{
  throw std::logic_error("TAGE ainda nao implementado (predictors/tp_bp/tage.cc)");
}
