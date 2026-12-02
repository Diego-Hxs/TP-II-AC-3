// TAGE (TAgged GEometric history length) -- RESPONSÁVEL: pessoa 2.
//
// Porta do TAGE puro de Seznec & Michaud (2006) / CBP-2 para o ChampSim,
// parametrizado por orçamento nominal de armazenamento em bits.
//
// Especificação (Seção 3.1 do artigo):
//  - preditor base sem tags (T0): contadores saturados de 2 bits indexados pelo PC;
//  - N = 7 tabelas com tags parciais (T1..T7), históricos em série geométrica
//    L(i) = floor(alpha^(i-1) * L(1) + 0.5), com L(1) = 5, L(7) = 130
//    => L = {5, 9, 15, 25, 44, 76, 130};
//  - larguras de tag fixas entre orçamentos: W = {9, 9, 10, 10, 11, 11, 12} bits;
//  - entrada de Ti (i >= 1): contador assinalado de 3 bits (-4..+3) + tag de W[i] bits
//    + 1 bit de utilidade (u in {0, 1});
//  - TAGE puro (sem corretor estatístico nem preditor de laços);
//  - regra de escala por orçamento:
//      * configuração-base (k = 0): expoentes (13, 9, 9, 9, 9, 9, 9, 9);
//      * referência para orçamento B: configuração-base deslocada por k inteiro
//        (possivelmente negativo), maior k com tamanho total <= B e expoentes >= 1;
//      * espaço de busca: variação de {-1, 0, +1} no expoente de cada tabela
//        (inclusive o preditor base), mantendo expoentes >= 1 e tamanho total <= B;
//      * seleção: maior tamanho total <= B; desempate pela menor soma dos módulos
//        das diferenças de expoente em relação à referência; persistindo o empate,
//        menor vetor de expoentes em ordem lexicográfica;
//  - storage_bits() = 2 * 2^e0 + soma_{i=1..7}(2^ei * (3 + W[i] + 1)), sem histórico.

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "predictor.h"

namespace
{
constexpr int NHIST = 7;
constexpr int NTABLES = NHIST + 1; // T0 (base) + T1..T7 (tagged)
constexpr int MIN_HIST = 5;
constexpr int MAX_HIST = 130;
constexpr int PATH_HIST_BITS = 16;
constexpr uint32_t PATH_HIST_MASK = (1u << PATH_HIST_BITS) - 1u;
constexpr int GHIST_BUF_SIZE = 512; // potência de 2 > MAX_HIST
constexpr int GHIST_BUF_MASK = GHIST_BUF_SIZE - 1;
constexpr uint32_t U_RESET_PERIOD = 1u << 18; // 262.144 desvios condicionais (alterna bancos pares/ímpares)

// Configuração-base (k = 0) de Seznec & Michaud (2006): T0 com 2^13 entradas, T1..T7 com 2^9 entradas.
constexpr std::array<int, NTABLES> BASE_EXPS = {13, 9, 9, 9, 9, 9, 9, 9};
// Larguras de tag por tabela (índice 0 não usado pelo preditor base).
constexpr std::array<int, NTABLES> TAG_WIDTHS = {0, 9, 9, 10, 10, 11, 11, 12};

constexpr uint64_t entry_width_bits(int bank)
{
  return (bank == 0) ? 2u : static_cast<uint64_t>(3 + TAG_WIDTHS[bank] + 1);
}

uint64_t total_bits_for(const std::array<int, NTABLES>& exps)
{
  uint64_t total = 0;
  for (int i = 0; i < NTABLES; ++i)
    total += entry_width_bits(i) << exps[i];
  return total;
}

std::array<int, NTABLES> compute_history_lengths()
{
  std::array<int, NTABLES> L{};
  L[0] = 0;
  const double alpha = std::pow(static_cast<double>(MAX_HIST) / static_cast<double>(MIN_HIST), 1.0 / (NHIST - 1));
  for (int i = 1; i <= NHIST; ++i)
    L[i] = static_cast<int>(std::floor(std::pow(alpha, i - 1) * MIN_HIST + 0.5));
  return L;
}

std::array<int, NTABLES> select_exponents(uint64_t budget_bits)
{
  // Encontra o maior inteiro k (possivelmente negativo) tal que todos os expoentes >= 1 e bits <= budget_bits.
  int k = 20;
  bool found_k = false;
  for (; k >= -20; --k) {
    std::array<int, NTABLES> ref{};
    bool valid = true;
    for (int i = 0; i < NTABLES; ++i) {
      ref[i] = BASE_EXPS[i] + k;
      if (ref[i] < 1 || ref[i] > 30) {
        valid = false;
        break;
      }
    }
    if (valid && total_bits_for(ref) <= budget_bits) {
      found_k = true;
      break;
    }
  }
  if (!found_k)
    throw std::invalid_argument("orcamento pequeno demais para o TAGE");

  std::array<int, NTABLES> ref{};
  for (int i = 0; i < NTABLES; ++i)
    ref[i] = BASE_EXPS[i] + k;

  // Busca exaustiva em {-1, 0, +1}^NTABLES (3^8 = 6561 combinações).
  std::array<int, NTABLES> best_exps = ref;
  uint64_t best_bits = total_bits_for(ref);
  int best_l1 = 0;

  std::array<int, NTABLES> cur{};
  constexpr int TOTAL_COMBOS = 6561; // 3^8
  for (int mask = 0; mask < TOTAL_COMBOS; ++mask) {
    int tmp = mask;
    int l1 = 0;
    bool valid = true;
    for (int i = 0; i < NTABLES; ++i) {
      const int d = (tmp % 3) - 1;
      tmp /= 3;
      cur[i] = ref[i] + d;
      if (cur[i] < 1 || cur[i] > 30) {
        valid = false;
        break;
      }
      l1 += (d < 0) ? -d : d;
    }
    if (!valid)
      continue;

    const uint64_t b = total_bits_for(cur);
    if (b > budget_bits)
      continue;

    bool better = false;
    if (b > best_bits) {
      better = true;
    } else if (b == best_bits) {
      if (l1 < best_l1) {
        better = true;
      } else if (l1 == best_l1 && cur < best_exps) {
        better = true;
      }
    }
    if (better) {
      best_bits = b;
      best_l1 = l1;
      best_exps = cur;
    }
  }

  return best_exps;
}

// Histórico dobrado circular (Seznec, CBP-2 / JILP 2006).
struct FoldedHistory {
  uint32_t comp = 0;
  int clen = 0;
  int olen = 0;
  int outpoint = 0;

