// Connected-Cluster 768-bit Maker-Breaker Tactical Black Attack Solver:
// - Restricts Black (after ply 0) to vertices in active edges that ALREADY contain >=1 Black stone
//   (or within max_jumps=0/1 quiet jumps), preventing useless wandering on large open windows L=8..24!
// - 100% SOUND for BLACK wins (emits independently verifiable bottom-up (B, F) attack DAG).
// - Includes Monotone Proof-Zone Pruning, O(V) best White reply, and size-2 superset elimination.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
constexpr int WORDS = 12; // 768 bits
constexpr int MAX_BITS = WORDS * 64;

struct Mask {
  std::array<std::uint64_t, WORDS> w{};
  bool operator==(const Mask&) const = default;
  bool operator<(const Mask& o) const { return w < o.w; }
  explicit operator bool() const {
    std::uint64_t acc = 0;
    for (int i = 0; i < WORDS; ++i) acc |= w[i];
    return acc != 0;
  }
  Mask operator|(const Mask& o) const { Mask r; for (int i=0;i<WORDS;++i) r.w[i]=w[i]|o.w[i]; return r; }
  Mask operator&(const Mask& o) const { Mask r; for (int i=0;i<WORDS;++i) r.w[i]=w[i]&o.w[i]; return r; }
  Mask operator^(const Mask& o) const { Mask r; for (int i=0;i<WORDS;++i) r.w[i]=w[i]^o.w[i]; return r; }
  Mask operator~() const { Mask r; for (int i=0;i<WORDS;++i) r.w[i]=~w[i]; return r; }
  Mask& operator|=(const Mask& o) { for (int i=0;i<WORDS;++i) w[i]|=o.w[i]; return *this; }
  Mask& operator&=(const Mask& o) { for (int i=0;i<WORDS;++i) w[i]&=o.w[i]; return *this; }
  Mask& operator^=(const Mask& o) { for (int i=0;i<WORDS;++i) w[i]^=o.w[i]; return *this; }
};

inline Mask bit(int i) { Mask m{}; m.w[i >> 6] = std::uint64_t{1} << (i & 63); return m; }
inline int popcount(const Mask& m) { int c=0; for (int i=0;i<WORDS;++i) c+=std::popcount(m.w[i]); return c; }
inline bool has_single_bit(const Mask& m) { return popcount(m) == 1; }
inline int first_index(const Mask& m) {
  for (int i=0;i<WORDS;++i) if (m.w[i]) return (i<<6)+std::countr_zero(m.w[i]);
  return -1;
}
inline int pop_index(Mask& m) {
  for (int i=0;i<WORDS;++i) if (m.w[i]) { int idx=(i<<6)+std::countr_zero(m.w[i]); m.w[i]&=m.w[i]-1; return idx; }
  return -1;
}

using Moves = std::array<int, MAX_BITS>;
struct Entry { Mask edges, black, zone; int move; std::uint16_t gen; };
constexpr int BITS = 19; // 512K entries (~150MB)
std::vector<Entry> table(1 << BITS);
std::uint16_t cur_gen = 1;

std::array<Mask, MAX_BITS> edge{}, incident{};
int limit_k = 0;
int conn_mode = 1; // 0=unrestricted, 1=touch_black_edge, 2=forcing_or_touch_black_edge
int max_depth = 30;
std::uint64_t node_limit = 0, nodes_visited = 0;
bool aborted = false;
constexpr int LOST = -1;
int max_vertex_id = 64, center_vertex = 32;

inline std::uint64_t hash_mask(const Mask& a, const Mask& b) {
  std::uint64_t h = 0x9e3779b97f4a7c15ULL;
  for (int i = 0; i < WORDS; ++i) {
    if (a.w[i]) h ^= a.w[i] * 0xbf58476d1ce4e5b9ULL + (h << 6) + (h >> 2);
    if (b.w[i]) h ^= b.w[i] * 0x94d049bb133111ebULL + (h << 6) + (h >> 2);
  }
  return h ^ (h >> 32);
}

inline std::int64_t score_vertex(const Mask& active, const Mask& black, int j) {
  std::int64_t score = 0;
  for (Mask z = incident[j] & active; z;) {
    int eid = pop_index(z);
    Mask rem = edge[eid] & ~black;
    int pc = popcount(rem);
    int w = 1 << (11 - (pc > 8 ? 8 : pc));
    if (edge[eid] & black) w += w / 2;
    score += w;
  }
  int dist = j > center_vertex ? (j - center_vertex) : (center_vertex - j);
  return (score << 20) + ((2048 - dist) << 10) + j;
}

