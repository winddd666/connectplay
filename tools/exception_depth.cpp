// How shallowly can the rule's rank-1 cell be refuted?
//
// A residual-rule certificate says "the rank-1 cell is unsafe" at a small set
// of states, but that is a claim about full-depth search.  This tool asks how
// much of that depth is actually needed: after white plays a queried cell, how
// many plies does black need to complete a line, searching only up to
// kMaxDepth?  An exception that is refuted in 2 plies is a local trap a short
// rule can see; one that survives every shallow search is not.
//
// It reports, for each queried white-to-move state:
//   depth          plies to black's refutation of the queried cell, or
//                  kUnrefuted if no refutation exists within kMaxDepth
//   refuted        how many cells of the state are refuted within kMaxDepth
//   active         how many cells are in play
//
// Depth-limited search is used rather than exact distances on purpose: the
// exact solve ranges over every white move as well as every black reply --
// millions of states, gigabytes of memo -- while a k-ply search bounded by a
// node budget stays small and answers the question a short rule would ask.
//
// Residual state = (empty_count, edge family).  A family edge is the set of
// cells of one cross line that neither side has taken yet; black's move removes
// its cell from every edge (an edge emptied by black = black completed a target
// = refutation), white's move drops every edge containing its cell (an edge
// dropped by white = that obligation is discharged).  Families are kept
// normalized: inclusion-minimal edges only, relabelled densely by increasing
// cell index, exactly as in tools/residual_rule.py.
//
// Input (stdin, whitespace separated tokens):
//   size query_count
//   empty_count edge_count edge... cell all|one   (repeated query_count times)
// The queried state is white to move; `cell` is the move to measure.  Edges and
// cell use the state's own dense labelling, so a certificate's stored family
// can be fed in verbatim.  Only the residual game matters here, so declared
// targets need not be passed: the queried family carries the whole obligation.
//
// The trailing mode token bounds the work: `all` searches every cell of the
// state (expensive, and the reason a state's whole choice set is known), while
// `one` searches only the queried cell (about twenty times cheaper, which is
// what a caller comparing two specific moves wants).
//
// Output (stdout, one line per query):
//   depth refuted active unrefuted
// where `unrefuted` is the mask of cells no refutation was found for within
// kMaxDepth -- under `one` that mask holds the queried cell or nothing.
// A query answered after the node budget ran out prints "budget" in place of
// the four fields, so a short report is never mistaken for a real result.  The
// budget is per query: an expensive state does not starve the ones after it.
//
// Build:
//   g++ -O3 -std=c++20 -Wall -Wextra -Werror -static -o /tmp/exception_depth
//   tools/exception_depth.cpp

#include <algorithm>
#include <charconv>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include <unordered_map>
#include <vector>

