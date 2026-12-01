// GShare -- RESPONSÁVEL: pessoa 4.
//
// Especificação (Seção 3.1 do artigo):
//  - uma tabela de 2^n contadores saturados de 2 bits;
//  - índice = (endereço XOR histórico global) nos n bits menos significativos;
//  - registrador de histórico global com n bits (comprimento = bits do índice),
//    atualizado só com desvios condicionais;
//  - orçamento: 2^(n+1) bits -> para B KB, n = log2(B * 8192 / 2).
//
// Enquanto não estiver implementado, rodar com TP_PRED=gshare aborta com erro.
#include <stdexcept>

#include "predictor.h"

std::unique_ptr<tp::DirPredictor> tp::make_gshare(uint64_t /*budget_bits*/)
{
  throw std::logic_error("GShare ainda nao implementado (predictors/tp_bp/gshare.cc)");
}