  void init(int original_length, int compressed_length)
  {
    comp = 0;
    olen = original_length;
    clen = compressed_length;
    outpoint = olen % clen;
  }

  void update(uint8_t new_bit, uint8_t old_bit)
  {
    comp = (comp << 1) | static_cast<uint32_t>(new_bit & 1u);
    comp ^= (static_cast<uint32_t>(old_bit & 1u) << outpoint);
    comp ^= (comp >> clen);
    comp &= (1u << clen) - 1u;
  }
};

struct TaggedEntry {
  int8_t ctr = 0;   // contador saturado assinalado de 3 bits: -4..+3
  uint16_t tag = 0; // tag parcial de TAG_WIDTHS[i] bits
  uint8_t u = 0;    // bit de utilidade: 0 ou 1
};

class Tage final : public tp::DirPredictor
{
  std::array<int, NTABLES> exps;
  std::array<int, NTABLES> hist_len;
  uint64_t bits_total = 0;

  // Preditor base T0: contadores saturados de 2 bits (0..3), iniciam em 1 (fracamente não tomado).
  uint32_t base_mask = 0;
  std::vector<uint8_t> base_table;

  // Tabelas com tags parciais T1..T7.
  std::array<std::vector<TaggedEntry>, NTABLES> gtable;

  // Histórico global (buffer circular) e históricos dobrados para índice e duas hashes de tag.
  std::array<uint8_t, GHIST_BUF_SIZE> ghist{};
  int pt_ghist = 0;
  uint32_t phist = 0;
  std::array<FoldedHistory, NTABLES> ch_i0;
  std::array<FoldedHistory, NTABLES> ch_i1;
  std::array<FoldedHistory, NTABLES> ch_t0;
  std::array<FoldedHistory, NTABLES> ch_t1;

  // Controle de uso da predição alternativa em entradas recém-alocadas/fracas (-8..+7).
  int8_t use_alt_on_na = 0;

  // Reset periódico dos bits de utilidade e PRNG determinístico para desempate de alocação.
  uint32_t tick = 0;
  bool reset_odd_phase = false;
  uint32_t rng_state = 0x9e3779b9u;

  // Estado guardado entre predict() e update() (garantido pareado por predictor.h).
  uint32_t last_b_idx = 0;
  std::array<uint32_t, NTABLES> last_gi{};
  std::array<uint16_t, NTABLES> last_gt{};
  int last_provider = 0;
  int last_altbank = 0;
  bool last_provider_pred = false;
  bool last_alt_pred = false;
  bool last_pred = false;
  bool last_weak_provider = false;

  uint32_t next_rand()
  {
    // xorshift32 determinístico (sem estado global).
    uint32_t x = rng_state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    rng_state = x;
    return x;
  }

  static uint32_t path_bit(uint64_t ip)
  {
    // Combina bits 0 e 2 do PC para manter entropia em x86 (comprimento variável)
    // e também em traços com instruções alinhadas a 4 bytes.
    return static_cast<uint32_t>(((ip >> 2) ^ ip) & 1u);
  }

