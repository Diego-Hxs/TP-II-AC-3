// Interface comum aos preditores do TP (bimodal, GShare, TAGE).
//
// O módulo tp_bp (tp_bp.cc) cuida de tudo que é do ChampSim: escolhe o
// preditor pela variável de ambiente, chama predict/update apenas para
// desvios CONDICIONAIS e conta os erros de predição na fase de medição.
// Quem implementa um preditor só precisa preencher esta interface.
#ifndef TP_PREDICTOR_H
#define TP_PREDICTOR_H

#include <cstdint>
#include <memory>
#include <string>

namespace tp
{
struct DirPredictor {
  virtual ~DirPredictor() = default;

  // Prevê a direção de um desvio condicional (true = tomado).
  virtual bool predict(uint64_t ip) = 0;

  // Chamado logo após predict() para o MESMO desvio, com o resultado real.
  // Não há outro desvio entre predict() e update(), então o preditor pode
  // guardar o estado calculado em predict() (índices, provedor do TAGE etc.).
  virtual void update(uint64_t ip, bool taken) = 0;

  // Chamado para desvios NÃO condicionais (saltos, chamadas, retornos).
  // Opcional: útil se o TAGE quiser atualizar histórico de caminho.
  virtual void track_other(uint64_t /*ip*/, uint64_t /*target*/, uint8_t /*branch_type*/) {}

  // Bits de armazenamento contabilizados pela metodologia: contadores, tags
  // e bits de utilidade. NÃO inclui o registrador de histórico global.
  virtual uint64_t storage_bits() const = 0;

  // Descrição legível da configuração (ex.: "gshare n=14"), vai para o JSON.
  virtual std::string config() const = 0;
};

// budget_bits = orçamento NOMINAL em bits (KB * 8192).
// Cada fábrica deve devolver um preditor com storage_bits() <= budget_bits.
std::unique_ptr<DirPredictor> make_bimodal(uint64_t budget_bits); // pronto (pessoa 1)
std::unique_ptr<DirPredictor> make_gshare(uint64_t budget_bits);  // pessoa 4
std::unique_ptr<DirPredictor> make_tage(uint64_t budget_bits);    // pessoa 2
} // namespace tp

#endif
