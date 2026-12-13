// Bounded matching search used only as a sufficient safe-state detector.
// A failed or exhausted search never supplies a losing-state conclusion.
#pragma once

#include <algorithm>
#include <bit>
#include <cstdint>
#include <vector>

namespace residual_pairing {
using Mask = std::uint64_t;

struct Candidate {
  unsigned score;
  Mask pair;
};

inline bool visit(const std::vector<Mask>& remaining, Mask used,
                  std::uint64_t budget, std::uint64_t& nodes,
                  std::vector<Mask>& pairs) {
  if (remaining.empty()) return true;
  if (nodes >= budget) return false;
  ++nodes;
  Mask selected = 0;
  unsigned shortest = 65;
  for (Mask edge : remaining) {
    const Mask available = edge & ~used;
    const auto length = static_cast<unsigned>(std::popcount(available));
    if (length < 2) return false;
    if (length < shortest || (length == shortest && available < selected)) {
      shortest = length;
      selected = available;
    }
  }
  std::vector<Candidate> candidates;
  for (Mask first = selected; first; first &= first - 1) {
    const Mask a = first & (~first + 1);
    for (Mask second = first & (first - 1); second; second &= second - 1) {
      const Mask pair = a | (second & (~second + 1));
      unsigned score = 0;
      for (Mask edge : remaining) score += (edge & pair) == pair;
      candidates.push_back({score, pair});
    }
  }
  std::sort(candidates.begin(), candidates.end(), [](const auto& a, const auto& b) {
    return a.score != b.score ? a.score > b.score : a.pair < b.pair;
  });
  for (const auto& candidate : candidates) {
    std::vector<Mask> next;
    next.reserve(remaining.size());
    for (Mask edge : remaining)
      if ((edge & candidate.pair) != candidate.pair) next.push_back(edge);
    pairs.push_back(candidate.pair);
    if (visit(next, used | candidate.pair, budget, nodes, pairs)) return true;
    pairs.pop_back();
    if (nodes >= budget) return false;
  }
  return false;
}

inline bool find(const std::vector<Mask>& edges, std::uint64_t budget,
                 std::vector<Mask>& pairs, std::uint64_t& nodes) {
  pairs.clear();
  nodes = 0;
  return visit(edges, 0, budget, nodes, pairs);
}
}  // namespace residual_pairing
