// Fast 512-bit Explicit-Tree Proof-Number Search (PNS) for Maker-Breaker
// with exact forced-pair/leaf reductions, transposition cache for proved/disproved states,
// Proof-Zone Pruning, and verified bottom-up (B, F) attack DAG emission.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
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

struct StateKeyHash {
  std::size_t operator()(const std::pair<Mask, Mask>& p) const noexcept {
    return static_cast<std::size_t>(hash_mask(p.first, p.second));
  }
};
struct SolvedInfo {
  int win_move; // >= 0 if BLACK wins, -1 if WHITE wins
  Mask zone;
};
std::unordered_map<std::pair<Mask, Mask>, SolvedInfo, StateKeyHash> solved_cache;
std::unordered_map<std::pair<Mask, Mask>, int, StateKeyHash> seen_or_states;

std::array<Mask, 512> edge{}, incident{};
int limit_k = 0;
std::uint64_t node_limit = 0;
int max_vertex_id = 12;

struct Reduced {
  Mask active, black, all, shared, pairs, forced_zone;
  int status; // 0 = ongoing, 1 = BLACK, -1 = WHITE
  int win_move;
  Mask win_zone;
};

Reduced reduce_pos(Mask active, Mask black, bool extract = false) {
  Reduced res{};
  Mask forced_zone{};
  std::array<Mask, 512> seen_pairs{};
  std::array<int, 512> seen_eids{};

  for (;;) {
    if (!active) { res.status = -1; return res; }
    Mask all{}, shared{}, pairs{};
    int n_pairs = 0;
    Mask dup_discard{};
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~black;
      int sz = popcount(r);
      if (sz == 0) { res.status = 1; res.win_move = 512; res.win_zone = forced_zone | edge[eid]; return res; }
      if (sz == 1) { res.status = 1; res.win_move = first_index(r); res.win_zone = forced_zone | edge[eid]; return res; }
      if (sz == 2) {
        bool is_dup = false;
        for (int pi = 0; pi < n_pairs; ++pi) if (seen_pairs[pi] == r) { is_dup = true; break; }
        if (is_dup) { dup_discard |= bit(eid); continue; }
        if (r & pairs) {
          int v = first_index(r & pairs);
          Mask z2 = edge[eid];
          for (int pi = 0; pi < n_pairs; ++pi)
            if (seen_pairs[pi] & bit(v)) { z2 |= edge[seen_eids[pi]]; break; }
          res.status = 1; res.win_move = v; res.win_zone = forced_zone | z2; return res;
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
    if (!leaves) { res.all = all; res.shared = shared; res.pairs = pairs; break; }
    Mask discard{};
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~black;
      if (popcount(r & leaves) >= 2) discard |= bit(eid);
      else if (popcount(r) == 2 && (r & leaves)) {
        if (extract) { res.status = 1; res.win_move = first_index(r & shared); res.win_zone = forced_zone | edge[eid]; return res; }
        black |= r & shared;
        forced_zone |= edge[eid];
        discard |= bit(eid);
      }
    }
    if (!discard) { res.all = all; res.shared = shared; res.pairs = pairs; break; }
    active ^= discard;
  }

  Mask live{};
  for (Mask z = active; z;) live |= edge[pop_index(z)];
  black &= live;
  res.active = active; res.black = black; res.forced_zone = forced_zone; res.status = 0;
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
      if (edge[eid] & black) w *= 3;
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

struct Node {
  Mask active, black;
  Mask forced_zone;   // for OR node: forced_zone from reduction; for AND node: base_zone (x | pair_edge)
  Mask zone;          // valid when pn == 0
  Mask rem_opts;      // for AND node: remaining White replies not yet pruned by Proof-Zone Pruning
  int parent = -1;
  int move = -1;      // move from parent that created this node (Black move for AND, White reply for OR)
  int win_move = -1;  // winning Black move if OR node and pn == 0
  int first_child = -1;
  int num_children = 0;
  std::uint32_t pn = 1, dn = 1;
  bool is_or = true;
  bool expanded = false;
  bool pruned = false; // for OR child of an AND node: pruned by sibling's Proof-Zone!
};

std::vector<Node> tree;

int make_or_node(int parent, int white_reply, const Mask& raw_active, const Mask& raw_black) {
  int id = static_cast<int>(tree.size());
  tree.emplace_back();
  Node& n = tree[id];
  n.parent = parent;
  n.move = white_reply;
  n.is_or = true;

  auto red = reduce_pos(raw_active, raw_black, false);
  if (red.status == 1) {
    n.pn = 0; n.dn = INF; n.win_move = red.win_move; n.zone = red.win_zone; n.expanded = true;
    return id;
  }
  if (red.status == -1) {
    n.pn = INF; n.dn = 0; n.expanded = true;
    return id;
  }
  n.active = red.active;
  n.black = red.black;
  n.forced_zone = red.forced_zone;
  if (auto it = solved_cache.find({n.active, n.black}); it != solved_cache.end()) {
    if (it->second.win_move >= 0) {
      n.pn = 0; n.dn = INF; n.win_move = it->second.win_move; n.zone = n.forced_zone | it->second.zone; n.expanded = true;
    } else {
      n.pn = INF; n.dn = 0; n.expanded = true;
    }
    return id;
  }
  if (seen_or_states.find({n.active, n.black}) != seen_or_states.end()) {
    // Duplicate transposition already open in the tree: strongly deprioritize to eliminate permutation blowup!
    n.pn = 50000;
    n.dn = 50000;
    return id;
  }
  seen_or_states[{n.active, n.black}] = id;
  n.pn = 1;
  n.dn = 1;
  return id;
}

void update_node(int id) {
  Node& n = tree[id];
  if (n.is_or) {
    std::uint32_t min_pn = INF, sum_dn = 0;
    for (int i = 0; i < n.num_children; ++i) {
      const Node& ch = tree[n.first_child + i];
      if (ch.pn == 0) {
        n.pn = 0; n.dn = INF;
        n.win_move = ch.move;
        n.zone = n.forced_zone | ch.zone;
        solved_cache[{n.active, n.black}] = {n.win_move, ch.zone};
        return;
      }
      if (ch.dn == 0) continue;
      if (ch.pn < min_pn) min_pn = ch.pn;
      sum_dn = sadd(sum_dn, ch.dn);
    }
    n.pn = min_pn;
    n.dn = sum_dn;
    if (n.dn == 0) {
      n.pn = INF;
      solved_cache[{n.active, n.black}] = {-1, Mask{}};
    }
  } else {
    // AND node: apply Proof-Zone Pruning from any newly proved child!
    Mask union_zone = n.forced_zone;
    for (int i = 0; i < n.num_children; ++i) {
      Node& ch = tree[n.first_child + i];
      if (ch.pruned) continue;
      if (ch.pn == 0) {
        ch.pruned = true;
        n.rem_opts &= ch.zone & ~bit(ch.move);
        union_zone |= ch.zone;
      }
    }
    std::uint32_t sum_pn = 0, min_dn = INF;
    int alive = 0;
    for (int i = 0; i < n.num_children; ++i) {
      Node& ch = tree[n.first_child + i];
      if (ch.pruned) continue;
      if (!(n.rem_opts & bit(ch.move))) {
        ch.pruned = true;
        continue;
      }
      if (ch.dn == 0) {
        n.pn = INF; n.dn = 0;
        return;
      }
      ++alive;
      sum_pn = sadd(sum_pn, ch.pn);
      if (ch.dn < min_dn) min_dn = ch.dn;
    }
    if (alive == 0) {
      n.pn = 0; n.dn = INF;
      n.zone = union_zone;
    } else {
      n.pn = sum_pn;
      n.dn = min_dn;
    }
  }
}

void expand_node(int id) {
  Node& n = tree[id];
  n.expanded = true;

  if (n.is_or) {
    // Re-check solved_cache in case another copy of this transposition was solved while this node waited!
    if (auto it = solved_cache.find({n.active, n.black}); it != solved_cache.end()) {
      if (it->second.win_move >= 0) {
        n.pn = 0; n.dn = INF; n.win_move = it->second.win_move; n.zone = n.forced_zone | it->second.zone;
      } else {
        n.pn = INF; n.dn = 0;
      }
      return;
    }
    // Recompute all/shared/pairs for this reduced OR state
    Mask all{}, shared{}, pairs{};
    for (Mask z = n.active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~n.black;
      if (popcount(r) == 2) pairs |= r;
      shared |= all & r;
      all |= r;
    }
    std::array<int, 512> attacks;
    int count = order_moves(n.active, n.black, shared, attacks);
    if (limit_k && count > limit_k) count = limit_k;
    if (count == 0) {
      n.pn = INF; n.dn = 0;
      solved_cache[{n.active, n.black}] = {-1, Mask{}};
      return;
    }

    int fc = static_cast<int>(tree.size());
    n.first_child = fc;
    n.num_children = count;
    // Copy fields before pushing to tree (reallocation!)
    Mask act = n.active, blk = n.black;
    tree.resize(fc + count);
    for (int i = 0; i < count; ++i) {
      int m = attacks[i];
      Mask x = bit(m), after = blk | x;
      Mask rem_opts = all ^ x;
      Mask base_zone = x;
      if (x & pairs) {
        for (Mask z = incident[m] & act; z;) {
          int eid = pop_index(z);
          Mask r = edge[eid] & ~after;
          if (has_single_bit(r)) {
            rem_opts = r;
            base_zone |= edge[eid];
            break;
          }
        }
      }
      Node& ch = tree[fc + i];
      ch.active = act;
      ch.black = after;
      ch.forced_zone = base_zone;
      ch.rem_opts = rem_opts;
      ch.parent = id;
      ch.move = m;
      ch.is_or = false;
      ch.expanded = false;
      // Crucial PNS heuristic: initial pn = number of White replies!
      // Forced moves have 1 reply -> pn=1; non-forcing moves have |rem_opts| replies -> explored only when forcing fails!
      int nrep = popcount(rem_opts);
      ch.pn = nrep > 0 ? static_cast<std::uint32_t>(nrep) : 1u;
      ch.dn = 1;
    }
    update_node(id);
  } else {
    // Expand AND node: create OR children for each y in rem_opts!
    Mask act = n.active, blk = n.black, opts = n.rem_opts;
    std::array<int, 512> replies;
    int nrep = order_moves(act, blk, opts, replies);
    int fc = static_cast<int>(tree.size());
    n.first_child = fc;
    n.num_children = 0;
    // Note: create children one by one, applying Proof-Zone Pruning immediately!
    Mask live_opts = opts;
    Mask union_zone = n.forced_zone;
    bool disproved = false;
    for (int i = 0; i < nrep; ++i) {
      int y = replies[i];
      if (!(live_opts & bit(y))) continue;
      int cid = make_or_node(id, y, act & ~incident[y], blk);
      tree[id].num_children++;
      if (tree[cid].pn == 0) {
        tree[cid].pruned = true;
        live_opts &= tree[cid].zone & ~bit(y);
        union_zone |= tree[cid].zone;
      } else if (tree[cid].dn == 0) {
        disproved = true;
        break;
      }
    }
    tree[id].rem_opts = live_opts;
    tree[id].forced_zone = union_zone;
    if (disproved) {
      tree[id].pn = INF;
      tree[id].dn = 0;
    } else {
      update_node(id);
    }
  }
}

void run_pns(const Mask& active) {
  tree.clear();
  tree.reserve(node_limit ? std::min<std::uint64_t>(node_limit * 4, 2000000) : 200000);
  int root = make_or_node(-1, -1, active, Mask{});
  std::uint64_t iters = 0;

  while (tree[root].pn > 0 && tree[root].dn > 0) {
    if (node_limit && iters >= node_limit) break;
    // Select Most Proving Node (MPN)
    int cur = root;
    while (tree[cur].expanded) {
      const Node& n = tree[cur];
      int best = -1;
      if (n.is_or) {
        for (int i = 0; i < n.num_children; ++i) {
          int cid = n.first_child + i;
          if (tree[cid].pn == n.pn) { best = cid; break; }
        }
      } else {
        for (int i = 0; i < n.num_children; ++i) {
          int cid = n.first_child + i;
          if (!tree[cid].pruned && tree[cid].dn == n.dn) { best = cid; break; }
        }
      }
      if (best < 0) break;
      cur = best;
    }
    if (tree[cur].expanded) break;
    expand_node(cur);
    ++iters;
    // Backpropagate up to root
    int p = tree[cur].parent;
    while (p >= 0) {
      std::uint32_t old_pn = tree[p].pn, old_dn = tree[p].dn;
      update_node(p);
      if (tree[p].pn == old_pn && tree[p].dn == old_dn) break;
      p = tree[p].parent;
    }
  }
}

// Extract verified bottom-up DAG using solved_cache (with fallback mini-PNS if needed)
struct Plan { Mask cells; int id; };
std::map<std::pair<Mask, Mask>, Plan> plans;
std::map<std::vector<int>, int> rows;

int get_proved_move(Mask active, Mask black) {
  auto red = reduce_pos(active, black, true);
  if (red.status == 1) return red.win_move;
  if (red.status == -1) throw std::logic_error("lost position in prove()");
  if (auto it = solved_cache.find({red.active, red.black}); it != solved_cache.end() && it->second.win_move >= 0)
    return it->second.win_move;
  // Re-solve this proved sub-state cleanly (should be tiny!)
  std::vector<Node> saved_tree;
  saved_tree.swap(tree);
  std::unordered_map<std::pair<Mask, Mask>, int, StateKeyHash> saved_seen;
  saved_seen.swap(seen_or_states);
  std::uint64_t saved_lim = node_limit;
  node_limit = 50000;
  int sub_root = make_or_node(-1, -1, red.active, red.black);
  std::uint64_t iters = 0;
  while (tree[sub_root].pn > 0 && tree[sub_root].dn > 0 && iters < node_limit) {
    int cur = sub_root;
    while (tree[cur].expanded) {
      const Node& n = tree[cur];
      int best = -1;
      if (n.is_or) {
        for (int i = 0; i < n.num_children; ++i)
          if (tree[n.first_child + i].pn == n.pn) { best = n.first_child + i; break; }
      } else {
        for (int i = 0; i < n.num_children; ++i)
          if (!tree[n.first_child + i].pruned && tree[n.first_child + i].dn == n.dn) { best = n.first_child + i; break; }
      }
      if (best < 0) break;
      cur = best;
    }
    if (tree[cur].expanded) break;
    expand_node(cur);
    ++iters;
    int p = tree[cur].parent;
    while (p >= 0) {
      std::uint32_t op = tree[p].pn, od = tree[p].dn;
      update_node(p);
      if (tree[p].pn == op && tree[p].dn == od) break;
      p = tree[p].parent;
    }
  }
  int mv = (tree[sub_root].pn == 0) ? tree[sub_root].win_move : -1;
  node_limit = saved_lim;
  saved_tree.swap(tree);
  saved_seen.swap(seen_or_states);
  if (mv < 0) throw std::logic_error("failed re-solve in prove()");
  return mv;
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
    solved_cache.clear();
    seen_or_states.clear();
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
    run_pns(active);
    const Node& r = tree[0];
    if (r.pn == 0) {
      std::cout << label << " BLACK " << tree.size() << " first_move=" << r.win_move
                << " zone_cells=" << popcount(r.zone) << "\n" << std::flush;
      if (emit_proof) prove(active, Mask{});
    } else if (r.dn == 0) {
      std::cout << label << (limit_k ? " UNKNOWN " : " WHITE ") << tree.size() << "\n" << std::flush;
    } else {
      std::cout << label << " BUDGET_EXCEEDED " << tree.size()
                << " pn=" << r.pn << " dn=" << r.dn << "\n" << std::flush;
    }
  }
  return 0;
}
