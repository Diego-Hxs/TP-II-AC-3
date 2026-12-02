// GShare
// tabela de 2^n contadores saturados de 2 bits;
// índice = (ip XOR histórico global) nos n bits menos significativos;
// histórico global com n bits, atualizado só com desvios condicionais;
// orçamento: 2^(n+1) bits -> n = floor(log2(budget_bits / 2)).

#include <stdexcept>
#include <string>
#include <vector>

#include "predictor.h"

namespace
{
class GShare final : public tp::DirPredictor
{
  unsigned n;
  uint64_t mask;
  uint64_t ghr = 0;
  uint64_t idx = 0;           // índice calculado em predict(), reusado em update()
  std::vector<uint8_t> table; // contadores 0..3; começam em 1 (fracamente não tomado), como o bimodal

  uint64_t index(uint64_t ip) const { return (ip ^ ghr) & mask; }

public:
  explicit GShare(unsigned n_) : n(n_), mask((uint64_t{1} << n_) - 1), table(uint64_t{1} << n_, 1) {}

  bool predict(uint64_t ip) override
  {
    idx = index(ip);
    return table[idx] >= 2;
  }

  void update(uint64_t /*ip*/, bool taken) override
  {
    auto& c = table[idx];
    if (taken && c < 3)
      ++c;
    else if (!taken && c > 0)
      --c;
    ghr = ((ghr << 1) | (taken ? 1 : 0)) & mask;
  }

  uint64_t storage_bits() const override { return uint64_t{2} << n; } // 2 * 2^n, sem o GHR
  std::string config() const override { return "gshare n=" + std::to_string(n) + " hist=" + std::to_string(n); }
};
} // namespace

std::unique_ptr<tp::DirPredictor> tp::make_gshare(uint64_t budget_bits)
{
  // maior n tal que 2 * 2^n <= budget_bits
  if (budget_bits < 4)
    throw std::invalid_argument("orcamento pequeno demais para o gshare");
  unsigned n = 0;
  while ((uint64_t{2} << (n + 1)) <= budget_bits)
    ++n;
  return std::make_unique<GShare>(n);
}