int order_black(const Mask& active, const Mask& black, Mask moves, Moves& list) {
  int count = 0;
  std::array<std::int64_t, MAX_BITS> keys;
  while (moves) {
    int j = pop_index(moves);
    std::int64_t key = score_vertex(active, black, j);
    int pos = count++;
    while (pos && keys[pos - 1] < key) {
      keys[pos] = keys[pos - 1];
      list[pos] = list[pos - 1];
      --pos;
    }
    keys[pos] = key;
    list[pos] = j;
  }
  return count;
}

int best_white_reply(const Mask& active, const Mask& black, Mask moves) {
  int best_v = -1;
  std::int64_t best_k = -1;
  while (moves) {
    int j = pop_index(moves);
    std::int64_t k = score_vertex(active, black, j);
    if (k > best_k) { best_k = k; best_v = j; }
  }
  return best_v;
}

int search(Mask active, Mask black, Mask& out_zone, int depth, bool extract = false) {
  if (!extract) {
    if (aborted) return LOST;
    if (node_limit && ++nodes_visited > node_limit) { aborted = true; return LOST; }
    if (max_depth && depth > max_depth) return LOST;
  }
  Mask all{}, shared{}, pairs{};
  Mask forced_zone{};
  std::array<Mask, MAX_BITS> seen_pairs{};
  std::array<int, MAX_BITS> seen_eids{};
  for (;;) {
    if (!active) return LOST;
    all = shared = pairs = Mask{};
    int n_pairs = 0;
    Mask dup_discard{};
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~black;
      int size = popcount(r);
      if (size == 0) { out_zone = forced_zone | edge[eid]; return MAX_BITS; }
      if (size == 1) { out_zone = forced_zone | edge[eid]; return first_index(r); }
      if (size == 2) {
        bool is_dup = false;
        for (int pi = 0; pi < n_pairs; ++pi) if (seen_pairs[pi] == r) { is_dup = true; break; }
        if (is_dup) { dup_discard |= bit(eid); continue; }
        if (r & pairs) {
          int v = first_index(r & pairs);
          Mask z2 = edge[eid];
          for (int pi = 0; pi < n_pairs; ++pi)
            if (seen_pairs[pi] & bit(v)) { z2 |= edge[seen_eids[pi]]; break; }
          out_zone = forced_zone | z2;
          return v;
        }
        seen_pairs[n_pairs] = r;
        seen_eids[n_pairs++] = eid;
        pairs |= r;
      }
      shared |= all & r;
      all |= r;
    }
    if (dup_discard) { active ^= dup_discard; if (!active) return LOST; }
    Mask leaves = all ^ shared;
    if (!leaves) break;
    Mask discard{};
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~black;
      if (popcount(r & leaves) >= 2) discard |= bit(eid);
      else if (popcount(r) == 2 && (r & leaves)) {
        if (extract) { out_zone = forced_zone | edge[eid]; return first_index(r & shared); }
        black |= r & shared;
        forced_zone |= edge[eid];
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
  if (entry.gen == cur_gen && entry.edges == active && entry.black == black) {
    if (entry.move != LOST) out_zone = forced_zone | entry.zone;
    return entry.move;
  }

  // Restrict Black candidates when conn_mode >= 1 and black is non-empty!
  Mask cands = shared;
  if (conn_mode >= 1 && static_cast<bool>(black)) {
    Mask touched{};
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      if (edge[eid] & black) touched |= (edge[eid] & ~black);
    }
    if (conn_mode == 1) {
      cands &= touched;
    } else if (conn_mode == 2) {
      // Allow vertices sharing an edge with black, OR sharing an edge with touched (2-hop) if pairs is empty
      if (static_cast<bool>(pairs)) cands &= (touched | pairs);
      else cands &= touched;
    }
    if (!cands) {
      if (!aborted) entry = {active, black, Mask{}, LOST, cur_gen};
      return LOST;
    }
  }

  Moves attacks;
  int count = order_black(active, black, cands, attacks);
  for (int i = 0; i < count && (!limit_k || i < limit_k); ++i) {
    int move = attacks[i];
    Mask x = bit(move), after = black | x;
    Mask rem_opts = all ^ x;
    Mask move_zone = x;
    if (x & pairs) {
      for (Mask z = incident[move] & active; z;) {
        int eid = pop_index(z);
        Mask r = edge[eid] & ~after;
        if (has_single_bit(r)) {
          rem_opts = r;
          move_zone |= edge[eid];
          break;
        }
      }
    }
    bool wins = true;
    while (rem_opts) {
      int y = best_white_reply(active, after, rem_opts);
      Mask child_zone{};
      if (search(active & ~incident[y], after, child_zone, depth + 1) == LOST) {
        wins = false;
        break;
      }
      if (aborted) return LOST;
      rem_opts &= child_zone & ~bit(y);
      move_zone |= child_zone;
    }
    if (wins && !aborted) {
      entry = {active, black, move_zone, move, cur_gen};
      out_zone = forced_zone | move_zone;
      return move;
    }
  }
  if (!aborted) entry = {active, black, Mask{}, LOST, cur_gen};
  return LOST;
}

