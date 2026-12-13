// Exact capability completion for a FIXED residual-hypergraph defense.
//
// The residual certificate proves that white's strategy blocks a DECLARED
// target family F.  This program answers the strictly larger question: which
// other masks over the same board does the SAME fixed strategy also block?
// White is never re-chosen; every reply is read from the certificate.
//
// Method.  Replay physically: a state is the pair (black, white) of real cell
// masks, so undeclared targets -- which live exactly on the cells the residual
// abstraction collapses into one neutral move -- become visible.  The closure
// of reachable black masks is a complete invariant for the question, because
//
//     M is protected  <=>  no reachable state has M subset of black.
//
// So the minimal reachable black masks are the whole answer: if every minimal
// reachable black mask has at least m cells, then EVERY mask of size < m is
// protected, hence so is every physical line whose intersection with this
// board has fewer than m cells.
//
// Why not the residual state space: the abstraction is a quotient, and a mask
// M is not invariant under it (measured -- white's reply is not a function of
// black's mask: 205,935 of 208,345 reachable black masks carry more than one
// distinct white mask).  Exact M-tracking therefore needs the physical family.
//
// Input, one line of whitespace-separated integers on stdin:
//   size ntargets t... nchoices
//   then nchoices records: empty_count nedges e... move
// A move of -1 is the neutral (non-active) reply.
// Output: a small report on stdout; diagnostics on stderr.
#include <algorithm>
#include <bit>
#include <cstdint>
#include <iostream>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using Mask = std::uint32_t;
using State = std::uint64_t;  // black | (white << 32)

struct ChoiceKey {
  unsigned empty_count;
  std::vector<Mask> edges;
  bool operator==(const ChoiceKey&) const = default;
};

struct ChoiceHash {
  std::size_t operator()(const ChoiceKey& key) const {
    std::size_t hash = 0x9e3779b97f4a7c15ULL ^ key.empty_count;
    for (Mask edge : key.edges)
      hash ^= edge + 0x9e3779b97f4a7c15ULL + (hash << 6) + (hash >> 2);
    return hash;
  }
};

// Mirror of connectplay.block_residual._normalize: keep the inclusion-minimal
// edges and relabel their union densely.  Returns the physical vertex of each
// dense label, which is what maps a certificate move back to a real cell.
static std::vector<int> normalize(std::vector<Mask>& edges) {
  std::sort(edges.begin(), edges.end());
  edges.erase(std::unique(edges.begin(), edges.end()), edges.end());
  std::vector<Mask> minimal;
  for (Mask edge : edges) {
    bool redundant = false;
    for (Mask other : edges)
      if (other != edge && (other & ~edge) == 0) {
        redundant = true;
        break;
      }
    if (!redundant) minimal.push_back(edge);
  }
  Mask universe = 0;
  for (Mask edge : minimal) universe |= edge;
  std::vector<int> vertices;
  for (int i = 0; i < 32; ++i)
    if (universe >> i & 1) vertices.push_back(i);
  std::vector<Mask> dense;
  for (Mask edge : minimal) {
    Mask mask = 0;
    for (std::size_t j = 0; j < vertices.size(); ++j)
      if (edge >> vertices[j] & 1) mask |= Mask{1} << j;
    dense.push_back(mask);
  }
  std::sort(dense.begin(), dense.end());
  edges = dense;
  return vertices;
}

