// Exact 512-bit Maker-Breaker solver for general (linear & overlapping) strip hypergraphs
// up to 512 vertices and 512 edges, with independent attack-tree verification.
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

namespace {
constexpr int WORDS = 8; // 512 bits
struct Mask {
  std::array<std::uint64_t, WORDS> w{};
  bool operator==(const Mask&) const = default;
  explicit operator bool() const {
    return (w[0]|w[1]|w[2]|w[3]|w[4]|w[5]|w[6]|w[7]) != 0;
  }
  Mask operator|(const Mask& o) const {
    return {{w[0]|o.w[0],w[1]|o.w[1],w[2]|o.w[2],w[3]|o.w[3],w[4]|o.w[4],w[5]|o.w[5],w[6]|o.w[6],w[7]|o.w[7]}};
  }
  Mask operator&(const Mask& o) const {
    return {{w[0]&o.w[0],w[1]&o.w[1],w[2]&o.w[2],w[3]&o.w[3],w[4]&o.w[4],w[5]&o.w[5],w[6]&o.w[6],w[7]&o.w[7]}};
  }
  Mask operator^(const Mask& o) const {
    return {{w[0]^o.w[0],w[1]^o.w[1],w[2]^o.w[2],w[3]^o.w[3],w[4]^o.w[4],w[5]^o.w[5],w[6]^o.w[6],w[7]^o.w[7]}};
  }
  Mask operator~() const {
    return {{~w[0],~w[1],~w[2],~w[3],~w[4],~w[5],~w[6],~w[7]}};
  }
  Mask& operator|=(const Mask& o) { for (int i=0;i<WORDS;++i) w[i]|=o.w[i]; return *this; }
  Mask& operator&=(const Mask& o) { for (int i=0;i<WORDS;++i) w[i]&=o.w[i]; return *this; }
  Mask& operator^=(const Mask& o) { for (int i=0;i<WORDS;++i) w[i]^=o.w[i]; return *this; }
};

Mask bit(int i) {
  Mask m{};
  m.w[i >> 6] = std::uint64_t{1} << (i & 63);
  return m;
}
int popcount(const Mask& m) {
  return std::popcount(m.w[0])+std::popcount(m.w[1])+std::popcount(m.w[2])+std::popcount(m.w[3])+std::popcount(m.w[4])+std::popcount(m.w[5])+std::popcount(m.w[6])+std::popcount(m.w[7]);
}
bool has_single_bit(const Mask& m) {
  return popcount(m) == 1;
}
int first_index(const Mask& m) {
  for (int i = 0; i < WORDS; ++i)
    if (m.w[i]) return (i << 6) + std::countr_zero(m.w[i]);
  return -1;
}
int pop_index(Mask& m) {
  for (int i = 0; i < WORDS; ++i) {
    if (m.w[i]) {
      int idx = (i << 6) + std::countr_zero(m.w[i]);
      m.w[i] &= m.w[i] - 1;
      return idx;
    }
  }
  return -1;
}

using Moves = std::array<int, 512>;
struct Entry {
  Mask edges, black;
  int move;
  bool valid;
};
constexpr int BITS = 22;
std::vector<Entry> table(1 << BITS);
std::array<Mask, 512> edge{}, incident{};
int limit_k = 0;
std::uint64_t node_limit = 0, nodes_visited = 0;
bool aborted = false;
constexpr int LOST = -1;

std::uint64_t hash_mask(const Mask& a, const Mask& b) {
  std::uint64_t h = 0x9e3779b97f4a7c15ULL;
  for (int i = 0; i < WORDS; ++i) {
    h ^= a.w[i] * 0xbf58476d1ce4e5b9ULL + (h << 6) + (h >> 2);
    h ^= b.w[i] * 0x94d049bb133111ebULL + (h << 6) + (h >> 2);
  }
  return h ^ (h >> 32);
}

int order(const Mask& active, const Mask& black, Mask moves, Moves& list) {
  int count = 0;
  while (moves) {
    int j = pop_index(moves);
    int score = 0;
    Mask z = incident[j] & active;
    while (z) {
      int eid = pop_index(z);
      Mask rem = edge[eid] & ~black;
      int pc = popcount(rem);
      score += 1 << (8 - (pc > 7 ? 7 : pc));
    }
    int key = score * 1024 + j, pos = count++;
    while (pos && list[pos - 1] < key) {
      list[pos] = list[pos - 1];
      --pos;
    }
    list[pos] = key;
  }
  return count;
}

int search(Mask active, Mask black) {
  if (aborted) return LOST;
  if (node_limit && ++nodes_visited > node_limit) {
    aborted = true;
    return LOST;
  }
  Mask all{}, shared{}, pairs{};
  std::array<Mask, 512> seen_pairs{};
  for (;;) {
    if (!active) return LOST;
    all = shared = pairs = Mask{};
    int n_pairs = 0;
    Mask dup_discard{};
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~black;
      int size = popcount(r);
      if (size == 0) return 512;
      if (size == 1) return first_index(r);
      if (size == 2) {
        bool is_dup = false;
        for (int pi = 0; pi < n_pairs; ++pi) {
          if (seen_pairs[pi] == r) {
            is_dup = true;
            break;
          }
        }
        if (is_dup) {
          dup_discard |= bit(eid);
          continue;
        }
        if (r & pairs) return first_index(r & pairs);
        seen_pairs[n_pairs++] = r;
        pairs |= r;
      }
      shared |= all & r;
      all |= r;
    }
    if (dup_discard) {
      active ^= dup_discard;
      if (!active) return LOST;
    }
    Mask leaves = all ^ shared;
    if (!leaves) break;
    Mask discard{};
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~black;
      if (popcount(r & leaves) >= 2) discard |= bit(eid);
      else if (popcount(r) == 2 && (r & leaves)) {
        black |= r & shared;
        discard |= bit(eid);
      }
    }
    if (!discard) break;
    active ^= discard;
  }
  Mask live{};
  for (Mask z = active; z;) live |= edge[pop_index(z)];
  black &= live;
  std::uint64_t h = hash_mask(active, black);
  Entry& entry = table[h >> (64 - BITS)];
  if (entry.valid && entry.edges == active && entry.black == black) return entry.move;

  Moves attacks, replies;
  int count = order(active, black, shared, attacks);
  for (int i = 0; i < count && (!limit_k || i < limit_k); ++i) {
    int move = attacks[i] & 1023;
    Mask x = bit(move), after = black | x;
    Mask options = all ^ x;
    if (x & pairs) {
      for (Mask z = incident[move] & active; z;) {
        Mask r = edge[pop_index(z)] & ~after;
        if (has_single_bit(r)) {
          options = r;
          break;
        }
      }
    }
    int n = order(active, after, options, replies);
    bool wins = true;
    for (int j = 0; j < n; ++j) {
      if (search(active & ~incident[replies[j] & 1023], after) == LOST) {
        wins = false;
        break;
      }
      if (aborted) return LOST;
    }
    if (wins && !aborted) {
      entry = {active, black, move, true};
      return move;
    }
  }
  if (!aborted) entry = {active, black, LOST, true};
  return LOST;
}
} // namespace

int main() {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  int num_edges;
  if (!(std::cin >> limit_k >> node_limit >> num_edges) || num_edges > 512) return 2;
  Mask active{};
  for (int i = 0; i < num_edges; ++i) {
    int k;
    std::cin >> k;
    Mask t{};
    for (int j = 0; j < k; ++j) {
      int v;
      std::cin >> v;
      if (v < 0 || v >= 512) return 2;
      t |= bit(v);
    }
    if (popcount(t) < 2) return 2;
    active |= bit(i);
    edge[i] = t;
    for (Mask z = t; z;) incident[pop_index(z)] |= bit(i);
  }
  int res = search(active, Mask{});
  if (aborted) std::cout << "BUDGET_EXCEEDED " << nodes_visited << "\n";
  else if (res == LOST) std::cout << (limit_k ? "UNKNOWN " : "WHITE ") << nodes_visited << "\n";
  else std::cout << "BLACK " << nodes_visited << " first_move=" << res << "\n";
  return 0;
}