struct Plan { Mask cells; int id; };
std::map<std::pair<Mask, Mask>, Plan> plans;
std::map<std::vector<int>, int> rows;

Plan prove(Mask active, Mask black) {
  Mask live{};
  for (Mask z = active; z;) live |= edge[pop_index(z)];
  black &= live;
  auto key = std::make_pair(active, black);
  if (auto it = plans.find(key); it != plans.end()) return it->second;
  Mask dummy{};
  int move = search(active, black, dummy, 0, true);
  if (move == LOST || move >= MAX_BITS) throw std::logic_error("missing attack in prove()");
  Mask x = bit(move), after = black | x, cells = x;
  std::vector<int> row{move};
  for (Mask z = incident[move] & active; z;) {
    int id = pop_index(z);
    if (!(edge[id] & ~after)) { row.push_back(-1 - id); break; }
  }
  if (row.size() == 1) {
    Mask common = live & ~after;
    while (common) {
      int y = best_white_reply(active, after, common);
      Plan child = prove(active & ~incident[y], after);
      if (child.cells & bit(y)) throw std::logic_error("illegal attack in prove()");
      common &= child.cells;
      cells |= child.cells;
      row.push_back(child.id);
    }
  }
  auto [it, added] = rows.emplace(row, static_cast<int>(rows.size()));
  if (added) {
    std::cout << "DAG " << move;
    for (size_t i = 1; i < row.size(); ++i) std::cout << " " << row[i];
    std::cout << "\n";
  }
  return plans[key] = {cells, it->second};
}
} // namespace

int main() {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  std::string label;
  int root_move, emit_proof, num_edges;
  while (std::cin >> label >> root_move >> conn_mode >> max_depth >> limit_k >> node_limit
                  >> emit_proof >> num_edges) {
    if (num_edges > MAX_BITS) return 2;
    ++cur_gen;
    nodes_visited = 0;
    aborted = false;
    plans.clear();
    rows.clear();
    max_vertex_id = 12;
    edge.fill(Mask{});
    incident.fill(Mask{});
    Mask active{};
    for (int i = 0; i < num_edges; ++i) {
      int k;
      std::cin >> k;
      Mask t{};
      for (int j = 0; j < k; ++j) {
        int v;
        std::cin >> v;
        if (v < 0 || v >= MAX_BITS) return 2;
        t |= bit(v);
        if (v + 1 > max_vertex_id) max_vertex_id = v + 1;
      }
      active |= bit(i);
      edge[i] = t;
      for (Mask z = t; z;) incident[pop_index(z)] |= bit(i);
    }
    center_vertex = (root_move >= 0) ? root_move : (max_vertex_id / 2);

    auto t0 = std::chrono::steady_clock::now();
    Mask zone{};
    int res = LOST;
    if (root_move < 0) {
      res = search(active, Mask{}, zone, 0);
    } else {
      Mask x = bit(root_move), after = x, all{};
      for (Mask z = active; z;) all |= edge[pop_index(z)];
      Mask rem_opts = all ^ x;
      bool wins = true;
      zone = x;
      while (rem_opts) {
        int y = best_white_reply(active, after, rem_opts);
        Mask cz{};
        if (search(active & ~incident[y], after, cz, 1) == LOST) { wins = false; break; }
        if (aborted) { wins = false; break; }
        rem_opts &= cz & ~bit(y);
        zone |= cz;
      }
      if (wins && !aborted) {
        res = root_move;
        std::uint64_t h = hash_mask(active, Mask{});
        table[h >> (64 - BITS)] = {active, Mask{}, zone, root_move, cur_gen};
      }
    }
    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();
    if (aborted) std::cout << label << " BUDGET_EXCEEDED " << nodes_visited << " t=" << sec << "s\n" << std::flush;
    else if (res == LOST) std::cout << label << " UNKNOWN " << nodes_visited << " t=" << sec << "s\n" << std::flush;
    else {
      std::cout << label << " BLACK " << nodes_visited << " first_move=" << res
                << " zone_cells=" << popcount(zone) << " t=" << sec << "s\n" << std::flush;
      if (emit_proof) prove(active, Mask{});
    }
  }
  return 0;
}