  uint32_t bindex(uint64_t ip) const
  {
    return static_cast<uint32_t>((ip ^ (ip >> exps[0])) & base_mask);
  }

  // Função de mistura do histórico de caminho F(A, size, bank) de Seznec (2006).
  uint32_t path_mix(uint32_t A, int size, int bank) const
  {
    const int logg = exps[bank];
    const uint32_t mask = (1u << logg) - 1u;
    A &= (1u << size) - 1u;
    uint32_t A1 = A & mask;
    uint32_t A2 = (A >> logg) & mask;
    if (size > 2 * logg)
      A2 ^= (A >> (2 * logg)) & mask;
    const int rot = bank % logg;
    if (rot != 0) {
      A2 = ((A2 << rot) & mask) | (A2 >> (logg - rot));
      A = A1 ^ A2;
      A = ((A << rot) & mask) | (A >> (logg - rot));
    } else {
      A = A1 ^ A2;
    }
    return A & mask;
  }

  uint32_t gindex(uint64_t ip, int bank) const
  {
    const uint32_t pc = static_cast<uint32_t>(ip ^ (ip >> 32));
    const int logg = exps[bank];
    const int m = std::min(hist_len[bank], PATH_HIST_BITS);
    const uint32_t mix = (ch_i1[bank].clen > logg) ? (ch_i1[bank].comp >> 1) : (ch_i1[bank].comp << 1);
    const uint32_t idx =
        pc ^ (pc >> (std::abs(logg - bank) + 1)) ^ ch_i0[bank].comp ^ mix ^ path_mix(phist, m, bank);
    return idx & ((1u << logg) - 1u);
  }

  uint16_t gtag(uint64_t ip, int bank) const
  {
    const uint32_t pc = static_cast<uint32_t>(ip ^ (ip >> 32));
    const uint32_t tag = pc ^ ch_t0[bank].comp ^ (ch_t1[bank].comp << 1);
    return static_cast<uint16_t>(tag & ((1u << TAG_WIDTHS[bank]) - 1u));
  }

  static void update_ctr3(int8_t& ctr, bool taken)
  {
    if (taken) {
      if (ctr < 3)
        ++ctr;
    } else {
      if (ctr > -4)
        --ctr;
    }
  }

  void update_base(uint32_t idx, bool taken)
  {
    auto& c = base_table[idx];
    if (taken) {
      if (c < 3)
        ++c;
    } else {
      if (c > 0)
        --c;
    }
  }

  void push_global_history(bool taken)
  {
    const uint8_t new_bit = taken ? 1u : 0u;
    pt_ghist = (pt_ghist - 1) & GHIST_BUF_MASK;
    ghist[pt_ghist] = new_bit;
    for (int i = 1; i <= NHIST; ++i) {
      const uint8_t old_bit = ghist[(pt_ghist + hist_len[i]) & GHIST_BUF_MASK];
      ch_i0[i].update(new_bit, old_bit);
      if (ch_i1[i].clen > 0)
        ch_i1[i].update(new_bit, old_bit);
      ch_t0[i].update(new_bit, old_bit);
      ch_t1[i].update(new_bit, old_bit);
    }
  }

  void push_path_history(uint64_t ip)
  {
    phist = ((phist << 1) | path_bit(ip)) & PATH_HIST_MASK;
  }

  void maybe_reset_useful()
  {
    ++tick;
    if (tick >= U_RESET_PERIOD) {
      tick = 0;
      // Limpa alternadamente tabelas ímpares e pares para suavizar o impacto do reset com u de 1 bit.
      const int parity = reset_odd_phase ? 1 : 0;
      reset_odd_phase = !reset_odd_phase;
      for (int i = 1; i <= NHIST; ++i) {
        if ((i & 1) == parity) {
          for (auto& e : gtable[i])
            e.u = 0;
        }
      }
    }
  }

public:
  explicit Tage(const std::array<int, NTABLES>& chosen_exps)
      : exps(chosen_exps), hist_len(compute_history_lengths()), bits_total(total_bits_for(chosen_exps)),
        base_mask((1u << chosen_exps[0]) - 1u), base_table(std::size_t{1} << chosen_exps[0], 1)
  {
    for (int i = 1; i <= NHIST; ++i) {
      gtable[i].resize(std::size_t{1} << exps[i]);
      ch_i0[i].init(hist_len[i], exps[i]);
      // Segundo dobramento de índice coprimo a exps[i] e descorrelacionado do par de tag (W, W-1),
      // evitando colapso de hash em laços periódicos e aliasing índice/tag quando exps[i] == W ou W-1.
      const int c2 = (exps[i] + 1 != TAG_WIDTHS[i]) ? (exps[i] + 1) : (exps[i] - 1);
      if (c2 >= 1)
        ch_i1[i].init(hist_len[i], c2);
      ch_t0[i].init(hist_len[i], TAG_WIDTHS[i]);
      ch_t1[i].init(hist_len[i], TAG_WIDTHS[i] - 1);
    }
  }

