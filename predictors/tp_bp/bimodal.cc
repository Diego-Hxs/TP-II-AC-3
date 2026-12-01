// Bimodal: tabela de contadores saturados de 2 bits indexada pelo endereço.
// Usado como preditor de referência da classificação (8 KB) e,
// em trabalhos futuros, como preditor pequeno do cenário de overriding (1 KB).
#include <stdexcept>
#include <vector>

#include "predictor.h"

namespace
{
class Bimodal final : public tp::DirPredictor
{
  unsigned log2_entries;
  uint64_t mask;
  std::vector<uint8_t> table; // contadores de 2 bits (0..3), começam em 1 (fracamente não tomado)

  uint64_t index(uint64_t ip) const { return (ip ^ (ip >> log2_entries)) & mask; }

public:
  explicit Bimodal(unsigned n) : log2_entries(n), mask((uint64_t{1} << n) - 1), table(uint64_t{1} << n, 1) {}

  bool predict(uint64_t ip) override { return table[index(ip)] >= 2; }

  void update(uint64_t ip, bool taken) override
  {
    auto& c = table[index(ip)];
    if (taken && c < 3)
      ++c;
    else if (!taken && c > 0)
      --c;
  }

  uint64_t storage_bits() const override { return 2 * table.size(); }
  std::string config() const override { return "bimodal n=" + std::to_string(log2_entries); }
};
} // namespace

std::unique_ptr<tp::DirPredictor> tp::make_bimodal(uint64_t budget_bits)
{
  // maior n tal que 2 * 2^n <= orçamento
  unsigned n = 0;
  while ((uint64_t{2} << (n + 1)) <= budget_bits)
    ++n;
  if ((uint64_t{2} << n) > budget_bits)
    throw std::invalid_argument("orcamento pequeno demais para o bimodal");
  return std::make_unique<Bimodal>(n);
}