int main(int argc, char** argv) {
  std::ios::sync_with_stdio(false);
  std::size_t cap = argc > 1 ? std::stoull(argv[1]) : 0;

  unsigned size = 0, target_count = 0;
  if (!(std::cin >> size >> target_count)) return 1;
  std::vector<Mask> targets(target_count);
  for (Mask& target : targets) std::cin >> target;
  std::size_t choice_count = 0;
  std::cin >> choice_count;
  std::unordered_map<ChoiceKey, int, ChoiceHash> choices;
  choices.reserve(choice_count * 2);
  for (std::size_t i = 0; i < choice_count; ++i) {
    ChoiceKey key;
    unsigned edge_count = 0;
    std::cin >> key.empty_count >> edge_count;
    key.edges.resize(edge_count);
    for (Mask& edge : key.edges) std::cin >> edge;
    int move = 0;
    std::cin >> move;
    choices.emplace(std::move(key), move);
  }

  const Mask full = size == 32 ? ~Mask{0} : (Mask{1} << size) - 1;
  std::unordered_set<State> seen;
  seen.reserve(1 << 20);
  std::unordered_set<Mask> blacks;
  std::vector<State> stack{0};
  seen.insert(0);

  std::uint64_t edge_filled = 0, missing = 0, neutral = 0;
  unsigned max_black = 0;

  while (!stack.empty()) {
    const State state = stack.back();
    stack.pop_back();
    const Mask black = static_cast<Mask>(state);
    const Mask white = static_cast<Mask>(state >> 32);
    blacks.insert(black);
    max_black = std::max(max_black, static_cast<unsigned>(std::popcount(black)));
    if (cap && seen.size() > cap) {
      std::cerr << "cap reached: " << seen.size() << "\n";
      break;
    }

    const unsigned empty_count =
        size - static_cast<unsigned>(std::popcount(black | white));
    if (empty_count == 0) continue;

    std::vector<Mask> family;
    for (Mask target : targets)
      if (!(target & white)) family.push_back(target & ~black);
    const std::vector<int> vertices = normalize(family);
    if (family.empty()) continue;  // every declared target is already blocked
    bool filled = false;
    for (Mask edge : family)
      if (edge == 0) filled = true;
    if (filled) {
      ++edge_filled;
      continue;
    }

    if (empty_count % 2 == 0) {
      // Black to move: every physically empty cell, not just the active ones.
      Mask rest = full & ~(black | white);
      while (rest) {
        const Mask bit = rest & (~rest + 1);
        rest ^= bit;
        const State next = static_cast<State>(black | bit) |
                           (static_cast<State>(white) << 32);
        if (seen.insert(next).second) stack.push_back(next);
      }
    } else {
      const auto found = choices.find(ChoiceKey{empty_count, family});
      if (found == choices.end()) {
        ++missing;
        continue;
      }
      const int move = found->second;
      if (move < 0) {
        ++neutral;
        continue;
      }
      if (static_cast<std::size_t>(move) >= vertices.size()) {
        ++missing;
        continue;
      }
      const Mask cell = Mask{1} << vertices[static_cast<std::size_t>(move)];
      const State next =
          static_cast<State>(black) | (static_cast<State>(white | cell) << 32);
      if (seen.insert(next).second) stack.push_back(next);
    }
  }

  // The MAXIMAL reachable black masks decide every mask's protection status:
  // M is protected  <=>  no reachable black mask contains M, and if some b
  // contains M then so does any b' with b subset of b'.  A reachable mask is
  // maximal when no one-cell extension of it is reachable.
  std::vector<Mask> maximal;
  unsigned largest = 0, smallest = size + 1;
  for (Mask black : blacks) {
    bool extendable = false;
    Mask rest = full & ~black;
    while (rest) {
      const Mask bit = rest & (~rest + 1);
      rest ^= bit;
      if (blacks.count(black | bit)) {
        extendable = true;
        break;
      }
    }
    if (extendable) continue;
    maximal.push_back(black);
    const unsigned count = static_cast<unsigned>(std::popcount(black));
    largest = std::max(largest, count);
    smallest = std::min(smallest, count);
  }
  std::sort(maximal.begin(), maximal.end());

  std::cout << "size " << size << "\n";
  std::cout << "states " << seen.size() << "\n";
  std::cout << "black_masks " << blacks.size() << "\n";
  std::cout << "max_black " << max_black << "\n";
  std::cout << "edge_filled " << edge_filled << "\n";
  std::cout << "missing_choices " << missing << "\n";
  std::cout << "neutral_replies " << neutral << "\n";
  std::cout << "maximal_count " << maximal.size() << "\n";
  std::cout << "maximal_smallest " << (maximal.empty() ? 0 : smallest) << "\n";
  std::cout << "maximal_largest " << largest << "\n";
  std::cout << "maximal";
  for (Mask black : maximal) std::cout << ' ' << black;
  std::cout << "\n";
  return 0;
}
