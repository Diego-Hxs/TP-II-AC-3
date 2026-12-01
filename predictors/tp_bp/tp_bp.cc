#include "tp_bp.h"

#include <cstdlib>
#include <fstream>
#include <iostream>
#include <stdexcept>

#include "instruction.h"

// O ChampSim proíbe módulos de incluir ooo_cpu.h (guarda CHAMPSIM_MODULE),
// mas precisamos ler O3_CPU::warmup para contar só a fase de medição.
// Só este arquivo faz isso; os preditores não dependem do ChampSim.
#undef CHAMPSIM_MODULE
#include "ooo_cpu.h"

namespace
{
std::string env_or(const char* name, const char* fallback)
{
  const char* v = std::getenv(name);
  return (v != nullptr && *v != '\0') ? std::string{v} : std::string{fallback};
}
} // namespace

tp_bp::tp_bp(O3_CPU* cpu) : champsim::modules::branch_predictor(cpu)
{
  pred_name = env_or("TP_PRED", "bimodal");
  budget_kb = std::stoull(env_or("TP_BUDGET_KB", "8"));
  stats_out = env_or("TP_STATS_OUT", "");
  branch_out = env_or("TP_BRANCH_OUT", "");

  const uint64_t budget_bits = budget_kb * 8192;
  if (pred_name == "bimodal")
    pred = tp::make_bimodal(budget_bits);
  else if (pred_name == "gshare")
    pred = tp::make_gshare(budget_bits);
  else if (pred_name == "tage")
    pred = tp::make_tage(budget_bits);
  else
    throw std::invalid_argument("TP_PRED desconhecido: " + pred_name);

  if (pred->storage_bits() > budget_bits)
    throw std::logic_error("preditor excede o orcamento nominal: " + pred->config());

  std::cerr << "[tp_bp] " << pred->config() << " | nominal=" << budget_kb << " KB"
            << " | efetivo=" << pred->storage_bits() << " bits\n";
}

bool tp_bp::in_warmup() const { return intern_->warmup; }

bool tp_bp::predict_branch(champsim::address ip, champsim::address, bool, uint8_t branch_type)
{
  if (branch_type != BRANCH_CONDITIONAL)
    return true; // não condicional: tomado (o BTB fornece o alvo)
  last_prediction = pred->predict(ip.to<uint64_t>());
  return last_prediction;
}

void tp_bp::last_branch_result(champsim::address ip, champsim::address branch_target, bool taken, uint8_t branch_type)
{
  const auto pc = ip.to<uint64_t>();
  if (branch_type != BRANCH_CONDITIONAL) {
    pred->track_other(pc, branch_target.to<uint64_t>(), branch_type);
    return;
  }

  if (in_warmup()) {
    ++warmup_branches;
  } else {
    ++cond_branches;
    if (last_prediction != taken)
      ++cond_mispredicts;
    if (!branch_out.empty()) {
      auto& c = per_branch[pc];
      ++c.exec;
      c.taken += taken ? 1 : 0;
    }
  }
  pred->update(pc, taken);
}

void tp_bp::write_outputs() const
{
  if (!stats_out.empty()) {
    std::ofstream f{stats_out};
    f << "{\n"
      << "  \"predictor\": \"" << pred_name << "\",\n"
      << "  \"budget_kb\": " << budget_kb << ",\n"
      << "  \"storage_bits\": " << pred->storage_bits() << ",\n"
      << "  \"config\": \"" << pred->config() << "\",\n"
      << "  \"warmup_cond_branches\": " << warmup_branches << ",\n"
      << "  \"cond_branches\": " << cond_branches << ",\n"
      << "  \"cond_mispredicts\": " << cond_mispredicts << "\n"
      << "}\n";
  }
  if (!branch_out.empty()) {
    std::ofstream f{branch_out};
    f << "ip,exec,taken\n";
    for (const auto& [pc, c] : per_branch)
      f << pc << ',' << c.exec << ',' << c.taken << '\n';
  }
}

tp_bp::~tp_bp()
{
  // O ChampSim move o módulo ao construí-lo; o objeto de origem fica com
  // pred == nullptr e não deve escrever nada.
  if (pred)
    write_outputs();
}
