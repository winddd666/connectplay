// Independent DFPN ordering with certified potential, bounded pairing leaves,
// and reproducible tie-order portfolios. This is a successor experiment;
// the accepted 64-bit compact backend remains frozen.
//
// The input protocol accepts decimal masks through 128 bits. The certificate
// uses the pairing128 format and is independently replayed with Python ints.

// A state contains the inclusion-minimal live target remainders and the
// EXACT number of unoccupied cells. Active vertices are relabelled densely.
// Empty cells outside their union remain legal, mutually equivalent passes.
// On an even board, parity of empty_count determines the player to move.
#include <algorithm>
#include <bit>
#include <charconv>
#include <cstdint>
#include <cstdlib>
#include <deque>
#include "residual_pairing128.hpp"
#include <iostream>
#include <limits>
#include <new>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

using Mask = unsigned __int128;
using Weight = unsigned __int128;

static unsigned mask_popcount(Mask value) {
  return static_cast<unsigned>(
      std::popcount(static_cast<std::uint64_t>(value)) +
      std::popcount(static_cast<std::uint64_t>(value >> 64)));
}

static unsigned mask_countr_zero(Mask value) {
  const auto low = static_cast<std::uint64_t>(value);
  return low ? static_cast<unsigned>(std::countr_zero(low))
             : 64u + static_cast<unsigned>(
                         std::countr_zero(static_cast<std::uint64_t>(value >> 64)));
}

static unsigned mask_bit_width(Mask value) {
  const auto high = static_cast<std::uint64_t>(value >> 64);
  return high ? 64u + static_cast<unsigned>(std::bit_width(high))
              : static_cast<unsigned>(
                    std::bit_width(static_cast<std::uint64_t>(value)));
}

static bool mask_has_single_bit(Mask value) {
  return value && !(value & (value - 1));
}

static std::string decimal(Mask value) {
  if (!value) return "0";
  std::string result;
  while (value) {
    result.push_back(static_cast<char>('0' + value % 10));
    value /= 10;
  }
  std::reverse(result.begin(), result.end());
  return result;
}

static bool parse_mask(std::string_view token, Mask& result) {
  if (token.empty()) return false;
  constexpr Mask maximum = ~Mask{0};
  Mask value = 0;
  for (char byte : token) {
    if (byte < '0' || byte > '9') return false;
    const unsigned digit = static_cast<unsigned>(byte - '0');
    if (value > (maximum - digit) / 10) return false;
    value = value * 10 + digit;
  }
  result = value;
  return true;
}

struct Limit { const char* reason = "state_limit"; };
// Proof means a Breaker defense; disproof means a Maker attack.
// Infinite or nonzero numbers never certify a result by themselves.
constexpr std::uint64_t PN_INF = std::uint64_t{1} << 60;
struct ProofNumbers {
  std::uint64_t proof = 1;
  std::uint64_t disproof = 1;
  Mask move = 0;
};
struct ResidualChoice { unsigned empty_count; std::vector<Mask> edges; int move; };
struct PairingLeaf { unsigned empty_count; std::vector<Mask> edges, pairs; };

struct State {
  std::vector<Mask> edges;
  unsigned empty_count;
  bool operator==(const State&) const = default;
};

struct StateHash {
  std::size_t operator()(const State& state) const {
    // Hash collisions are resolved by State::operator==, never by trusting
    // the hash value as the identity of the game.
    std::size_t hash = 0x9e3779b97f4a7c15ULL ^ state.empty_count;
    for (Mask edge : state.edges) {
      for (std::uint64_t word : {
               static_cast<std::uint64_t>(edge),
               static_cast<std::uint64_t>(edge >> 64)}) {
        hash ^= word + 0x9e3779b97f4a7c15ULL + (hash << 6) + (hash >> 2);
      }
    }
    return hash;
  }
};

// The search never iterates over its transposition table, so a node-based
// unordered_map buys no semantic property.  Store edge lists once in a stable
// chunked arena and address compact entries through an open-addressed index.
// This changes representation only: equality still compares every edge after
// the hash and the DFPN visitation order is unchanged.
class CompactMemo {
 public:
  CompactMemo() : slots_(1024, 0) {}