  bool predict(uint64_t ip) override
  {
    last_b_idx = bindex(ip);
    const bool base_pred = base_table[last_b_idx] >= 2;

    for (int i = 1; i <= NHIST; ++i) {
      last_gi[i] = gindex(ip, i);
      last_gt[i] = gtag(ip, i);
    }

    last_provider = 0;
    last_altbank = 0;
    for (int i = NHIST; i >= 1; --i) {
      if (gtable[i][last_gi[i]].tag == last_gt[i]) {
        if (last_provider == 0) {
          last_provider = i;
        } else {
          last_altbank = i;
          break;
        }
      }
    }

    if (last_provider == 0) {
      last_provider_pred = base_pred;
      last_alt_pred = base_pred;
      last_weak_provider = false;
      last_pred = base_pred;
    } else {
      const auto& pe = gtable[last_provider][last_gi[last_provider]];
      last_provider_pred = (pe.ctr >= 0);
      last_alt_pred = (last_altbank > 0) ? (gtable[last_altbank][last_gi[last_altbank]].ctr >= 0) : base_pred;
      last_weak_provider = (pe.ctr == 0 || pe.ctr == -1);
      if (use_alt_on_na >= 0 && last_weak_provider)
        last_pred = last_alt_pred;
      else
        last_pred = last_provider_pred;
    }

    return last_pred;
  }

  void update(uint64_t ip, bool taken) override
  {
    bool alloc = (last_pred != taken) && (last_provider < NHIST);

    // Atualiza use_alt_on_na para provedores recém-alocados/fracos e evita alocação redundante.
    if (last_provider > 0 && last_weak_provider) {
      if (last_provider_pred == taken)
        alloc = false;
      if (last_provider_pred != last_alt_pred) {
        if (last_alt_pred == taken) {
          if (use_alt_on_na < 7)
            ++use_alt_on_na;
        } else {
          if (use_alt_on_na > -8)
            --use_alt_on_na;
        }
      }
    }

    // Política de alocação original do TAGE em caso de erro de predição.
    if (alloc) {
      std::array<int, NHIST> free_banks{};
      int nfree = 0;
      for (int i = last_provider + 1; i <= NHIST; ++i) {
        if (gtable[i][last_gi[i]].u == 0)
          free_banks[nfree++] = i;
      }

      if (nfree == 0) {
        // Nenhuma tabela mais longa disponível: decrementa utilidade de todas as candidatas.
        for (int i = last_provider + 1; i <= NHIST; ++i)
          gtable[i][last_gi[i]].u = 0;
      } else {
        // Prioriza a tabela livre mais próxima (probabilidade 2/3) vs a segunda livre (1/3).
        int chosen = free_banks[0];
        if (nfree >= 2 && (next_rand() % 3u) == 0u)
          chosen = free_banks[1];

        auto& ne = gtable[chosen][last_gi[chosen]];
        ne.tag = last_gt[chosen];
        ne.ctr = taken ? 0 : -1;
        ne.u = 0;
      }
    }

    // Atualiza contador do provedor (e do alternativo se o provedor tiver u == 0).
    if (last_provider > 0) {
      auto& pe = gtable[last_provider][last_gi[last_provider]];
      update_ctr3(pe.ctr, taken);
      if (pe.u == 0) {
        if (last_altbank > 0)
          update_ctr3(gtable[last_altbank][last_gi[last_altbank]].ctr, taken);
        else
          update_base(last_b_idx, taken);
      }

      // Atualiza bit de utilidade quando provedor e alternativo discordam.
      if (last_provider_pred != last_alt_pred)
        pe.u = (last_provider_pred == taken) ? 1u : 0u;
    } else {
      update_base(last_b_idx, taken);
    }

    maybe_reset_useful();
    push_global_history(taken);
    push_path_history(ip);
  }

  void track_other(uint64_t ip, uint64_t /*target*/, uint8_t /*branch_type*/) override
  {
    push_path_history(ip);
  }

  uint64_t storage_bits() const override { return bits_total; }

  std::string config() const override
  {
    std::ostringstream os;
    os << "tage N=" << NHIST << " L=" << MIN_HIST << ".." << MAX_HIST << " exp=";
    for (int i = 0; i < NTABLES; ++i) {
      if (i > 0)
        os << ',';
      os << exps[i];
    }
    return os.str();
  }
};
} // namespace

std::unique_ptr<tp::DirPredictor> tp::make_tage(uint64_t budget_bits)
{
  const auto exps = select_exponents(budget_bits);
  return std::make_unique<Tage>(exps);
}
