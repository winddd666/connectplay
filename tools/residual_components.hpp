// Independently replayable sufficient component leaves. A failed or exhausted
// component calculation is never a disproof of the parent residual game.
#pragma once

#include <algorithm>
#include <bit>
#include <cstdint>
#include <stdexcept>
#include <unordered_map>
#include <utility>
#include <vector>

namespace residual_components {
using Mask = std::uint64_t;
enum class Verdict { unknown, safe, unsafe };
struct Budget {};
struct Stats {
  std::uint64_t probes = 0, candidates = 0, nodes = 0, cache_hits = 0;
  std::uint64_t safe_leaves = 0, unsafe_subgames = 0, unknown_subgames = 0;
  std::uint64_t large_skipped = 0, neutral_skipped = 0;
};
struct Subgame {
  unsigned empty_count;
  std::vector<Mask> edges;
  bool operator==(const Subgame&) const = default;
};
struct SubgameHash {
  std::size_t operator()(const Subgame& state) const {
    std::size_t value = 0x9e3779b97f4a7c15ULL ^ state.empty_count;
    for (Mask edge : state.edges)
      value ^= edge + 0x9e3779b97f4a7c15ULL + (value << 6) + (value >> 2);
    return value;
  }
};

inline std::vector<Mask> partition(const std::vector<Mask>& edges) {
  unsigned parent[64];
  for (unsigned i = 0; i < 64; ++i) parent[i] = i;
  auto root = [&parent](unsigned i) {
    while (parent[i] != i) {
      parent[i] = parent[parent[i]];
      i = parent[i];
    }
    return i;
  };
  Mask active = 0;
  for (Mask edge : edges) {
    if (!edge) return {};
    active |= edge;
    const unsigned first = std::countr_zero(edge);
    for (Mask bits = edge & (edge - 1); bits; bits &= bits - 1)
      parent[root(std::countr_zero(bits))] = root(first);
  }
  Mask by_root[64] = {};
  for (Mask bits = active; bits; bits &= bits - 1) {
    const unsigned cell = std::countr_zero(bits);
    by_root[root(cell)] |= Mask{1} << cell;
  }
  std::vector<Mask> result;
  for (Mask part : by_root) if (part) result.push_back(part);
  std::sort(result.begin(), result.end());
  return result;
}

inline Subgame subgame(const std::vector<Mask>& edges, Mask part) {
  const unsigned active = std::popcount(part);
  Subgame result{active + active % 2, {}};
  Mask translate[64] = {};
  unsigned next = 0;
  for (Mask bits = part; bits; bits &= bits - 1)
    translate[std::countr_zero(bits)] = Mask{1} << next++;
  for (Mask edge : edges) {
    if ((edge & part) != edge) continue;
    Mask dense = 0;
    for (Mask bits = edge; bits; bits &= bits - 1)
      dense |= translate[std::countr_zero(bits)];
    result.edges.push_back(dense);
  }
  std::sort(result.edges.begin(), result.edges.end());
  return result;
}

// Labelled exact minimax on at most eight cells. It does not use potential
// leaves, pairings, residual relabelling, twin reduction or proof numbers.
class SmallGame {
 public:
  SmallGame(const Subgame& game, std::uint64_t budget)
      : size_(checked_size(game.empty_count)), full_((1U << size_) - 1), edges_(game.edges),
        budget_(budget), memo_(1U << (2 * size_), -1) {
    for (Mask edge : edges_)
      if (!edge || edge > full_)
        throw std::logic_error("component exact solver target is outside its local board");
  }

  Verdict solve() {
    try { return safe(0, 0) ? Verdict::safe : Verdict::unsafe; }
    catch (const Budget&) { return Verdict::unknown; }
  }
  std::uint64_t visited = 0;

 private:
  static unsigned checked_size(unsigned size) {
    if (size < 2 || size > 8 || size % 2)
      throw std::logic_error("component exact solver requires an even board of at most eight cells");
    return size;
  }

  bool safe(unsigned maker, unsigned breaker) {
    auto& known = memo_[maker | (breaker << size_)];
    if (known >= 0) return known;
    if (visited >= budget_) throw Budget{};
    ++visited;
    bool all_blocked = true;
    for (Mask edge : edges_) {
      if ((edge & maker) == edge) return (known = 0);
      if (!(edge & breaker)) all_blocked = false;
    }
    if (all_blocked) return (known = 1);
    const unsigned occupied = maker | breaker;
    if (occupied == full_) return (known = 1);
    const bool maker_turn = std::popcount(occupied) % 2 == 0;
    for (unsigned moves = full_ ^ occupied; moves; moves &= moves - 1) {
      const unsigned bit = moves & (~moves + 1);
      const bool child = maker_turn ? safe(maker | bit, breaker) : safe(maker, breaker | bit);
      if (maker_turn && !child) return (known = 0);
      if (!maker_turn && child) return (known = 1);
    }
    known = maker_turn;
    return known;
  }

  unsigned size_, full_;
  std::vector<Mask> edges_;
  std::uint64_t budget_;
  std::vector<std::int8_t> memo_;
};

class Detector {
 public:
  explicit Detector(std::uint64_t budget) : budget_(budget) {}

  bool find(unsigned empty_count, const std::vector<Mask>& edges,
            std::vector<Mask>& parts, Stats& stats) {
    parts.clear();
    if (!budget_) return false;
    ++stats.probes;
    parts = partition(edges);
    if (parts.size() < 2) return false;
    unsigned required = 0;
    for (Mask part : parts) {
      const unsigned active = std::popcount(part);
      if (active > 8) { ++stats.large_skipped; return false; }
      required += active + active % 2;
    }
    // Odd supports require distinct actual unused cells outside ALL targets.
    // The even sum also guarantees a spare neutral at an odd Breaker root.
    if (required > empty_count) { ++stats.neutral_skipped; return false; }
    ++stats.candidates;
    std::uint64_t remaining = budget_;
    for (Mask part : parts) {
      const Subgame local = subgame(edges, part);
      if (local.empty_count >= empty_count) return false;
      Verdict value = Verdict::unknown;
      if (const auto found = cache_.find(local); found != cache_.end()) {
        ++stats.cache_hits;
        value = found->second;
      } else {
        SmallGame game(local, remaining);
        value = game.solve();
        stats.nodes += game.visited;
        remaining -= game.visited;
        // A complete negative subgame only rejects this sufficient leaf;
        // neither it nor unknown is ever returned as a parent-game verdict.
        if (value != Verdict::unknown && cache_.size() < 100000)
          cache_.emplace(local, value);
      }
      if (value == Verdict::unsafe) { ++stats.unsafe_subgames; return false; }
      if (value == Verdict::unknown) { ++stats.unknown_subgames; return false; }
    }
    ++stats.safe_leaves;
    return true;
  }

 private:
  std::uint64_t budget_;
  std::unordered_map<Subgame, Verdict, SubgameHash> cache_;
};
}  // namespace residual_components