  ProofNumbers* find(const State& state) {
    const std::size_t hash = StateHash{}(state);
    std::size_t slot = hash & (slots_.size() - 1);
    while (slots_[slot]) {
      Entry& entry = entries_[slots_[slot] - 1];
      if (same(entry, state, hash)) return &entry.value;
      slot = (slot + 1) & (slots_.size() - 1);
    }
    return nullptr;
  }

  ProofNumbers& insert(const State& state, const ProofNumbers& value) {
    if (entries_.size() >= std::numeric_limits<std::uint32_t>::max())
      throw std::bad_alloc{};
    if ((entries_.size() + 1) * 10 >= slots_.size() * 7)
      rehash(slots_.size() * 2);
    const std::size_t hash = StateHash{}(state);
    std::size_t slot = hash & (slots_.size() - 1);
    while (slots_[slot]) {
      Entry& entry = entries_[slots_[slot] - 1];
      if (same(entry, state, hash)) return entry.value;
      slot = (slot + 1) & (slots_.size() - 1);
    }
    Mask active = 0;
    for (Mask edge : state.edges) active |= edge;
    const unsigned bytes_per_edge = state.edges.empty()
                                        ? 0
                                        : std::max(
                                              1u,
                                              (static_cast<unsigned>(
                                                   mask_bit_width(active)) +
                                               7) /
                                                  8);
    const std::size_t offset = arena_.size();
    for (Mask edge : state.edges)
      for (unsigned byte = 0; byte < bytes_per_edge; ++byte)
        arena_.push_back(static_cast<unsigned char>(edge >> (8 * byte)));
    entries_.push_back(
        {hash, offset, static_cast<std::uint32_t>(state.edges.size()),
         static_cast<unsigned char>(state.empty_count),
         static_cast<unsigned char>(bytes_per_edge), value});
    slots_[slot] = static_cast<std::uint32_t>(entries_.size());
    return entries_.back().value;
  }

  ProofNumbers& at(const State& state) {
    if (ProofNumbers* value = find(state)) return *value;
    throw std::out_of_range("compact memo state is absent");
  }

 private:
  struct Entry {
    std::size_t hash;
    std::size_t offset;
    std::uint32_t length;
    unsigned char empty_count;
    unsigned char bytes_per_edge;
    ProofNumbers value;
  };

  bool same(const Entry& entry, const State& state, std::size_t hash) const {
    if (entry.hash != hash || entry.empty_count != state.empty_count ||
        entry.length != state.edges.size())
      return false;
    for (std::size_t index = 0; index < entry.length; ++index) {
      Mask edge = 0;
      for (unsigned byte = 0; byte < entry.bytes_per_edge; ++byte)
        edge |= Mask{arena_[entry.offset + index * entry.bytes_per_edge + byte]}
                << (8 * byte);
      if (edge != state.edges[index]) return false;
    }
    return true;
  }

  void rehash(std::size_t size) {
    std::vector<std::uint32_t> replacement(size, 0);
    for (std::size_t index = 0; index < entries_.size(); ++index) {
      std::size_t slot = entries_[index].hash & (size - 1);
      while (replacement[slot]) slot = (slot + 1) & (size - 1);
      replacement[slot] = static_cast<std::uint32_t>(index + 1);
    }
    slots_.swap(replacement);
  }

  std::deque<unsigned char> arena_;
  std::deque<Entry> entries_;
  std::vector<std::uint32_t> slots_;
};

class Game {
 public:
  Game(int size, std::uint64_t budget, std::vector<Mask> targets,
       std::uint64_t pairing_budget, std::uint64_t order_seed)
      : size_(size), budget_(budget), targets_(std::move(targets)),
        pairing_budget_(pairing_budget), order_seed_(order_seed) {}

  bool safe() {
    State state{targets_, static_cast<unsigned>(size_)};
    normalize(state);
    return safe_state(state);
  }

