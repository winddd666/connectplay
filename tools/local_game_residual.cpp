// Exact Maker--Breaker oracle with residual-hypergraph memoization.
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
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

using Mask = std::uint32_t;
using Key = std::uint64_t;

struct Limit {};
struct Choice { Mask black, white; int move; };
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

class Game {
 public:
  Game(int size, std::uint64_t budget, std::vector<Mask> targets)
      : full_(size == 32 ? ~Mask{0} : (Mask{1} << size) - 1), size_(size), budget_(budget),
        targets_(std::move(targets)) {}

  bool safe(Mask black = 0, Mask white = 0) {
    State state{{}, static_cast<unsigned>(size_ - std::popcount(black | white))};
    for (Mask target : targets_)
      if (!(target & white)) state.edges.push_back(target & ~black);
    normalize(state);
    return safe_state(state);
  }

  void certificate(bool defender) { collect(0, 0, defender); }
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
  std::vector<Choice> choices;
  std::vector<ResidualChoice> residual_choices;

 private:
  static Key pack(Mask black, Mask white) { return (Key{white} << 32) | black; }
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
    Mask translate[32] = {};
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

  Decision solve(const State& state) {
    if (state.edges.empty()) return {true, 0};
    if (state.edges.front() == 0) return {false, 0};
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

  bool won(Mask black) const {
    return std::any_of(targets_.begin(), targets_.end(),
                       [black](Mask t) { return (t & black) == t; });
  }
  bool blocked(Mask white) const {
    return std::all_of(targets_.begin(), targets_.end(),
                       [white](Mask t) { return (t & white) != 0; });
  }
  void record(Mask black, Mask white, Mask move) {
    if (choice_keys_.insert(pack(black, white)).second)
      choices.push_back({black, white, std::countr_zero(move)});
  }

  Mask winning_move(Mask black, Mask white, bool defender) {
    const Mask empty = full_ & ~(black | white);
    State state{{}, static_cast<unsigned>(size_ - std::popcount(black | white))};
    for (Mask target : targets_)
      if (!(target & white)) state.edges.push_back(target & ~black);
    std::vector<Mask> original_vertices;
    normalize(state, &original_vertices);
    if (safe_state(state) != defender)
      throw std::logic_error("wrong certificate side while expanding a choice");
    const Mask move = memo_.at(state).move;
    if (move) return original_vertices.at(std::countr_zero(move));
    Mask active = 0;
    for (Mask bit : original_vertices) active |= bit;
    const Mask irrelevant = empty & ~active;
    if (irrelevant) return first(irrelevant);
    throw std::logic_error("missing optimal move while expanding certificate");
  }

  void collect(Mask black, Mask white, bool defender) {
    if (!seen_.insert(pack(black, white)).second) return;
    if (++certificate_states > budget_) throw Limit{};
    if (won(black)) {
      if (defender) throw std::logic_error("unsafe defense leaf");
      return;
    }
    if (blocked(white)) {
      if (!defender) throw std::logic_error("failed attack leaf");
      return;
    }
    const Mask empty = full_ & ~(black | white);
    if (defender) {
      for (Mask available = empty; available; available &= available - 1) {
        const Mask black_bit = first(available);
        const Mask after = black | black_bit;
        if (won(after)) throw std::logic_error("Black wins before response");
        const Mask reply = winning_move(after, white, true);
        record(after, white, reply);
        collect(after, white | reply, defender);
      }
    } else {
      const Mask move = winning_move(black, white, false);
      record(black, white, move);
      if (!won(black | move)) {
        for (Mask options = empty & ~move; options; options &= options - 1)
          collect(black | move, white | first(options), defender);
      }
    }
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

  Mask full_;
  int size_;
  std::uint64_t budget_;
  std::vector<Mask> targets_;
  std::unordered_map<State, Decision, StateHash> memo_;
  std::unordered_set<Key> seen_;
  std::unordered_set<Key> choice_keys_;
  std::unordered_set<State, StateHash> residual_seen_;
};

int main() {
  int size, certificate_flag, count;
  std::uint64_t budget;
  while (std::cin >> size >> budget >> certificate_flag >> count) {
    if (size < 2 || size > 32 || size % 2 || count < 0 || count > 10000 ||
        (certificate_flag < 0 || certificate_flag > 2)) return 2;
    std::vector<Mask> targets(count);
    const std::uint64_t full = (std::uint64_t{1} << size) - 1;
    for (auto& target : targets) {
      // Parse wider than Mask first. Shifting a 32-bit value by size=32 is
      // undefined. from_chars rejects signed/overflowing tokens rather than
      // allowing unsigned stream extraction to wrap a negative input.
      std::string token;
      if (!(std::cin >> token)) return 2;
      std::uint64_t raw = 0;
      const auto parsed = std::from_chars(token.data(), token.data() + token.size(), raw);
      if (parsed.ec != std::errc{} || parsed.ptr != token.data() + token.size()
          || !raw || raw > full) return 2;
      target = static_cast<Mask>(raw);
    }
    Game game(size, budget, std::move(targets));
    try {
      const bool value = game.safe();
      if (certificate_flag == 1) game.certificate(value);
      if (certificate_flag == 2) game.residual_certificate(value);
      std::cout << "{\"status\":\"" << (value ? "safe" : "unsafe")
                << "\",\"visited\":" << game.visited << ",\"choices\":[";
      bool comma = false;
      for (const auto& row : game.choices) {
        if (comma) std::cout << ',';
        comma = true;
        std::cout << '[' << row.black << ',' << row.white << ',' << row.move << ']';
      }
      std::cout << ']';
      if (certificate_flag == 2) {
        std::cout << ",\"certificate_format\":\"residual-hypergraph-v1\",\"residual_choices\":[";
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
      std::cout << "{\"status\":\"unknown\",\"visited\":" << game.visited;
    }
    std::cout << ",\"memo_hits\":" << game.hits << ",\"pass_branches\":" << game.passes
              << ",\"twin_moves_skipped\":" << game.twin_moves
              << ",\"certificate_states\":" << game.certificate_states << "}\n";
    std::cout.flush();
  }
  return std::cin.eof() ? 0 : 2;
}