namespace {

using Mask = std::uint32_t;
using Cells = std::vector<Mask>;

constexpr int kUnrefuted = -1;

// Overridable so a caller can trade time for reach: a deeper search decides
// more states, and a larger budget keeps the expensive ones off the "budget"
// pile.  Defaults are the measured sweet spot for 24-cell joint blocks.
int max_depth() {
  const char* raw = std::getenv("EXC_DEPTH_MAX");
  if (!raw || !*raw) return 8;
  const int value = std::atoi(raw);
  return value >= 1 && value <= 24 ? value : 8;
}

// A ceiling on the memo, so a long run cannot grow without bound.  This, not
// the node budget, is what usually stops a long run: once the memo is full
// every further query is undecided, so a caller wanting full coverage raises it.
std::size_t memo_budget() {
  const char* raw = std::getenv("EXC_DEPTH_MEMO");
  if (!raw || !*raw) return 8'000'000;
  const long long value = std::atoll(raw);
  return value > 0 ? static_cast<std::size_t>(value) : 8'000'000;
}

std::size_t node_budget() {
  const char* raw = std::getenv("EXC_DEPTH_BUDGET");
  if (!raw || !*raw) return 200'000'000;
  const long long value = std::atoll(raw);
  return value > 0 ? static_cast<std::size_t>(value) : 200'000'000;
}

// Families are keyed by their byte encoding: one byte of (depth, player),
// one of empty count, then three bytes per edge (the callers use size 24).
std::string encode(int depth, int player, int empty_count, const Cells& canon) {
  std::string key;
  key.reserve(2 + 3 * canon.size());
  key.push_back(static_cast<char>((depth << 1 | player) & 0xff));
  key.push_back(static_cast<char>(empty_count & 0xff));
  for (Mask edge : canon) {
    key.push_back(static_cast<char>(edge & 0xff));
    key.push_back(static_cast<char>((edge >> 8) & 0xff));
    key.push_back(static_cast<char>((edge >> 16) & 0xff));
  }
  return key;
}

// Keep inclusion-minimal edges and relabel their union densely by increasing
// cell index.
Cells normalize(const Cells& edges) {
  Cells unique = edges;
  std::sort(unique.begin(), unique.end());
  unique.erase(std::unique(unique.begin(), unique.end()), unique.end());

  Cells keep;
  for (Mask edge : unique) {
    bool subsumed = false;
    for (Mask other : unique) {
      // A distinct edge contained in this one makes this one redundant.
      if (other != edge && (other & ~edge) == 0) {
        subsumed = true;
        break;
      }
    }
    if (!subsumed) keep.push_back(edge);
  }

  Mask span = 0;
  for (Mask edge : keep) span |= edge;
  std::vector<int> vertices;
  for (int bit = 0; bit < 32; ++bit) {
    if (span >> bit & 1) vertices.push_back(bit);
  }

  Cells canon;
  canon.reserve(keep.size());
  for (Mask edge : keep) {
    Mask dense = 0;
    for (std::size_t i = 0; i < vertices.size(); ++i) {
      if (edge >> vertices[i] & 1) dense |= Mask{1} << i;
    }
    canon.push_back(dense);
  }
  std::sort(canon.begin(), canon.end());
  return canon;
}

Mask union_of(const Cells& canon) {
  Mask span = 0;
  for (Mask edge : canon) span |= edge;
  return span;
}

class Search {
 public:
  // Black to move: can black complete a line within `depth` plies?
  bool black_wins(int depth, int empty_count, const Cells& canon) {
    if (depth <= 0) return false;
    if (!spend()) return false;
    const std::string key = encode(depth, 1, empty_count, canon);
    if (auto hit = memo_.find(key); hit != memo_.end()) return hit->second != 0;

    const Mask active = union_of(canon);
    bool wins = false;
    for (int cell = 0; cell < 32 && !wins; ++cell) {
      if (!(active >> cell & 1)) continue;
      Cells after;
      after.reserve(canon.size());
      bool completed = false;
      for (Mask edge : canon) {
        const Mask rest = edge & ~(Mask{1} << cell);
        if (!rest) {
          completed = true;  // black takes the last cell of a line
          break;
        }
        after.push_back(rest);
      }
      if (completed) {
        wins = true;
        break;
      }
      if (!white_survives(depth - 1, empty_count - 1, normalize(after))) wins = true;
    }

    // The neutral pass: offered only while some empty cell lies outside every
    // line.  Black takes nothing, so the family is unchanged.
    if (!wins && __builtin_popcount(active) < empty_count) {
      if (!white_survives(depth - 1, empty_count - 1, canon)) wins = true;
    }

    remember(key, wins);
    return wins;
  }

  // White to move: can white avoid completion for `depth` plies?
  bool white_survives(int depth, int empty_count, const Cells& canon) {
    if (depth <= 0) return true;
    if (canon.empty()) return true;  // white discharged the block
    if (!spend()) return false;
    const std::string key = encode(depth, 0, empty_count, canon);
    if (auto hit = memo_.find(key); hit != memo_.end()) return hit->second != 0;

    const Mask active = union_of(canon);
    bool survives = false;
    for (int cell = 0; cell < 32 && !survives; ++cell) {
      if (!(active >> cell & 1)) continue;
      Cells after;
      after.reserve(canon.size());
      for (Mask edge : canon) {
        if (!(edge >> cell & 1)) after.push_back(edge);
      }
      if (after.empty()) {
        survives = true;  // this cell discharges the block
        break;
      }
      if (!black_wins(depth - 1, empty_count - 1, normalize(after))) survives = true;
    }

    remember(key, survives);
    return survives;
  }