  void residual_certificate(bool defender) {
    State state{targets_, static_cast<unsigned>(size_)};
    normalize(state);
    collect_residual(state, defender);
  }
  std::uint64_t visited = 0;
  std::uint64_t hits = 0;
  std::uint64_t passes = 0;
  std::uint64_t twin_moves = 0;
  std::uint64_t certificate_states = 0;
  std::uint64_t potential_leaves = 0;
  std::uint64_t dfpn_calls = 0;
  std::uint64_t dfpn_updates = 0;
  std::uint64_t threshold_returns = 0;
  unsigned max_depth = 0;
  std::vector<ResidualChoice> residual_choices;
  std::vector<PairingLeaf> residual_pairing_leaves;
  std::uint64_t pairing_attempts = 0, pairing_nodes = 0, pairing_leaves = 0;
  std::uint64_t pairing_certificate_nodes = 0;

 private:
  static Mask first(Mask bits) { return bits & (~bits + 1); }

  static void normalize(State& state, std::vector<Mask>* original_vertices = nullptr) {
    // If A is a subset of B, completing B already completes A. Superset
    // objectives can therefore be discarded at every position.
    std::sort(state.edges.begin(), state.edges.end(), [](Mask a, Mask b) {
      const int ac = mask_popcount(a), bc = mask_popcount(b);
      return ac != bc ? ac < bc : a < b;
    });
    std::size_t retained = 0;
    Mask active = 0;
    for (Mask edge : state.edges) {
      bool redundant = false;
      for (std::size_t i = 0; i < retained; ++i) {
        if ((state.edges[i] & edge) == state.edges[i]) {
          redundant = true;
          break;
        }
      }
      if (!redundant) {
        state.edges[retained++] = edge;
        active |= edge;
      }
    }
    state.edges.resize(retained);

    // Removing a vertex from the hypergraph does not consume a cell. In
    // particular, empty_count is deliberately unchanged by this relabelling.
    Mask translate[128] = {};
    unsigned next = 0;
    for (Mask bits = active; bits; bits &= bits - 1) {
      if (original_vertices) original_vertices->push_back(first(bits));
      translate[mask_countr_zero(bits)] = Mask{1} << next++;
    }
    for (Mask& edge : state.edges) {
      Mask dense = 0;
      for (Mask bits = edge; bits; bits &= bits - 1)
        dense |= translate[mask_countr_zero(bits)];
      edge = dense;
    }
    std::sort(state.edges.begin(), state.edges.end());
  }

  bool safe_state(const State& state) {
    dfpn(state, PN_INF, PN_INF, 0);
    const auto& value = memo_.at(state);
    if (value.proof == 0) return true;
    if (value.disproof == 0) return false;
    throw Limit{"proof_number_saturation"};
  }

  static State next_state(const State& state, Mask bit, bool black_turn) {
    State next{{}, state.empty_count - 1};
    next.edges.reserve(state.edges.size());
    for (Mask edge : state.edges) {
      if (black_turn) next.edges.push_back(edge & ~bit);
      else if (!(edge & bit)) next.edges.push_back(edge);
    }
    normalize(next);
    return next;
  }

  static bool potential_safe(const State& state) {
    if (state.edges.empty()) return true;
    if (state.edges.front() == 0) return false;
    unsigned max_length = 0;
    for (Mask edge : state.edges)
      max_length = std::max(max_length, static_cast<unsigned>(mask_popcount(edge)));
    if (max_length >= 127) return false;
    const Weight threshold = Weight{1} << max_length;
    Weight total = 0, incidence[128] = {};
    for (Mask edge : state.edges) {
      const Weight weight = Weight{1} << (max_length - mask_popcount(edge));
      total += weight;
      if (total >= threshold) return false;
      if (state.empty_count % 2 == 0)
        for (Mask bits = edge; bits; bits &= bits - 1)
          incidence[mask_countr_zero(bits)] += weight;
    }
    if (state.empty_count % 2 == 0) {
      Weight maximum = 0;
      for (Weight value : incidence) maximum = std::max(maximum, value);
      total += maximum;
    }
    return total < threshold;
  }

  bool pairing_safe(const State& state, std::vector<Mask>& pairs, bool certificate = false) {
    if (!pairing_budget_ || state.edges.size() > 24) return false;
    std::uint64_t nodes = 0;
    const bool value = residual_pairing128::find(state.edges, pairing_budget_, pairs, nodes);
    if (certificate) pairing_certificate_nodes += nodes;
    else { ++pairing_attempts; pairing_nodes += nodes; pairing_leaves += value; }
    return value;
  }

