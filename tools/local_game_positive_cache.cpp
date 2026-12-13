// Independent positive-cache prototype; baseline SHA256 d4ccf2d2a69a3773f36f6c677876a52f0f11a9b723d2f1d1a04393ff0eccd3b8
// Exact 2--64 cell residual oracle with independently checkable potential leaves.
// Separate experimental protocol: residual-hypergraph-potential64-v1.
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
#include <chrono>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

using Mask = std::uint64_t;
using Weight = unsigned __int128;

struct Limit {};
struct Decision { bool safe; Mask move; };
struct ResidualChoice { unsigned empty_count; std::vector<Mask> edges; int move; };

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

using PositiveCache = std::unordered_map<State, Mask, StateHash>;

static PositiveCache load_positive_cache(const char* path) {
  PositiveCache result;
  if (!path || !*path) return result;
  std::ifstream input(path);
  std::string magic;
  std::uint64_t count;
  if (!(input >> magic >> count) || magic != "CONNECTPLAY_POSITIVE_CACHE_V1" ||
      count > 1999999) throw std::runtime_error("invalid positive cache header");
  result.reserve(count);
  std::uint64_t total_edges = 0;
  for (std::uint64_t row = 0; row < count; ++row) {
    unsigned empty_count, edge_count;
    int move;
    if (!(input >> empty_count >> edge_count >> move) || !empty_count ||
        empty_count > 63 || empty_count % 2 != 1 || !edge_count || edge_count > 10000)
      throw std::runtime_error("invalid positive cache row");
    total_edges += edge_count;
    if (total_edges > 64000000) throw std::runtime_error("positive cache edge limit");
    State state{{}, empty_count};
    state.edges.reserve(edge_count);
    Mask active = 0;
    for (unsigned i = 0; i < edge_count; ++i) {
      std::string token;
      Mask edge = 0;
      if (!(input >> token)) throw std::runtime_error("truncated positive cache");
      const auto parsed = std::from_chars(token.data(), token.data() + token.size(), edge);
      if (parsed.ec != std::errc{} || parsed.ptr != token.data() + token.size() ||
          !edge || edge >> empty_count)
        throw std::runtime_error("invalid positive cache edge");
      state.edges.push_back(edge);
      active |= edge;
    }
    if (!std::is_sorted(state.edges.begin(), state.edges.end()) ||
        std::adjacent_find(state.edges.begin(), state.edges.end()) != state.edges.end() ||
        (active & (active + 1)) != 0)
      throw std::runtime_error("positive cache labels are not exactly canonical");
    for (std::size_t i = 0; i < state.edges.size(); ++i)
      for (std::size_t j = 0; j < state.edges.size(); ++j)
        if (i != j && (state.edges[i] & state.edges[j]) == state.edges[i])
          throw std::runtime_error("positive cache contains a redundant target");
    Mask bit = 0;
    if (move == -1) {
      if (std::popcount(active) >= static_cast<int>(empty_count))
        throw std::runtime_error("positive cache has no neutral reply");
    } else {
      if (move < 0 || move >= static_cast<int>(empty_count) || !(active & (Mask{1} << move)))
        throw std::runtime_error("positive cache reply unavailable");
      bit = Mask{1} << move;
    }
    if (!result.emplace(std::move(state), bit).second)
      throw std::runtime_error("duplicate positive cache state");
  }
  std::string extra;
  if (input >> extra) throw std::runtime_error("trailing positive cache data");
  return result;
}

class Game {
 public:
  Game(int size, std::uint64_t budget, std::vector<Mask> targets, const PositiveCache& cache)
      : size_(size), budget_(budget), targets_(std::move(targets)), positive_cache_(cache) {}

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
  std::uint64_t cache_queries = 0, cache_hits = 0;
  std::vector<ResidualChoice> residual_choices;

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
    const auto found = memo_.find(state);
    if (found != memo_.end()) {
      ++hits;
      return found->second.safe;
    }
    // This is an exact equality lookup, including the neutral-cell count.
    // It is a search hint, never a certificate leaf: collect_residual expands
    // the selected reply and every opposing response as in the original code.
    if (state.empty_count % 2 == 1 && !positive_cache_.empty()) {
      ++cache_queries;
      const auto cached = positive_cache_.find(state);
      if (cached != positive_cache_.end()) {
        ++cache_hits;
        memo_.emplace(state, Decision{true, cached->second});
        return true;
      }
    }
    if (++visited > budget_) throw Limit{};
    const Decision value = solve(state);
    memo_.emplace(state, value);
    return value.safe;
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