  // Plies until the queried cell is refuted, or kUnrefuted within kMaxDepth.
  // Returns false through `ok` when the budget ran out mid-answer.
  int refutation_depth(int empty_count, const Cells& canon, int cell, bool& ok) {
    Cells after;
    after.reserve(canon.size());
    for (Mask edge : canon) {
      if (!(edge >> cell & 1)) after.push_back(edge);
    }
    if (after.empty()) return 0;  // discharges the block: nothing to refute
    const Cells child = normalize(after);
    for (int depth = 0; depth < max_depth(); ++depth) {
      if (black_wins(depth, empty_count - 1, child)) return depth + 1;
      if (exhausted_) {
        ok = false;
        return kUnrefuted;
      }
    }
    ok = true;
    return kUnrefuted;
  }

  bool exhausted() const { return exhausted_; }

 private:
  bool spend() {
    if (nodes_ >= node_budget() || memo_.size() >= memo_budget()) {
      exhausted_ = true;
      return false;
    }
    ++nodes_;
    return true;
  }

  // A value computed while the budget was running out rests on subtrees that
  // were cut short, so it is never recorded and never poisons a later query.
  void remember(const std::string& key, bool value) {
    if (!exhausted_ && memo_.size() < memo_budget()) memo_.emplace(key, value ? 1 : 0);
  }

  std::unordered_map<std::string, int> memo_;
  std::size_t nodes_ = 0;
  bool exhausted_ = false;

 public:
  // The budget is per query; the memo is not, and is what makes the later
  // queries cheap.
  void reset_budget() {
    nodes_ = 0;
    exhausted_ = false;
  }
};

bool read_int(long long& out) {
  std::string token;
  if (!(std::cin >> token)) return false;
  const auto parsed = std::from_chars(token.data(), token.data() + token.size(), out);
  return parsed.ec == std::errc{} && parsed.ptr == token.data() + token.size();
}

}  // namespace

int main() {
  long long size = 0, queries = 0;
  if (!read_int(size) || !read_int(queries)) return 2;
  if (size < 2 || size > 32 || queries < 0) return 2;
  const Mask full = size == 32 ? ~Mask{0} : (Mask{1} << size) - 1;

  Search search;
  for (long long q = 0; q < queries; ++q) {
    long long empty_count = 0, edge_count = 0, cell = 0;
    if (!read_int(empty_count) || !read_int(edge_count)) return 2;
    if (empty_count < 0 || empty_count > size || edge_count < 0) return 2;
    Cells edges(static_cast<std::size_t>(edge_count));
    for (auto& edge : edges) {
      long long raw = 0;
      if (!read_int(raw)) return 2;
      if (raw <= 0 || static_cast<unsigned long long>(raw) > full) return 2;
      edge = static_cast<Mask>(raw);
    }
    if (!read_int(cell)) return 2;
    std::string mode;
    if (!(std::cin >> mode)) return 2;
    if (mode != "all" && mode != "one") return 2;

    const Cells canon = normalize(edges);
    const Mask active = union_of(canon);
    if (cell < 0 || cell >= 32 || !(active >> cell & 1)) return 2;

    search.reset_budget();
    bool ok = true;
    const int depth = search.refutation_depth(static_cast<int>(empty_count), canon,
                                              static_cast<int>(cell), ok);
    if (!ok) {
      std::cout << "budget\n";
      std::cout.flush();
      continue;
    }

    int refuted = 0;
    Mask unrefuted = 0;
    for (int bit = 0; bit < 32; ++bit) {
      if (!(active >> bit & 1)) continue;
      if (mode == "one" && bit != static_cast<int>(cell)) continue;
      bool cell_ok = true;
      const int cell_depth =
          search.refutation_depth(static_cast<int>(empty_count), canon, bit, cell_ok);
      if (cell_depth != kUnrefuted) {
        ++refuted;
      } else {
        unrefuted |= Mask{1} << bit;
      }
      if (!cell_ok) ok = false;
    }
    if (!ok) {
      std::cout << "budget\n";
    } else {
      std::cout << depth << ' ' << refuted << ' ' << __builtin_popcount(active) << ' '
                << unrefuted << '\n';
    }
    std::cout.flush();
  }
  return std::cin.eof() || std::cin.good() ? 0 : 2;
}