  static std::uint64_t add(std::uint64_t first_value, std::uint64_t second) {
    return first_value >= PN_INF - second ? PN_INF : first_value + second;
  }

  ProofNumbers& lookup(const State& state) {
    if (ProofNumbers* found = memo_.find(state)) {
      ++hits;
      return *found;
    }
    if (++visited > budget_) throw Limit{};
    ProofNumbers value;
    if (state.edges.empty()) value = {0, PN_INF, 0};
    else if (state.edges.front() == 0) value = {PN_INF, 0, 0};
    else {
      Mask active = 0, threats = 0;
      for (Mask edge : state.edges) {
        active |= edge;
        if (mask_has_single_bit(edge)) threats |= edge;
      }
      if (!state.empty_count || static_cast<unsigned>(mask_popcount(active)) > state.empty_count)
        throw std::logic_error("invalid DFPN residual cell count");
      if (potential_safe(state)) {
        value = {0, PN_INF, 0};
        ++potential_leaves;
      } else if (state.empty_count % 2 == 0 && threats) {
        value = {PN_INF, 0, first(threats)};
      } else if (state.empty_count % 2 && threats && !mask_has_single_bit(threats)) {
        value = {PN_INF, 0, 0};
      } else if (!threats) {
        std::vector<Mask> pairs;
        if (pairing_safe(state, pairs)) value = {0, PN_INF, 0};
      }
    }
    return memo_.insert(state, value);
  }

  struct Child { Mask move; State state; };

  std::vector<Child> children(const State& state) {
    Mask active = 0, threats = 0;
    for (Mask edge : state.edges) {
      active |= edge;
      if (mask_has_single_bit(edge)) threats |= edge;
    }
    if (state.empty_count % 2 && mask_has_single_bit(threats))
      return {{threats, next_state(state, threats, false)}};
    std::vector<std::pair<std::uint64_t, Mask>> moves;
    for (Mask available = active; available; available &= available - 1) {
      const Mask bit = first(available);
      bool twin = false;
      for (const auto& [score, previous] : moves) {
        (void)score;
        bool equal = true;
        for (Mask edge : state.edges) {
          if (static_cast<bool>(edge & bit) != static_cast<bool>(edge & previous)) {
            equal = false;
            break;
          }
        }
        if (equal) { twin = true; break; }
      }
      if (twin) { ++twin_moves; continue; }
      std::uint64_t score = 0;
      for (Mask edge : state.edges)
        if (edge & bit)
          score += std::uint64_t{1}
                   << (3 * (7 - std::min(7u, mask_popcount(edge))));
      moves.emplace_back(score, bit);
    }
    std::sort(moves.begin(), moves.end(), [this](const auto& a, const auto& b) {
      if (a.first != b.first) return a.first > b.first;
      if (!order_seed_) return a.second < b.second;
      return tie_key(a.second) < tie_key(b.second);
    });
    if (state.empty_count > static_cast<unsigned>(mask_popcount(active))) {
      ++passes;
      moves.emplace_back(0, 0);
    }
    std::vector<Child> result;
    result.reserve(moves.size());
    for (const auto& [score, move] : moves) {
      (void)score;
      result.push_back({move, next_state(state, move, state.empty_count % 2 == 0)});
    }
    return result;
  }

  std::uint64_t tie_key(Mask move) const {
    // SplitMix64 supplies a deterministic permutation of equal-score moves.
    // It changes only which exact child DFPN visits first. Every zero proof or
    // disproof number still comes from the same independently replayed leaves.
    std::uint64_t value = order_seed_ + mask_countr_zero(move)
                          + 0x9e3779b97f4a7c15ULL;
    value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9ULL;
    value = (value ^ (value >> 27)) * 0x94d049bb133111ebULL;
    return value ^ (value >> 31);
  }

  void update(const State& state, const std::vector<Child>& children, ProofNumbers& value) {
    ++dfpn_updates;
    const bool and_node = state.empty_count % 2 == 0;
    value.proof = and_node ? 0 : PN_INF;
    value.disproof = and_node ? PN_INF : 0;
    value.move = 0;
    for (const auto& child : children) {
      const auto& numbers = lookup(child.state);
      if (and_node) {
        value.proof = add(value.proof, numbers.proof);
        if (numbers.disproof < value.disproof) {
          value.disproof = numbers.disproof;
          value.move = child.move;
        }
      } else {
        value.disproof = add(value.disproof, numbers.disproof);
        if (numbers.proof < value.proof) {
          value.proof = numbers.proof;
          value.move = child.move;
        }
      }
    }
    if (children.empty() || (value.proof == 0 && value.disproof == 0))
      throw std::logic_error("invalid DFPN AND/OR recurrence");
  }

