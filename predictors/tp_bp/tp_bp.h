// Módulo de preditor de desvios do ChampSim usado no TP.
//
// Um único binário do ChampSim roda todas as configurações. A escolha é
// feita por variáveis de ambiente (o scripts/run_jobs.py as define):
//
//   TP_PRED        bimodal | gshare | tage
//   TP_BUDGET_KB   orçamento nominal em KB (1 KB = 8192 bits)
//   TP_STATS_OUT   caminho do JSON com as estatísticas do preditor
//   TP_BRANCH_OUT  (opcional) CSV por desvio estático, usado na classificação
//
// Só desvios condicionais passam pelo preditor. Os demais são previstos como
// tomados (o alvo vem do BTB, que é igual para todas as configurações).
#ifndef BRANCH_TP_BP_H
#define BRANCH_TP_BP_H

#include <cstdint>
#include <memory>
#include <string>
#include <unordered_map>

#include "address.h"
#include "modules.h"
#include "predictor.h"

struct tp_bp : champsim::modules::branch_predictor {
  std::unique_ptr<tp::DirPredictor> pred;
  std::string pred_name, stats_out, branch_out;
  uint64_t budget_kb = 0;

  bool last_prediction = false;
  uint64_t cond_branches = 0, cond_mispredicts = 0; // só na fase de medição
  uint64_t warmup_branches = 0;

  struct BranchCount {
    uint64_t exec = 0, taken = 0;
  };
  std::unordered_map<uint64_t, BranchCount> per_branch; // só se TP_BRANCH_OUT

  explicit tp_bp(O3_CPU* cpu);
  tp_bp(tp_bp&&) = default;
  ~tp_bp();

  bool predict_branch(champsim::address ip, champsim::address predicted_target, bool always_taken, uint8_t branch_type);
  void last_branch_result(champsim::address ip, champsim::address branch_target, bool taken, uint8_t branch_type);

private:
  bool in_warmup() const;
  void write_outputs() const;
};

#endif
