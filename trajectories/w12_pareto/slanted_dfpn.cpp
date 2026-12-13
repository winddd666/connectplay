// Exact 512-bit Maker-Breaker DFPN Solver with Forced-Reduction + Proof-Zone Pruning
// and verified bottom-up (B, F) attack DAG emission.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <limits>
#include <map>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
constexpr int WORDS = 8; // 512 bits
constexpr std::uint32_t INF = 1000000000u;

struct Mask {
  std::array<std::uint64_t, WORDS> w{};
  bool operator==(const Mask&) const = default;
  bool operator<(const Mask& o) const { return w < o.w; }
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

inline Mask bit(int i) {
  Mask m{};
  m.w[i >> 6] = std::uint64_t{1} << (i & 63);
  return m;
}
inline int popcount(const Mask& m) {
  return std::popcount(m.w[0])+std::popcount(m.w[1])+std::popcount(m.w[2])+std::popcount(m.w[3])
       + std::popcount(m.w[4])+std::popcount(m.w[5])+std::popcount(m.w[6])+std::popcount(m.w[7]);
}
inline bool has_single_bit(const Mask& m) { return popcount(m) == 1; }
inline int first_index(const Mask& m) {
  for (int i = 0; i < WORDS; ++i)
    if (m.w[i]) return (i << 6) + std::countr_zero(m.w[i]);
  return -1;
}
inline int pop_index(Mask& m) {
  for (int i = 0; i < WORDS; ++i) {
    if (m.w[i]) {
      int idx = (i << 6) + std::countr_zero(m.w[i]);
      m.w[i] &= m.w[i] - 1;
      return idx;
    }
  }
  return -1;
}

inline std::uint32_t sadd(std::uint32_t a, std::uint32_t b) {
  std::uint64_t s = std::uint64_t(a) + std::uint64_t(b);
  return s >= INF ? INF : static_cast<std::uint32_t>(s);
}

inline std::uint64_t hash_mask(const Mask& a, const Mask& b) {
  std::uint64_t h = 0x9e3779b97f4a7c15ULL;
  for (int i = 0; i < WORDS; ++i) {
    h ^= a.w[i] * 0xbf58476d1ce4e5b9ULL + (h << 6) + (h >> 2);
    h ^= b.w[i] * 0x94d049bb133111ebULL + (h << 6) + (h >> 2);
  }
  return h ^ (h >> 32);
}

struct TTEntry {
  Mask edges, black, zone;
  std::uint32_t pn = 1, dn = 1;
  int move = -1;
  std::uint16_t gen = 0;
};

constexpr int TT_BITS = 19; // 512K entries (~100MB)
std::vector<TTEntry> tt(1 << TT_BITS);
std::uint16_t cur_gen = 1;

// Separate persistent proof table so proved winning moves are never overwritten by TT collisions
struct ProofInfo {
  int move;
  Mask zone;
};
struct StateKeyHash {
  std::size_t operator()(const std::pair<Mask, Mask>& p) const noexcept {
    return static_cast<std::size_t>(hash_mask(p.first, p.second));
  }
};
std::unordered_map<std::pair<Mask, Mask>, ProofInfo, StateKeyHash> proof_table;

std::array<Mask, 512> edge{}, incident{};
int limit_k = 0;
std::uint64_t node_limit = 0, nodes_visited = 0;
bool aborted = false;
int max_vertex_id = 12;

struct Reduced {
  Mask active, black, all, shared, pairs, forced_zone;
  int status; // 0 = ongoing, 1 = BLACK immediate (win_move set), -1 = WHITE immediate
  int win_move;
  Mask win_zone;
};

// Reduce position (exact equivalence). If extract=true, stop at first forced leaf-pair instead of absorbing it.
Reduced reduce_pos(Mask active, Mask black, bool extract = false) {
  Reduced res{};
  Mask forced_zone{};
  std::array<Mask, 512> seen_pairs{};
  std::array<int, 512> seen_eids{};

  for (;;) {
    if (!active) {
      res.status = -1;
      return res;
    }
    Mask all{}, shared{}, pairs{};
    int n_pairs = 0;
    Mask dup_discard{};
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~black;
      int sz = popcount(r);
      if (sz == 0) {
        res.status = 1;
        res.win_move = 512;
        res.win_zone = forced_zone | edge[eid];
        return res;
      }
      if (sz == 1) {
        res.status = 1;
        res.win_move = first_index(r);
        res.win_zone = forced_zone | edge[eid];
        return res;
      }
      if (sz == 2) {
        bool is_dup = false;
        for (int pi = 0; pi < n_pairs; ++pi) {
          if (seen_pairs[pi] == r) { is_dup = true; break; }
        }
        if (is_dup) { dup_discard |= bit(eid); continue; }
        if (r & pairs) {
          int v = first_index(r & pairs);
          Mask z2 = edge[eid];
          for (int pi = 0; pi < n_pairs; ++pi)
            if (seen_pairs[pi] & bit(v)) { z2 |= edge[seen_eids[pi]]; break; }
          res.status = 1;
          res.win_move = v;
          res.win_zone = forced_zone | z2;
          return res;
        }
        seen_pairs[n_pairs] = r;
        seen_eids[n_pairs++] = eid;
        pairs |= r;
      }
      shared |= all & r;
      all |= r;
    }
    if (dup_discard) {
      active ^= dup_discard;
      if (!active) { res.status = -1; return res; }
    }
    Mask leaves = all ^ shared;
    if (!leaves) {
      res.all = all; res.shared = shared; res.pairs = pairs;
      break;
    }
    Mask discard{};
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~black;
      if (popcount(r & leaves) >= 2) discard |= bit(eid);
      else if (popcount(r) == 2 && (r & leaves)) {
        if (extract) {
          res.status = 1;
          res.win_move = first_index(r & shared);
          res.win_zone = forced_zone | edge[eid];
          return res;
        }
        black |= r & shared;
        forced_zone |= edge[eid];
        discard |= bit(eid);
      }
    }
    if (!discard) {
      res.all = all; res.shared = shared; res.pairs = pairs;
      break;
    }
    active ^= discard;
  }

  Mask live{};
  for (Mask z = active; z;) live |= edge[pop_index(z)];
  black &= live;

  res.active = active;
  res.black = black;
  res.forced_zone = forced_zone;
  res.status = 0;
  return res;
}