  void dfpn(const State& state, std::uint64_t proof_threshold,
            std::uint64_t disproof_threshold, unsigned depth) {
    ++dfpn_calls;
    max_depth = std::max(max_depth, depth);
    auto& value = lookup(state);
    if (!value.proof || !value.disproof) return;
    const bool and_node = state.empty_count % 2 == 0;
    const auto branches = children(state);
    update(state, branches, value);
    while (value.proof < proof_threshold && value.disproof < disproof_threshold) {
      std::size_t selected = 0;
      std::uint64_t smallest = PN_INF, second = PN_INF;
      for (std::size_t index = 0; index < branches.size(); ++index) {
        const auto& child = lookup(branches[index].state);
        const auto number = and_node ? child.disproof : child.proof;
        if (number < smallest) {
          second = smallest;
          smallest = number;
          selected = index;
        } else if (number < second) second = number;
      }
      const auto previous = lookup(branches[selected].state);
      std::uint64_t child_proof, child_disproof;
      if (and_node) {
        child_proof = add(proof_threshold - value.proof, previous.proof);
        child_disproof = std::min(disproof_threshold, add(second, 1));
      } else {
        child_proof = std::min(proof_threshold, add(second, 1));
        child_disproof = add(disproof_threshold - value.disproof, previous.disproof);
      }
      dfpn(branches[selected].state, child_proof, child_disproof, depth + 1);
      update(state, branches, value);
    }
    if (value.proof && value.disproof) ++threshold_returns;
  }

  void collect_residual(const State& state, bool defender) {
    if (!residual_seen_.insert(state).second) return;
    if (++certificate_states > budget_) throw Limit{"certificate_state_limit"};
    if (state.edges.empty()) {
      if (!defender) throw std::logic_error("failed residual attack leaf");
      return;
    }
    if (state.edges.front() == 0) {
      if (defender) throw std::logic_error("unsafe residual defense leaf");
      return;
    }
    if (potential_safe(state)) {
      if (!defender) throw std::logic_error("attack reached certified potential defense");
      return;
    }
    std::vector<Mask> pairs;
    if (pairing_safe(state, pairs, true)) {
      if (!defender) throw std::logic_error("attack reached a certified pairing defense");
      residual_pairing_leaves.push_back({state.empty_count, state.edges, std::move(pairs)});
      return;
    }
    const bool black_turn = state.empty_count % 2 == 0;
    if (black_turn != defender) {
      if (safe_state(state) != defender)
        throw std::logic_error("missing residual optimal choice");
      const Mask move = memo_.at(state).move;
      residual_choices.push_back({state.empty_count, state.edges,
                                  move ? static_cast<int>(mask_countr_zero(move)) : -1});
      collect_residual(next_state(state, move, black_turn), defender);
    } else {
      Mask active = 0;
      for (Mask edge : state.edges) active |= edge;
      for (Mask moves = active; moves; moves &= moves - 1)
        collect_residual(next_state(state, first(moves), black_turn), defender);
      if (state.empty_count > static_cast<unsigned>(mask_popcount(active)))
        collect_residual(next_state(state, 0, black_turn), defender);
    }
  }

  int size_;
  std::uint64_t budget_;
  std::vector<Mask> targets_;
  std::uint64_t pairing_budget_;
  std::uint64_t order_seed_;
  CompactMemo memo_;
  std::unordered_set<State, StateHash> residual_seen_;
};

