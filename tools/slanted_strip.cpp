// Maker-Breaker on a linear hypergraph (rules-v1 strip projections).
// stdin: black move limit per node (0 = exact), emit proof (0/1), then edge
// masks. stdout: BLACK and optionally a proof DAG, WHITE (exact only), or
// UNKNOWN.
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <map>
#include <stdexcept>
#include <utility>
#include <vector>

namespace {
using Mask = std::uint64_t;
using Moves = std::array<int, 64>;
Mask bit(int i) { return Mask{1} << i; }
int index_of(Mask x) { return std::countr_zero(x); }
Mask pop(Mask& m) {
  Mask x = m & -m;
  m ^= x;
  return x;
}
struct Entry {
  Mask edges, black;
  int move;
};
constexpr int bits = 22;
std::array<Entry, 1 << bits> table{};
std::array<Mask, 64> edge{}, incident{};
int limit;
constexpr int lost = -1;

// Short targets first. The order only affects completeness when limit > 0.
int order(Mask active, Mask black, Mask moves, Moves& list) {
  int count = 0;
  while (moves) {
    int j = index_of(pop(moves));
    int score = 0;
    for (Mask z = incident[j] & active; z;) {
      Mask rem = edge[index_of(pop(z))] & ~black;
      score += 1 << (7 - std::popcount(rem));
    }
    int key = score * 64 + j, pos = count++;
    while (pos && list[pos - 1] < key) {
      list[pos] = list[pos - 1];
      --pos;
    }
    list[pos] = key;
  }
  return count;
}

// Return a winning Black move, or lost. At proof extraction time an already
// winning state must expose its first forced move before any reductions.
int search(Mask active, Mask black, bool extract = false) {
  Mask all, shared, pairs;
  for (;;) {
    if (!active) return lost;
    all = shared = pairs = 0;
    for (Mask z = active; z;) {
      Mask r = edge[index_of(pop(z))] & ~black;
      int size = std::popcount(r);
      // Several forced pairs may have filled an entire target in one pass.
      if (size == 0) return 64;  // Extraction plays those pairs individually.
      if (size == 1) return index_of(r);
      if (size == 2) {
        if (r & pairs) return index_of(r & pairs);
        pairs |= r;
      }
      shared |= all & r;
      all |= r;
    }
    Mask leaves = all ^ shared;
    if (!leaves) break;
    Mask discard = 0;
    for (Mask z = active; z;) {
      Mask id = pop(z), r = edge[index_of(id)] & ~black;
      // White can reserve two private cells as a disjoint pair.
      if (std::popcount(r & leaves) >= 2) discard |= id;
      // For {u,private}, Black can force u for free. Giving u to
      // Black immediately also bounds any attack from above.
      else if (std::popcount(r) == 2 && (r & leaves)) {
        if (extract) return index_of(r & shared);
        black |= r & shared;
        discard |= id;
      }
    }
    if (!discard) break;
    active ^= discard;
  }
  Mask live = 0;
  for (Mask z = active; z;) live |= edge[index_of(pop(z))];
  black &= live;
  Mask hash = active * 0x9e3779b97f4a7c15ULL + black * 0xd1b54a32d192ed03ULL;
  Entry& entry = table[hash >> (64 - bits)];
  if (entry.edges == active && entry.black == black) return entry.move;

  Moves attacks, replies;
  // A private attack is dominated by taking a shared cell on its edge.
  int count = order(active, black, shared, attacks);
  for (int i = 0; i < count && (!limit || i < limit); ++i) {
    int move = attacks[i] % 64;
    Mask x = bit(move), after = black | x;
    Mask options = all ^ x;
    if (x & pairs) {
      for (Mask z = incident[move] & active; z;) {
        Mask r = edge[index_of(pop(z))] & ~after;
        if (std::has_single_bit(r)) {
          options = r;
          break;
        }
      }
    }
    int n = order(active, after, options, replies);
    bool wins = true;
    for (int j = 0; j < n; j++) {
      if (search(active & ~incident[replies[j] % 64], after) == lost) {
        wins = false;
        break;
      }
    }
    if (wins) {
      entry = {active, black, move};
      return move;
    }
  }
  entry = {active, black, lost};
  return lost;
}

struct Plan {
  Mask cells;
  int id;
};
std::map<std::pair<Mask, Mask>, Plan> plans;
std::map<std::vector<int>, int> rows;

// One child covers every White move outside that child's future cells.
// Keep adding children until no White point can intersect all of them.
Plan prove(Mask active, Mask black) {
  Mask live = 0;
  for (Mask z = active; z;) live |= edge[index_of(pop(z))];
  black &= live;
  auto key = std::make_pair(active, black);
  if (auto it = plans.find(key); it != plans.end()) return it->second;
  int move = search(active, black, true);
  if (move == lost || move >= 64) throw std::logic_error("missing attack");
  Mask x = bit(move), after = black | x, cells = x;
  std::vector<int> row{move};
  for (Mask z = incident[move] & active; z;) {
    int id = index_of(pop(z));
    if (!(edge[id] & ~after)) {
      row.push_back(-1 - id);
      break;
    }
  }
  if (row.size() == 1) {
    Mask common = live & ~after;
    while (common) {
      Moves replies;
      order(active, after, common, replies);
      int y = replies[0] % 64;
      Plan child = prove(active & ~incident[y], after);
      if (child.cells & bit(y)) throw std::logic_error("illegal attack");
      common &= child.cells;
      cells |= child.cells;
      row.push_back(child.id);
    }
  }
  auto [it, added] = rows.emplace(row, static_cast<int>(rows.size()));
  if (added) {
    std::cout << move;
    for (size_t i = 1; i < row.size(); ++i) std::cout << " " << row[i];
    std::cout << "\n";
  }
  return plans[key] = {cells, it->second};
}
}  // namespace

int main() {
  int emit;
  if (!(std::cin >> limit >> emit) || limit < 0 || limit > 64) return 2;
  Mask active = 0, target;
  int n = 0;
  while (std::cin >> target) {
    if (n >= 64 || std::popcount(target) < 2 || std::popcount(target) > 7)
      return 2;
    for (int j = 0; j < n; ++j)
      if (std::popcount(edge[j] & target) > 1) return 2;
    active |= bit(n);
    edge[n] = target;
    while (target) incident[index_of(pop(target))] |= bit(n);
    ++n;
  }
  if (!std::cin.eof()) return 2;
  if (search(active, 0) == lost)
    std::cout << (limit ? "UNKNOWN" : "WHITE") << "\n";
  else {
    std::cout << "BLACK\n";
    if (emit) prove(active, 0);
  }
}