  bool child(const State& state, Mask bit, bool black_turn) {
    return safe_state(next_state(state, bit, black_turn));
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

  Decision solve(const State& state) {
    if (state.edges.empty()) return {true, 0};
    if (state.edges.front() == 0) return {false, 0};
    if (potential_safe(state)) { ++potential_leaves; return {true, 0}; }
    const bool black_turn = state.empty_count % 2 == 0;
    Mask active = 0, threats = 0;
    for (Mask edge : state.edges) {
      active |= edge;
      if (std::has_single_bit(edge)) threats |= edge;
    }
    if (black_turn && threats) return {false, first(threats)};
    if (!black_turn && threats) {
      if (!std::has_single_bit(threats)) return {false, 0};
      return {child(state, threats, false), threats};
    }
    if (state.empty_count == 0)
      throw std::logic_error("nonterminal empty residual board");

    std::vector<std::pair<std::uint64_t, Mask>> moves;
    for (Mask available = active; available; available &= available - 1) {
      const Mask bit = first(available);
      // Vertices with identical edge incidence are exact automorphisms, so
      // it suffices to play one representative, for either player.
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
    for (const auto& [score, bit] : moves) {
      (void)score;
      const bool value = child(state, bit, black_turn);
      if (value != black_turn) return {value, bit};
    }
    if (state.empty_count > static_cast<unsigned>(std::popcount(active))) {
      ++passes;
      // bit=0 consumes one irrelevant empty cell.  All such choices produce
      // the same residual hypergraph and empty_count, including their parity.
      const bool value = child(state, 0, black_turn);
      if (value != black_turn) return {value, 0};
    }
    return {black_turn, 0};
  }

  void collect_residual(const State& state, bool defender) {
    if (!residual_seen_.insert(state).second) return;
    if (++certificate_states > budget_) throw Limit{};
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
  const PositiveCache& positive_cache_;
  std::unordered_map<State, Decision, StateHash> memo_;
  std::unordered_set<State, StateHash> residual_seen_;
};

int main() {
  const auto load_start = std::chrono::steady_clock::now();
  PositiveCache positive_cache;
  try {
    positive_cache = load_positive_cache(std::getenv("CONNECTPLAY_POSITIVE_CACHE_PATH"));
  } catch (const std::exception& error) {
    std::cerr << "positive cache rejected: " << error.what() << "\n";
    return 2;
  }
  const double load_seconds = std::chrono::duration<double>(
      std::chrono::steady_clock::now() - load_start).count();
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
    if (!positive_cache.empty() && certificate_flag != 2) return 2;
    Game game(size, budget, std::move(targets), positive_cache);
    std::uint64_t search_visited = 0, search_cache_hits = 0;
    bool search_completed = false;
    try {
      const bool value = game.safe();
      search_completed = true;
      search_visited = game.visited;
      search_cache_hits = game.cache_hits;
      if (certificate_flag == 2) game.residual_certificate(value);
      std::cout << "{\"status\":\"" << (value ? "safe" : "unsafe")
                << "\",\"visited\":" << game.visited << ",\"choices\":[";
      bool comma = false;
      std::cout << ']';
      if (certificate_flag == 2) {
        std::cout << ",\"certificate_format\":\"residual-hypergraph-potential64-v1\",\"residual_choices\":[";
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
      }
    } catch (const Limit&) {
      if (!search_completed) {
        search_visited = game.visited;
        search_cache_hits = game.cache_hits;
      }
      std::cout << "{\"status\":\"unknown\",\"visited\":" << game.visited;
    } catch (const std::exception& error) {
      // An invalid cached reply may fail during full certificate expansion.
      // Preserve a clean failure, without publishing a result or dumping core.
      std::cerr << "native proof generation failed: " << error.what() << "\n";
      return 3;
    }
    std::cout << ",\"memo_hits\":" << game.hits << ",\"pass_branches\":" << game.passes
              << ",\"twin_moves_skipped\":" << game.twin_moves
              << ",\"potential_leaves\":" << game.potential_leaves
              << ",\"certificate_states\":" << game.certificate_states
              << ",\"positive_cache_rows\":" << positive_cache.size()
              << ",\"positive_cache_queries\":" << game.cache_queries
              << ",\"positive_cache_hits\":" << game.cache_hits
              << ",\"positive_cache_load_seconds\":" << load_seconds
              << ",\"search_completed\":" << (search_completed ? "true" : "false")
              << ",\"search_visited_before_certificate\":" << search_visited
              << ",\"search_cache_hits_before_certificate\":" << search_cache_hits << "}\n";
    std::cout.flush();
  }
  return std::cin.eof() ? 0 : 2;
}
