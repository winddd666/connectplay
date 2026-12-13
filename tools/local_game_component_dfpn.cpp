// Independent DFPN with potential, pairing, and bounded small-component leaves.
// Separate experimental protocol: residual-hypergraph-components64-v1.
// The input/output protocol matches local_game.cpp; Python independently
// replays every emitted choice on the original, labelled board.
//
// A state contains the inclusion-minimal live target remainders and the
// EXACT number of unoccupied cells.  Active vertices are relabelled densely.
// Empty cells outside their union remain legal, mutually equivalent passes.
// On an even board, parity of empty_count determines the player to move.
#include <algorithm>
#include <bit>
#include <charconv>
#include <cstdint>
#include <cstdlib>
#include "residual_pairing.hpp"
#include "residual_components.hpp"
#include <iostream>
#include <new>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

using Mask = std::uint64_t;
using Weight = unsigned __int128;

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
struct ComponentLeaf { unsigned empty_count; std::vector<Mask> edges, parts; };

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
      hash ^= edge + 0x9e3779b97f4a7c15ULL + (hash << 6) + (hash >> 2);
    }
    return hash;
  }
};

class Game {
 public:
  Game(int size, std::uint64_t budget, std::vector<Mask> targets, std::uint64_t pairing_budget,
       std::uint64_t component_budget)
      : size_(size), budget_(budget), targets_(std::move(targets)), pairing_budget_(pairing_budget),
        component_detector_(component_budget) {}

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
  std::vector<ComponentLeaf> residual_component_leaves;
  residual_components::Stats component_stats, component_certificate_stats;
  std::uint64_t pairing_attempts = 0, pairing_nodes = 0, pairing_leaves = 0;
  std::uint64_t pairing_certificate_nodes = 0;

 private:
  static Mask first(Mask bits) { return bits & (~bits + 1); }