int main() {
  std::uint64_t pairing_budget = 128;
  if (const char* setting = std::getenv("CONNECTPLAY_PAIRING_NODES")) {
    const std::string value(setting);
    const auto parsed = std::from_chars(value.data(), value.data() + value.size(), pairing_budget);
    if (parsed.ec != std::errc{} || parsed.ptr != value.data() + value.size()
        || pairing_budget > 100000) return 2;
  }
  std::uint64_t order_seed = 0;
  if (const char* setting = std::getenv("CONNECTPLAY_ORDER_SEED")) {
    const std::string value(setting);
    const auto parsed = std::from_chars(value.data(), value.data() + value.size(), order_seed);
    if (parsed.ec != std::errc{} || parsed.ptr != value.data() + value.size()) return 2;
  }
  int size, certificate_flag, count;
  std::uint64_t budget;
  while (std::cin >> size >> budget >> certificate_flag >> count) {
    if (size < 2 || size > 128 || size % 2 || count < 0 || count > 10000 ||
        (certificate_flag != 0 && certificate_flag != 2)) return 2;
    std::vector<Mask> targets(count);
    const Mask full = size == 128 ? ~Mask{0} : (Mask{1} << size) - 1;
    for (auto& target : targets) {
      std::string token;
      if (!(std::cin >> token)) return 2;
      Mask raw = 0;
      if (!parse_mask(token, raw) || !raw || raw > full) return 2;
      target = static_cast<Mask>(raw);
    }
    Game game(size, budget, std::move(targets), pairing_budget, order_seed);
    try {
      const bool value = game.safe();
      if (certificate_flag == 2) game.residual_certificate(value);
      std::cout << "{\"status\":\"" << (value ? "safe" : "unsafe")
                << "\",\"visited\":" << game.visited << ",\"choices\":[";
      bool comma = false;
      std::cout << ']';
      if (certificate_flag == 2) {
        std::cout << ",\"certificate_format\":\"residual-hypergraph-pairing128-v1\",\"residual_choices\":[";
        comma = false;
        for (const auto& row : game.residual_choices) {
          if (comma) std::cout << ',';
          comma = true;
          std::cout << '[' << row.empty_count << ",[";
          bool edge_comma = false;
          for (Mask edge : row.edges) {
            if (edge_comma) std::cout << ',';
            edge_comma = true;
            std::cout << decimal(edge);
          }
          std::cout << "]," << row.move << ']';
        }
        std::cout << ']';
        std::cout << ",\"residual_pairing_leaves\":[";
        comma = false;
        for (const auto& row : game.residual_pairing_leaves) {
          if (comma) std::cout << ',';
          comma = true;
          std::cout << '[' << row.empty_count << ",[";
          bool item_comma = false;
          for (Mask edge : row.edges) {
            if (item_comma) std::cout << ',';
            item_comma = true;
            std::cout << decimal(edge);
          }
          std::cout << "],[";
          item_comma = false;
          for (Mask pair : row.pairs) {
            if (item_comma) std::cout << ',';
            item_comma = true;
            const Mask a = pair & (~pair + 1);
            std::cout << '[' << mask_countr_zero(a) << ',' << mask_countr_zero(pair ^ a) << ']';
          }
          std::cout << "]]";
        }
        std::cout << ']';
      }
    } catch (const Limit& limit) {
      std::cout << "{\"status\":\"unknown\",\"reason\":\"" << limit.reason
                << "\",\"visited\":" << game.visited;
    } catch (const std::bad_alloc&) {
      std::cout << "{\"status\":\"unknown\",\"reason\":\"memory_limit\",\"visited\":" << game.visited;
    }
    std::cout << ",\"memo_hits\":" << game.hits << ",\"pass_branches\":" << game.passes
              << ",\"twin_moves_skipped\":" << game.twin_moves
              << ",\"potential_leaves\":" << game.potential_leaves
              << ",\"pairing_attempts\":" << game.pairing_attempts
              << ",\"pairing_nodes\":" << game.pairing_nodes
              << ",\"pairing_leaves\":" << game.pairing_leaves
              << ",\"pairing_certificate_nodes\":" << game.pairing_certificate_nodes
              << ",\"certificate_states\":" << game.certificate_states
              << ",\"order_seed\":" << order_seed
              << ",\"algorithm\":\"dfpn-pairing128-two-word-v1\",\"dfpn_calls\":" << game.dfpn_calls
              << ",\"dfpn_updates\":" << game.dfpn_updates
              << ",\"threshold_returns\":" << game.threshold_returns
              << ",\"max_depth\":" << game.max_depth << "}\n";
    std::cout.flush();
  }
  return std::cin.eof() ? 0 : 2;
}