int order_moves(const Mask& active, const Mask& black, Mask moves, std::array<int, 512>& list) {
  int count = 0;
  int center = max_vertex_id / 2;
  std::array<std::int64_t, 512> keys;
  while (moves) {
    int j = pop_index(moves);
    std::int64_t score = 0;
    for (Mask z = incident[j] & active; z;) {
      int eid = pop_index(z);
      Mask rem = edge[eid] & ~black;
      int pc = popcount(rem);
      int w = 1 << (11 - (pc > 8 ? 8 : pc));
      if (edge[eid] & black) w *= 3; // strongly prioritize continuing existing threats!
      score += w;
    }
    int dist = j > center ? (j - center) : (center - j);
    std::int64_t key = (score << 20) + ((1024 - dist) << 10) + j;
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

TTEntry* tt_lookup(const Mask& active, const Mask& black) {
  std::uint64_t h = hash_mask(active, black);
  TTEntry& e = tt[h >> (64 - TT_BITS)];
  if (e.gen == cur_gen && e.edges == active && e.black == black) return &e;
  return nullptr;
}

void tt_store(const Mask& active, const Mask& black, std::uint32_t pn, std::uint32_t dn, int move, const Mask& zone) {
  std::uint64_t h = hash_mask(active, black);
  TTEntry& e = tt[h >> (64 - TT_BITS)];
  e.edges = active;
  e.black = black;
  e.zone = zone;
  e.pn = pn;
  e.dn = dn;
  e.move = move;
  e.gen = cur_gen;
  if (pn == 0 && move >= 0) {
    proof_table[{active, black}] = {move, zone};
  }
}

struct Val {
  std::uint32_t pn, dn;
  Mask zone;
  int move;
};

// Look up (pn, dn) for a Black-to-move raw state (calls reduce_pos first)
Val eval_black_shallow(const Mask& raw_active, const Mask& raw_black) {
  auto red = reduce_pos(raw_active, raw_black, false);
  if (red.status == 1) return {0, INF, red.win_zone, red.win_move};
  if (red.status == -1) return {INF, 0, Mask{}, -1};
  if (auto it = proof_table.find({red.active, red.black}); it != proof_table.end()) {
    return {0, INF, red.forced_zone | it->second.zone, it->second.move};
  }
  if (TTEntry* e = tt_lookup(red.active, red.black)) {
    return {e->pn, e->dn, e->pn == 0 ? (red.forced_zone | e->zone) : Mask{}, e->move};
  }
  return {1, 1, Mask{}, -1};
}

// Forward declaration
Val mid_black(const Mask& raw_active, const Mask& raw_black, std::uint32_t th_pn, std::uint32_t th_dn);

// Evaluate AND node: Black just played `move`, White must reply in `rem_opts`.
// Uses Proof-Zone Pruning dynamically inside the loop!
Val mid_white(const Mask& active, const Mask& after, Mask rem_opts, Mask base_zone,
              std::uint32_t th_pn, std::uint32_t th_dn) {
  // Build reply list
  std::array<int, 512> replies;
  int n_rep = order_moves(active, after, rem_opts, replies);
  // Track which replies are still active (bitmask of remaining reply vertices)
  Mask live_opts = rem_opts;
  Mask union_zone = base_zone;

  for (;;) {
    if (aborted) return {1, 1, Mask{}, -1};
    std::uint32_t sum_pn = 0;
    std::uint32_t min_dn = INF;
    std::uint32_t second_dn = INF;
    int best_y = -1;
    std::uint32_t best_y_pn = 0, best_y_dn = INF;

    bool pruned_any = false;
    for (int i = 0; i < n_rep; ++i) {
      int y = replies[i];
      if (!(live_opts & bit(y))) continue;
      Val v = eval_black_shallow(active & ~incident[y], after);
      if (v.pn == 0) {
        // Proof-Zone Pruning!
        live_opts &= v.zone & ~bit(y);
        union_zone |= v.zone;
        pruned_any = true;
        continue;
      }
      if (v.dn == 0) {
        return {INF, 0, Mask{}, -1};
      }
      sum_pn = sadd(sum_pn, v.pn);
      if (v.dn < min_dn) {
        second_dn = min_dn;
        min_dn = v.dn;
        best_y = y;
        best_y_pn = v.pn;
        best_y_dn = v.dn;
      } else if (v.dn < second_dn) {
        second_dn = v.dn;
      }
    }
    if (!live_opts) {
      return {0, INF, union_zone, -1};
    }
    if (pruned_any) continue; // recompute exact sum_pn/min_dn after pruning!

    if (sum_pn >= th_pn || min_dn >= th_dn) {
      return {sum_pn, min_dn, Mask{}, -1};
    }

    // Expand best_y (smallest dn)
    std::uint32_t child_th_pn = (th_pn >= INF) ? INF : (th_pn - sum_pn + best_y_pn);
    std::uint32_t child_th_dn = std::min(th_dn, sadd(second_dn, 1));
    Val cv = mid_black(active & ~incident[best_y], after, child_th_pn, child_th_dn);
    if (cv.pn == 0) {
      live_opts &= cv.zone & ~bit(best_y);
      union_zone |= cv.zone;
    } else if (cv.dn == 0) {
      return {INF, 0, Mask{}, -1};
    }
  }
}

// DFPN OR node: Black to move
Val mid_black(const Mask& raw_active, const Mask& raw_black, std::uint32_t th_pn, std::uint32_t th_dn) {
  if (aborted) return {1, 1, Mask{}, -1};
  auto red = reduce_pos(raw_active, raw_black, false);
  if (red.status == 1) return {0, INF, red.win_zone, red.win_move};
  if (red.status == -1) return {INF, 0, Mask{}, -1};

  if (auto it = proof_table.find({red.active, red.black}); it != proof_table.end()) {
    return {0, INF, red.forced_zone | it->second.zone, it->second.move};
  }
  if (TTEntry* e = tt_lookup(red.active, red.black)) {
    if (e->pn == 0) return {0, INF, red.forced_zone | e->zone, e->move};
    if (e->dn == 0) return {INF, 0, Mask{}, -1};
    if (e->pn >= th_pn || e->dn >= th_dn) return {e->pn, e->dn, Mask{}, e->move};
  }

  if (node_limit && ++nodes_visited > node_limit) {
    aborted = true;
    return {1, 1, Mask{}, -1};
  }

  std::array<int, 512> attacks;
  int count = order_moves(red.active, red.black, red.shared, attacks);
  if (limit_k && count > limit_k) count = limit_k;

  // Precompute per-move reply masks (forced pair -> single reply!)
  struct MoveInfo {
    int move;
    Mask rem_opts;
    Mask base_zone;
    std::uint32_t pn, dn;
  };
  std::vector<MoveInfo> children;
  children.reserve(count);
  for (int i = 0; i < count; ++i) {
    int m = attacks[i];
    Mask x = bit(m);
    Mask after = red.black | x;
    Mask rem_opts = red.all ^ x;
    Mask base_zone = x;
    if (x & red.pairs) {
      for (Mask z = incident[m] & red.active; z;) {
        int eid = pop_index(z);
        Mask r = edge[eid] & ~after;
        if (has_single_bit(r)) {
          rem_opts = r;
          base_zone |= edge[eid];
          break;
        }
      }
    }
    children.push_back({m, rem_opts, base_zone, 1, 1});
  }

  // Initial shallow evaluation of each Black move (AND child)
  // Note: for a forced move (1 reply), shallow eval checks the single child directly!
  auto eval_move_shallow = [&](MoveInfo& ch) -> Val {
    Mask after = red.black | bit(ch.move);
    if (has_single_bit(ch.rem_opts)) {
      int y = first_index(ch.rem_opts);
      Val v = eval_black_shallow(red.active & ~incident[y], after);
      if (v.pn == 0) return {0, INF, ch.base_zone | v.zone, ch.move};
      return {v.pn, v.dn, Mask{}, ch.move};
    }
    std::uint32_t sum_pn = 0;
    std::uint32_t min_dn = INF;
    Mask live = ch.rem_opts;
    Mask uz = ch.base_zone;
    Mask scan = live;
    while (scan) {
      int y = pop_index(scan);
      if (!(live & bit(y))) continue;
      Val v = eval_black_shallow(red.active & ~incident[y], after);
      if (v.pn == 0) {
        live &= v.zone & ~bit(y);
        uz |= v.zone;
        continue;
      }
      if (v.dn == 0) return {INF, 0, Mask{}, -1};
      sum_pn = sadd(sum_pn, v.pn);
      if (v.dn < min_dn) min_dn = v.dn;
    }
    ch.rem_opts = live;
    ch.base_zone = uz;
    if (!live) return {0, INF, uz, ch.move};
    return {sum_pn, min_dn, Mask{}, ch.move};
  };

  for (;;) {
    if (aborted) return {1, 1, Mask{}, -1};
    std::uint32_t min_pn = INF, second_pn = INF, sum_dn = 0;
    int best_i = -1;

    for (int i = 0; i < static_cast<int>(children.size()); ++i) {
      Val v = eval_move_shallow(children[i]);
      children[i].pn = v.pn;
      children[i].dn = v.dn;
      if (v.pn == 0) {
        tt_store(red.active, red.black, 0, INF, children[i].move, v.zone);
        return {0, INF, red.forced_zone | v.zone, children[i].move};
      }
      if (v.dn == 0) continue;
      sum_dn = sadd(sum_dn, v.dn);
      if (v.pn < min_pn) {
        second_pn = min_pn;
        min_pn = v.pn;
        best_i = i;
      } else if (v.pn < second_pn) {
        second_pn = v.pn;
      }
    }

    if (best_i < 0) {
      tt_store(red.active, red.black, INF, 0, -1, Mask{});
      return {INF, 0, Mask{}, -1};
    }

    if (min_pn >= th_pn || sum_dn >= th_dn) {
      tt_store(red.active, red.black, min_pn, sum_dn, children[best_i].move, Mask{});
      return {min_pn, sum_dn, Mask{}, children[best_i].move};
    }

    // Store current intermediate bounds before descending (prevents cycles/thrashing)
    tt_store(red.active, red.black, min_pn, sum_dn, children[best_i].move, Mask{});

    auto& ch = children[best_i];
    std::uint32_t child_th_pn = std::min(th_pn, sadd(second_pn, 1));
    std::uint32_t child_th_dn = (th_dn >= INF) ? INF : (th_dn - sum_dn + ch.dn);
    Mask after = red.black | bit(ch.move);
    Val cv;
    if (has_single_bit(ch.rem_opts)) {
      int y = first_index(ch.rem_opts);
      cv = mid_black(red.active & ~incident[y], after, child_th_pn, child_th_dn);
      if (cv.pn == 0) {
        Mask z = ch.base_zone | cv.zone;
        tt_store(red.active, red.black, 0, INF, ch.move, z);
        return {0, INF, red.forced_zone | z, ch.move};
      }
    } else {
      cv = mid_white(red.active, after, ch.rem_opts, ch.base_zone, child_th_pn, child_th_dn);
      if (cv.pn == 0) {
        tt_store(red.active, red.black, 0, INF, ch.move, cv.zone);
        return {0, INF, red.forced_zone | cv.zone, ch.move};
      }
    }
  }
}

// Extract verified bottom-up DAG using proof_table (with fallback mini-DFPN if needed)
struct Plan {
  Mask cells;
  int id;
};
std::map<std::pair<Mask, Mask>, Plan> plans;
std::map<std::vector<int>, int> rows;

int get_proved_move(Mask active, Mask black) {
  auto red = reduce_pos(active, black, true);
  if (red.status == 1) return red.win_move;
  if (red.status == -1) throw std::logic_error("lost position in prove()");
  auto it = proof_table.find({red.active, red.black});
  if (it != proof_table.end()) return it->second.move;
  // Re-prove locally if an un-cached forced-pair substate is reached during extraction
  bool saved_aborted = aborted;
  std::uint64_t saved_lim = node_limit;
  aborted = false;
  node_limit = 0;
  Val v = mid_black(red.active, red.black, INF, INF);
  aborted = saved_aborted;
  node_limit = saved_lim;
  if (v.pn != 0 || v.move < 0) throw std::logic_error("failed re-prove in prove()");
  return v.move;
}

Plan prove(Mask active, Mask black) {
  Mask live{};
  for (Mask z = active; z;) live |= edge[pop_index(z)];
  black &= live;
  auto key = std::make_pair(active, black);
  if (auto it = plans.find(key); it != plans.end()) return it->second;

  int move = get_proved_move(active, black);
  if (move < 0 || move >= 512) throw std::logic_error("invalid move in prove()");
  Mask x = bit(move), after = black | x, cells = x;
  std::vector<int> row{move};
  for (Mask z = incident[move] & active; z;) {
    int id = pop_index(z);
    if (!(edge[id] & ~after)) {
      row.push_back(-1 - id);
      break;
    }
  }
  if (row.size() == 1) {
    Mask common = live & ~after;
    while (common) {
      std::array<int, 512> replies;
      order_moves(active, after, common, replies);
      int y = replies[0];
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
  int emit_proof, num_edges;
  while (std::cin >> label >> limit_k >> node_limit >> emit_proof >> num_edges) {
    if (num_edges > 512) return 2;
    ++cur_gen;
    if (cur_gen == 0) {
      cur_gen = 1;
      for (auto& e : tt) e.gen = 0;
    }
    nodes_visited = 0;
    aborted = false;
    proof_table.clear();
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
        t |= bit(v);
        if (v + 1 > max_vertex_id) max_vertex_id = v + 1;
      }
      active |= bit(i);
      edge[i] = t;
      for (Mask z = t; z;) incident[pop_index(z)] |= bit(i);
    }
    Val v = mid_black(active, Mask{}, INF, INF);
    if (aborted) {
      std::cout << label << " BUDGET_EXCEEDED " << nodes_visited
                << " pn=" << v.pn << " dn=" << v.dn << "\n" << std::flush;
    } else if (v.pn == 0) {
      std::cout << label << " BLACK " << nodes_visited << " first_move=" << v.move
                << " zone_cells=" << popcount(v.zone) << "\n" << std::flush;
      if (emit_proof) prove(active, Mask{});
    } else {
      std::cout << label << (limit_k ? " UNKNOWN " : " WHITE ") << nodes_visited << "\n" << std::flush;
    }
  }
  return 0;
}