  static void normalize(State& state, std::vector<Mask>* original_vertices = nullptr) {
    // If A is a subset of B, completing B already completes A.  Superset
    // objectives can therefore be discarded at every position.
    std::sort(state.edges.begin(), state.edges.end(), [](Mask a, Mask b) {
      const int ac = std::popcount(a), bc = std::popcount(b);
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

    // Removing a vertex from the hypergraph does not consume a cell.  In
    // particular, empty_count is deliberately unchanged by this relabelling.
    Mask translate[64] = {};
    unsigned next = 0;
    for (Mask bits = active; bits; bits &= bits - 1) {
      if (original_vertices) original_vertices->push_back(first(bits));
      translate[std::countr_zero(bits)] = Mask{1} << next++;
    }
    for (Mask& edge : state.edges) {
      Mask dense = 0;
      for (Mask bits = edge; bits; bits &= bits - 1)
        dense |= translate[std::countr_zero(bits)];
      edge = dense;
    }
    // Increasing-label compression preserves the order above, but explicitly
    // sorting makes the representation invariant independent of that fact.
    std::sort(state.edges.begin(), state.edges.end());
  }

  bool safe_state(const State& state) {
    dfpn(state, PN_INF, PN_INF, 0);
    const auto& value = memo_.at(state);
    if (value.proof == 0) return true;
    if (value.disproof == 0) return false;
    // This can also happen if finite counters saturate. Saturation is unknown,
    // never a substitute for a zero derived from actual AND/OR children.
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
      max_length = std::max(max_length, static_cast<unsigned>(std::popcount(edge)));
    // Exact dyadic arithmetic; 10,000 edges of length <= 64 fit in 128 bits.
    const Weight threshold = Weight{1} << max_length;
    Weight total = 0, incidence[64] = {};
    for (Mask edge : state.edges) {
      const Weight weight = Weight{1} << (max_length - std::popcount(edge));
      total += weight;
      if (total >= threshold) return false;
      if (state.empty_count % 2 == 0)
        for (Mask bits = edge; bits; bits &= bits - 1)
          incidence[std::countr_zero(bits)] += weight;
    }
    // Breaker next: sum 2^-|edge| < 1. Maker next: require this same
    // inequality after EVERY possible Maker move, including neutral moves.
    if (state.empty_count % 2 == 0) {
      Weight maximum = 0;
      for (Weight value : incidence) maximum = std::max(maximum, value);
      total += maximum;
    }
    return total < threshold;
  }

  bool pairing_safe(const State& state, std::vector<Mask>& pairs, bool certificate = false) {
    // This gate and budget affect only discovery speed, never proof validity.
    if (!pairing_budget_ || state.edges.size() > 24) return false;
    std::uint64_t nodes = 0;
    const bool value = residual_pairing::find(state.edges, pairing_budget_, pairs, nodes);
    if (certificate) pairing_certificate_nodes += nodes;
    else { ++pairing_attempts; pairing_nodes += nodes; pairing_leaves += value; }
    return value;
  }

  bool component_safe(const State& state, std::vector<Mask>& parts, bool certificate = false) {
    return component_detector_.find(state.empty_count, state.edges, parts,
        certificate ? component_certificate_stats : component_stats);
  }

  static std::uint64_t add(std::uint64_t first, std::uint64_t second) {
    return first >= PN_INF - second ? PN_INF : first + second;
  }

  ProofNumbers& lookup(const State& state) {
    const auto found = memo_.find(state);
    if (found != memo_.end()) {
      ++hits;
      return found->second;
    }
    if (++visited > budget_) throw Limit{};
    ProofNumbers value;
    if (state.edges.empty()) value = {0, PN_INF, 0};
    else if (state.edges.front() == 0) value = {PN_INF, 0, 0};
    else {
      Mask active = 0, threats = 0;
      for (Mask edge : state.edges) {
        active |= edge;
        if (std::has_single_bit(edge)) threats |= edge;
      }
      if (!state.empty_count || static_cast<unsigned>(std::popcount(active)) > state.empty_count)
        throw std::logic_error("invalid DFPN residual cell count");
      if (potential_safe(state)) {
        value = {0, PN_INF, 0};
        ++potential_leaves;
      } else if (state.empty_count % 2 == 0 && threats) {
        // A complete one-move attack witness. The collector emits this move.
        value = {PN_INF, 0, first(threats)};
      } else if (state.empty_count % 2 && threats && !std::has_single_bit(threats)) {
        // Every Breaker move leaves another singleton. The collector still
        // quantifies over every reply and emits the resulting Maker choices.
        value = {PN_INF, 0, 0};
      } else if (!threats) {
        // Only a concrete covering matching supplies a zero proof number.
        // Failure, including budget exhaustion, leaves both numbers positive.
        std::vector<Mask> pairs;
        if (pairing_safe(state, pairs)) value = {0, PN_INF, 0};
        else {
          std::vector<Mask> parts;
          if (component_safe(state, parts)) value = {0, PN_INF, 0};
        }
      }
    }
    return memo_.emplace(state, value).first->second;
  }

  struct Child { Mask move; State state; };

  std::vector<Child> children(const State& state) {
    Mask active = 0, threats = 0;
    for (Mask edge : state.edges) {
      active |= edge;
      if (std::has_single_bit(edge)) threats |= edge;
    }
    if (state.empty_count % 2 && std::has_single_bit(threats)) {
      // Every other legal reply has a proved immediate Maker completion.
      // Their OR-child numbers are (infinity,0), so omitting them leaves the
      // exact parent min/sum recurrence unchanged. Proof collection restores
      // all those replies whenever an attack is claimed.
      return {{threats, next_state(state, threats, false)}};
    }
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
          score += std::uint64_t{1} << (3 * (7 - std::min(7, std::popcount(edge))));
      moves.emplace_back(score, bit);
    }
    std::sort(moves.begin(), moves.end(), [](const auto& a, const auto& b) {
      return a.first != b.first ? a.first > b.first : a.second < b.second;
    });
    if (state.empty_count > static_cast<unsigned>(std::popcount(active))) {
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

  void update(const State& state, const std::vector<Child>& children, ProofNumbers& value) {
    ++dfpn_updates;
    // Maker chooses a child: proving defense requires every child (AND).
    // Breaker chooses a child: proving defense needs one child (OR).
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
    std::vector<Mask> parts;
    if (component_safe(state, parts, true)) {
      if (!defender) throw std::logic_error("attack reached a certified component defense");
      residual_component_leaves.push_back({state.empty_count, state.edges, parts});
      for (Mask part : parts) {
        auto local = residual_components::subgame(state.edges, part);
        if (local.empty_count >= state.empty_count)
          throw std::logic_error("component certificate did not strictly decrease the board");
        State child{std::move(local.edges), local.empty_count};
        normalize(child);
        // The small prefilter verdict is not the certificate. Collect and
        // independently replay the actual winning DAG for EVERY subgame.
        collect_residual(child, true);
      }
      return;
    }
    const bool black_turn = state.empty_count % 2 == 0;
    if (black_turn != defender) {
      if (safe_state(state) != defender)
        throw std::logic_error("missing residual optimal choice");
      const Mask move = memo_.at(state).move;
      residual_choices.push_back({state.empty_count, state.edges,
                                  move ? static_cast<int>(std::countr_zero(move)) : -1});
      collect_residual(next_state(state, move, black_turn), defender);
    } else {
      Mask active = 0;
      for (Mask edge : state.edges) active |= edge;
      // Deliberately enumerate ALL active cells here, including incidence
      // twins. The proof checker need not trust the solver's twin reduction.
      for (Mask moves = active; moves; moves &= moves - 1)
        collect_residual(next_state(state, first(moves), black_turn), defender);
      if (state.empty_count > static_cast<unsigned>(std::popcount(active)))
        collect_residual(next_state(state, 0, black_turn), defender);
    }
  }

  int size_;
  std::uint64_t budget_;
  std::vector<Mask> targets_;
  std::uint64_t pairing_budget_;
  residual_components::Detector component_detector_;
  std::unordered_map<State, ProofNumbers, StateHash> memo_;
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
  std::uint64_t component_budget = 0;
  if (const char* setting = std::getenv("CONNECTPLAY_COMPONENT_STATES")) {
    const std::string value(setting);
    const auto parsed = std::from_chars(value.data(), value.data() + value.size(), component_budget);
    if (parsed.ec != std::errc{} || parsed.ptr != value.data() + value.size()
        || component_budget > 1000000) return 2;
  }
  int size, certificate_flag, count;
  std::uint64_t budget;
  while (std::cin >> size >> budget >> certificate_flag >> count) {
    if (size < 2 || size > 64 || size % 2 || count < 0 || count > 10000 ||
        (certificate_flag != 0 && certificate_flag != 2)) return 2;
    std::vector<Mask> targets(count);
    const Mask full = size == 64 ? ~Mask{0} : (Mask{1} << size) - 1;
    for (auto& target : targets) {
      // The full-width case avoids shifting by 64. from_chars rejects
      // negative and overflowing decimal tokens before accepting a mask.
      std::string token;
      if (!(std::cin >> token)) return 2;
      std::uint64_t raw = 0;
      const auto parsed = std::from_chars(token.data(), token.data() + token.size(), raw);
      if (parsed.ec != std::errc{} || parsed.ptr != token.data() + token.size()
          || !raw || raw > full) return 2;
      target = static_cast<Mask>(raw);
    }
    Game game(size, budget, std::move(targets), pairing_budget, component_budget);
    try {
      const bool value = game.safe();
      if (certificate_flag == 2) game.residual_certificate(value);
      std::cout << "{\"status\":\"" << (value ? "safe" : "unsafe")
                << "\",\"visited\":" << game.visited << ",\"choices\":[";
      bool comma = false;
      std::cout << ']';
      if (certificate_flag == 2) {
        std::cout << ",\"certificate_format\":\"residual-hypergraph-components64-v1\",\"residual_choices\":[";
        comma = false;
        for (const auto& row : game.residual_choices) {
          if (comma) std::cout << ',';
          comma = true;
          std::cout << '[' << row.empty_count << ",[";
          bool edge_comma = false;
          for (Mask edge : row.edges) {
            if (edge_comma) std::cout << ',';
            edge_comma = true;
            std::cout << edge;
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
            std::cout << edge;
          }
          std::cout << "],[";
          item_comma = false;
          for (Mask pair : row.pairs) {
            if (item_comma) std::cout << ',';
            item_comma = true;
            const Mask a = pair & (~pair + 1);
            std::cout << '[' << std::countr_zero(a) << ',' << std::countr_zero(pair ^ a) << ']';
          }
          std::cout << "]]";
        }
        std::cout << ']';
        std::cout << ",\"residual_component_leaves\":[";
        comma = false;
        for (const auto& row : game.residual_component_leaves) {
          if (comma) std::cout << ',';
          comma = true;
          std::cout << '[' << row.empty_count << ",[";
          bool item_comma = false;
          for (Mask edge : row.edges) {
            if (item_comma) std::cout << ',';
            item_comma = true;
            std::cout << edge;
          }
          std::cout << "],[";
          item_comma = false;
          for (Mask part : row.parts) {
            if (item_comma) std::cout << ',';
            item_comma = true;
            std::cout << part;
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
              << ",\"component_probes\":" << game.component_stats.probes
              << ",\"component_candidates\":" << game.component_stats.candidates
              << ",\"component_nodes\":" << game.component_stats.nodes
              << ",\"component_cache_hits\":" << game.component_stats.cache_hits
              << ",\"component_safe_leaves\":" << game.component_stats.safe_leaves
              << ",\"component_unsafe_subgames\":" << game.component_stats.unsafe_subgames
              << ",\"component_unknown_subgames\":" << game.component_stats.unknown_subgames
              << ",\"component_large_skipped\":" << game.component_stats.large_skipped
              << ",\"component_neutral_skipped\":" << game.component_stats.neutral_skipped
              << ",\"component_certificate_nodes\":" << game.component_certificate_stats.nodes
              << ",\"component_certificate_cache_hits\":" << game.component_certificate_stats.cache_hits
              << ",\"certificate_states\":" << game.certificate_states
              << ",\"algorithm\":\"dfpn-components64-v1\",\"dfpn_calls\":" << game.dfpn_calls
              << ",\"dfpn_updates\":" << game.dfpn_updates
              << ",\"threshold_returns\":" << game.threshold_returns
              << ",\"max_depth\":" << game.max_depth << "}\n";
    std::cout.flush();
  }
  return std::cin.eof() ? 0 : 2;
}
