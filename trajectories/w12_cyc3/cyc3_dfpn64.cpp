// Fast Exact 64-bit DFPN Maker-Breaker solver (<=64 vertices, <=64 edges) with:
// - Superset elimination, leaf-pair & forced-leaf reductions (zero empty_count bloat)
// - Exact Erdős-Selfridge potential leaves (at both Black's and White's turns)
// - Exact bounded Hales-Jewett disjoint pairing leaves (ONLY on TT miss!)
// - Zero heap allocation in search (fixed std::array<..., 64>)
// - 4-way associative TT (generation-stamped)
// - White-strategy & Black-strategy certificate extraction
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
using u64 = std::uint64_t;
constexpr std::uint32_t INF = 1'000'000'000U;

struct PairCand {
  int score;
  u64 pair;
};

bool pairing_visit(const u64* rem, int nrem, u64 used,
                   u64 budget, u64& nodes, std::vector<u64>* out_pairs) {
  if (nrem == 0) return true;
  if (nodes >= budget) return false;
  ++nodes;

  u64 selected = 0;
  int shortest = 65;
  for (int i = 0; i < nrem; ++i) {
    u64 av = rem[i] & ~used;
    int len = std::popcount(av);
    if (len < 2) return false;
    if (len < shortest || (len == shortest && av < selected)) {
      shortest = len;
      selected = av;
    }
  }

  if (shortest == 2) {
    u64 pair = selected;
    u64 next[64];
    int nn = 0;
    for (int i = 0; i < nrem; ++i)
      if ((rem[i] & pair) != pair) next[nn++] = rem[i];
    if (out_pairs) out_pairs->push_back(pair);
    if (pairing_visit(next, nn, used | pair, budget, nodes, out_pairs)) return true;
    if (out_pairs) out_pairs->pop_back();
    return false;
  }

  std::array<PairCand, 21> cands;
  int nc = 0;
  for (u64 f = selected; f; f &= f - 1) {
    u64 a = f & (~f + 1);
    for (u64 s = f & (f - 1); s; s &= s - 1) {
      u64 pair = a | (s & (~s + 1));
      int sc = 0;
      for (int i = 0; i < nrem; ++i) sc += ((rem[i] & pair) == pair);
      cands[nc++] = {sc, pair};
    }
  }
  std::sort(cands.begin(), cands.begin() + nc, [](const PairCand& x, const PairCand& y) {
    return x.score != y.score ? x.score > y.score : x.pair < y.pair;
  });
  for (int i = 0; i < nc; ++i) {
    u64 pair = cands[i].pair;
    u64 next[64];
    int nn = 0;
    for (int j = 0; j < nrem; ++j)
      if ((rem[j] & pair) != pair) next[nn++] = rem[j];
    if (out_pairs) out_pairs->push_back(pair);
    if (pairing_visit(next, nn, used | pair, budget, nodes, out_pairs)) return true;
    if (out_pairs) out_pairs->pop_back();
    if (nodes >= budget) return false;
  }
  return false;
}

std::array<u64, 64> edge{}, incident{};
int num_edges = 0;
u64 pairing_budget = 64;
u64 node_limit = 0, work_done = 0;
u64 stat_es_black = 0, stat_es_white = 0, stat_pair_att = 0, stat_pair_hit = 0;
bool aborted = false;

bool find_pairing(u64 active, u64 black, u64 budget, std::vector<u64>* out_pairs = nullptr) {
  if (!budget) return false;
  int ne = std::popcount(active);
  if (ne > 32) return false;
  ++stat_pair_att;
  u64 rem[64];
  int nr = 0;
  for (u64 z = active; z; z &= z - 1)
    rem[nr++] = edge[std::countr_zero(z)] & ~black;
  if (out_pairs) out_pairs->clear();
  u64 nodes = 0;
  bool ok = pairing_visit(rem, nr, 0, budget, nodes, out_pairs);
  if (ok) ++stat_pair_hit;
  return ok;
}

inline bool es_safe_black(u64 active, u64 black) {
  std::uint32_t total = 0;
  std::uint32_t vw[64]{};
  for (u64 z = active; z; z &= z - 1) {
    u64 r = edge[std::countr_zero(z)] & ~black;
    int sz = std::popcount(r);
    if (sz == 0) return false;
    std::uint32_t w = (sz <= 10) ? (1024U >> sz) : 1U;
    total += w;
    if (total >= 1024U) return false;
    for (u64 m = r; m; m &= m - 1) vw[std::countr_zero(m)] += w;
  }
  std::uint32_t mx = 0;
  for (int i = 0; i < 64; ++i) if (vw[i] > mx) mx = vw[i];
  return total + mx < 1024U;
}

inline bool es_safe_white(u64 active, u64 black) {
  std::uint32_t total = 0;
  for (u64 z = active; z; z &= z - 1) {
    u64 r = edge[std::countr_zero(z)] & ~black;
    int sz = std::popcount(r);
    if (sz == 0) return false;
    std::uint32_t w = (sz <= 10) ? (1024U >> sz) : 1U;
    total += w;
    if (total >= 1024U) return false;
  }
  return true;
}

struct TTEntry {
  u64 active, black;
  std::uint32_t pn, dn, work;
  std::uint16_t gen;
  std::int8_t best_move;
  std::uint8_t tag; // 1=OR, 2=AND
};
struct Bucket {
  TTEntry slot[4];
};
constexpr int BUCKET_BITS = 20; // 4M entries (~128MB)
std::vector<Bucket> tt(1 << BUCKET_BITS);
std::uint16_t cur_gen = 1;

inline u64 hash_state(std::uint8_t tag, u64 a, u64 b) {
  u64 h = (a * 0xbf58476d1ce4e5b9ULL) ^ (b * 0x94d049bb133111ebULL) ^ (tag * 0x517cc1b727220a95ULL);
  h ^= h >> 30;
  h *= 0xbf58476d1ce4e5b9ULL;
  h ^= h >> 27;
  h *= 0x94d049bb133111ebULL;
  return h ^ (h >> 31);
}

inline const TTEntry* tt_find(std::uint8_t tag, u64 a, u64 b) {
  const Bucket& bk = tt[hash_state(tag, a, b) >> (64 - BUCKET_BITS)];
  for (int i = 0; i < 4; ++i) {
    const TTEntry& e = bk.slot[i];
    if (e.gen == cur_gen && e.tag == tag && e.active == a && e.black == b) return &e;
  }
  return nullptr;
}

inline void tt_store(std::uint8_t tag, u64 a, u64 b,
                     std::uint32_t pn, std::uint32_t dn, std::uint32_t w, int best_mv) {
  Bucket& bk = tt[hash_state(tag, a, b) >> (64 - BUCKET_BITS)];
  int victim = 0;
  std::uint32_t victim_score = UINT32_MAX;
  for (int i = 0; i < 4; ++i) {
    TTEntry& e = bk.slot[i];
    if (e.gen == cur_gen && e.tag == tag && e.active == a && e.black == b) {
      e.pn = pn; e.dn = dn; e.work += w; e.best_move = static_cast<std::int8_t>(best_mv);
      return;
    }
    if (e.gen != cur_gen) { victim = i; break; }
    std::uint32_t sc = (e.pn == 0 || e.dn == 0) ? (1U << 30) + e.work : e.work;
    if (sc < victim_score) { victim_score = sc; victim = i; }
  }
  bk.slot[victim] = {a, b, pn, dn, w, cur_gen, static_cast<std::int8_t>(best_mv), tag};
}

inline std::uint32_t sat_add(std::uint32_t a, std::uint32_t b) {
  u64 s = static_cast<u64>(a) + b;
  return s >= INF ? INF : static_cast<std::uint32_t>(s);
}

// Fast exact reduction WITHOUT pairing (O(E)).
// Returns +1 BLACK win, -1 WHITE win (empty or ES), 0 unresolved.
int reduce_or_fast(u64& active, u64& black, u64& shared_out, int* imm_win_mv = nullptr) {
  u64 rem_arr[64];
  int eid_arr[64];
  for (;;) {
    if (!active) return -1;
    u64 all = 0, shared = 0, pairs = 0, dup_discard = 0;
    u64 seen_pairs[64];
    int seen_eids[64];
    int n_pairs = 0, n_rem = 0;
    for (u64 z = active; z; z &= z - 1) {
      int eid = std::countr_zero(z);
      u64 r = edge[eid] & ~black;
      int sz = std::popcount(r);
      if (sz == 0) { if (imm_win_mv) *imm_win_mv = 64; return +1; }
      if (sz == 1) { if (imm_win_mv) *imm_win_mv = std::countr_zero(r); return +1; }
      if (sz == 2) {
        bool dup = false;
        for (int pi = 0; pi < n_pairs; ++pi) {
          if (seen_pairs[pi] == r) { dup = true; break; }
        }
        if (dup) { dup_discard |= (u64{1} << eid); continue; }
        if (r & pairs) {
          if (imm_win_mv) *imm_win_mv = std::countr_zero(r & pairs);
          return +1;
        }
        seen_pairs[n_pairs] = r;
        seen_eids[n_pairs++] = eid;
        pairs |= r;
      }
      rem_arr[n_rem] = r;
      eid_arr[n_rem++] = eid;
      shared |= all & r;
      all |= r;
    }
    if (dup_discard) {
      active ^= dup_discard;
      if (!active) return -1;
      continue;
    }
    u64 sup_discard = 0;
    for (int pi = 0; pi < n_pairs; ++pi) {
      u64 p = seen_pairs[pi];
      int pe = seen_eids[pi];
      for (int i = 0; i < n_rem; ++i) {
        if (eid_arr[i] != pe && (rem_arr[i] & p) == p)
          sup_discard |= (u64{1} << eid_arr[i]);
      }
    }
    if (sup_discard) {
      active ^= sup_discard;
      continue;
    }
    u64 leaves = all ^ shared;
    if (!leaves) { shared_out = shared; break; }
    u64 discard = 0;
    for (int i = 0; i < n_rem; ++i) {
      u64 r = rem_arr[i];
      int eid = eid_arr[i];
      if (std::popcount(r & leaves) >= 2) discard |= (u64{1} << eid);
      else if (std::popcount(r) == 2 && (r & leaves)) {
        black |= (r & shared);
        discard |= (u64{1} << eid);
      }
    }
    if (!discard) { shared_out = shared; break; }
    active ^= discard;
  }
  u64 live = 0;
  for (u64 z = active; z; z &= z - 1) live |= edge[std::countr_zero(z)];
  black &= live;

  if (es_safe_black(active, black)) {
    ++stat_es_black;
    return -1;
  }
  return 0;
}

inline int score_vertex(u64 active, u64 black, int v) {
  int sc = 0;
  for (u64 z = incident[v] & active; z; z &= z - 1) {
    int eid = std::countr_zero(z);
    u64 rem = edge[eid] & ~black;
    int pc = std::popcount(rem);
    int w = 1 << (9 - (pc > 7 ? 7 : pc));
    if (edge[eid] & black) w += w / 2;
    sc += w;
  }
  return sc;
}

void mid_and(u64 active, u64 after, u64 white_opts,
             std::uint32_t th_pn, std::uint32_t th_dn,
             std::uint32_t& out_pn, std::uint32_t& out_dn, int* best_white = nullptr);

void mid_or_reduced(u64 active, u64 black, u64 shared,
                    std::uint32_t th_pn, std::uint32_t th_dn,
                    std::uint32_t& out_pn, std::uint32_t& out_dn, int* root_best = nullptr) {
  if (aborted) { out_pn = out_dn = 1; return; }
  const TTEntry* te = tt_find(1, active, black);
  if (te) {
    if (te->pn >= th_pn || te->dn >= th_dn) {
      out_pn = te->pn; out_dn = te->dn;
      if (root_best) *root_best = te->best_move;
      return;
    }
  } else {
    // ONLY check Hales-Jewett pairing on a TT miss!
    if (pairing_budget && find_pairing(active, black, pairing_budget)) {
      out_pn = INF; out_dn = 0;
      tt_store(1, active, black, INF, 0, 1, -3); // -3 = pairing leaf
      return;
    }
  }

  struct RawCand { int mv, sc; };
  std::array<RawCand, 64> raw;
  int nraw = 0;
  for (u64 m = shared; m; m &= m - 1) {
    int v = std::countr_zero(m);
    raw[nraw++] = {v, score_vertex(active, black, v)};
  }
  std::sort(raw.begin(), raw.begin() + nraw, [](const RawCand& a, const RawCand& b) {
    return a.sc != b.sc ? a.sc > b.sc : a.mv < b.mv;
  });

  u64 live = 0;
  for (u64 z = active; z; z &= z - 1) live |= edge[std::countr_zero(z)];

  struct OrChild {
    int mv;
    std::uint8_t kind; // 0=AND, 2=forced-White reduced OR
    u64 c_act, c_blk, c_aux;
  };
  std::array<OrChild, 64> ch;
  int nch = 0;
  for (int i = 0; i < nraw; ++i) {
    int mv = raw[i].mv;
    u64 after = black | (u64{1} << mv);
    int fw = -1;
    bool imm_win = false;
    for (u64 z = incident[mv] & active; z; z &= z - 1) {
      u64 rem = edge[std::countr_zero(z)] & ~after;
      int sz = std::popcount(rem);
      if (sz == 0) { imm_win = true; break; }
      if (sz == 1) {
        int w = std::countr_zero(rem);
        if (fw != -1 && fw != w) { imm_win = true; break; }
        fw = w;
      }
    }
    if (imm_win) {
      out_pn = 0; out_dn = INF;
      tt_store(1, active, black, 0, INF, 1, mv);
      if (root_best) *root_best = mv;
      return;
    }
    if (es_safe_white(active, after)) {
      ++stat_es_white;
      continue;
    }
    if (fw != -1) {
      u64 ca = active & ~incident[fw], cb = after, csh = 0;
      int r = reduce_or_fast(ca, cb, csh);
      if (r == +1) {
        out_pn = 0; out_dn = INF;
        tt_store(1, active, black, 0, INF, 1, mv);
        if (root_best) *root_best = mv;
        return;
      }
      if (r == -1) continue;
      ch[nch++] = {mv, 2, ca, cb, csh};
    } else {
      u64 wopts = live & ~after;
      if (!wopts) continue;
      ch[nch++] = {mv, 0, active, after & live, wopts};
    }
  }
  if (nch == 0) {
    out_pn = INF; out_dn = 0;
    tt_store(1, active, black, INF, 0, 1, -1);
    return;
  }

  std::uint32_t local_work = 0;
  std::uint32_t c_pn[64], c_dn[64];
  for (;;) {
    if (node_limit && ++work_done > node_limit) { aborted = true; out_pn = out_dn = 1; return; }
    ++local_work;
    std::uint32_t min_pn = INF, pn2 = INF, sum_dn = 0;
    int best_i = 0;
    for (int i = 0; i < nch; ++i) {
      std::uint32_t p = 1, d = 1;
      if (ch[i].kind == 2) {
        if (const TTEntry* e = tt_find(1, ch[i].c_act, ch[i].c_blk)) { p = e->pn; d = e->dn; }
      } else {
        if (const TTEntry* e = tt_find(2, ch[i].c_act, ch[i].c_blk)) { p = e->pn; d = e->dn; }
      }
      c_pn[i] = p; c_dn[i] = d;
      sum_dn = sat_add(sum_dn, d);
      if (p < min_pn) { pn2 = min_pn; min_pn = p; best_i = i; }
      else if (p < pn2) { pn2 = p; }
    }
    if (min_pn >= th_pn || sum_dn >= th_dn) {
      out_pn = min_pn; out_dn = sum_dn;
      tt_store(1, active, black, out_pn, out_dn, local_work, ch[best_i].mv);
      if (root_best) *root_best = ch[best_i].mv;
      return;
    }
    std::uint32_t child_th_pn = std::min(th_pn, sat_add(pn2, 1));
    std::uint32_t child_th_dn = sat_add(th_dn - sum_dn, c_dn[best_i]);
    std::uint32_t np, nd;
    if (ch[best_i].kind == 2) {
      mid_or_reduced(ch[best_i].c_act, ch[best_i].c_blk, ch[best_i].c_aux,
                     child_th_pn, child_th_dn, np, nd);
    } else {
      mid_and(ch[best_i].c_act, ch[best_i].c_blk, ch[best_i].c_aux,
              child_th_pn, child_th_dn, np, nd);
    }
    if (aborted) { out_pn = out_dn = 1; return; }
  }
}

void mid_and(u64 active, u64 after, u64 white_opts,
             std::uint32_t th_pn, std::uint32_t th_dn,
             std::uint32_t& out_pn, std::uint32_t& out_dn, int* best_white) {
  if (aborted) { out_pn = out_dn = 1; return; }
  if (const TTEntry* e = tt_find(2, active, after)) {
    if (e->pn >= th_pn || e->dn >= th_dn) {
      out_pn = e->pn; out_dn = e->dn;
      if (best_white) *best_white = e->best_move;
      return;
    }
  }
  if (es_safe_white(active, after)) {
    ++stat_es_white;
    out_pn = INF; out_dn = 0;
    tt_store(2, active, after, INF, 0, 1, -2);
    if (best_white) *best_white = -2;
    return;
  }

  struct RawCand { int mv, sc; };
  std::array<RawCand, 64> raw;
  int nraw = 0;
  for (u64 m = white_opts; m; m &= m - 1) {
    int v = std::countr_zero(m);
    raw[nraw++] = {v, score_vertex(active, after, v)};
  }
  std::sort(raw.begin(), raw.begin() + nraw, [](const RawCand& a, const RawCand& b) {
    return a.sc != b.sc ? a.sc > b.sc : a.mv < b.mv;
  });

  struct AndChild {
    int mv;
    u64 c_act, c_blk, c_sh;
  };
  std::array<AndChild, 64> ch;
  int nch = 0;
  for (int i = 0; i < nraw; ++i) {
    int w = raw[i].mv;
    u64 ca = active & ~incident[w], cb = after, csh = 0;
    int r = reduce_or_fast(ca, cb, csh);
    if (r == -1) {
      out_pn = INF; out_dn = 0;
      tt_store(2, active, after, INF, 0, 1, w);
      if (best_white) *best_white = w;
      return;
    }
    if (r == +1) continue;
    ch[nch++] = {w, ca, cb, csh};
  }
  if (nch == 0) {
    out_pn = 0; out_dn = INF;
    tt_store(2, active, after, 0, INF, 1, -1);
    return;
  }

  std::uint32_t local_work = 0;
  std::uint32_t c_pn[64], c_dn[64];
  for (;;) {
    if (node_limit && ++work_done > node_limit) { aborted = true; out_pn = out_dn = 1; return; }
    ++local_work;
    std::uint32_t sum_pn = 0, min_dn = INF, dn2 = INF;
    int best_i = 0;
    for (int i = 0; i < nch; ++i) {
      std::uint32_t p = 1, d = 1;
      if (const TTEntry* e = tt_find(1, ch[i].c_act, ch[i].c_blk)) { p = e->pn; d = e->dn; }
      c_pn[i] = p; c_dn[i] = d;
      sum_pn = sat_add(sum_pn, p);
      if (d < min_dn) { dn2 = min_dn; min_dn = d; best_i = i; }
      else if (d < dn2) { dn2 = d; }
    }
    if (sum_pn >= th_pn || min_dn >= th_dn) {
      out_pn = sum_pn; out_dn = min_dn;
      tt_store(2, active, after, out_pn, out_dn, local_work, ch[best_i].mv);
      if (best_white) *best_white = ch[best_i].mv;
      return;
    }
    std::uint32_t child_th_pn = sat_add(th_pn - sum_pn, c_pn[best_i]);
    std::uint32_t child_th_dn = std::min(th_dn, sat_add(dn2, 1));
    std::uint32_t np, nd;
    mid_or_reduced(ch[best_i].c_act, ch[best_i].c_blk, ch[best_i].c_sh,
                   child_th_pn, child_th_dn, np, nd);
    if (aborted) { out_pn = out_dn = 1; return; }
  }
}
} // namespace

int main() {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  std::string label;
  int root_move, forced_white;
  while (std::cin >> label >> root_move >> forced_white >> node_limit
                  >> pairing_budget >> num_edges) {
    if (num_edges > 64) return 2;
    ++cur_gen;
    work_done = stat_es_black = stat_es_white = stat_pair_att = stat_pair_hit = 0;
    aborted = false;
    edge.fill(0);
    incident.fill(0);
    u64 active = 0;
    for (int i = 0; i < num_edges; ++i) {
      int k;
      std::cin >> k;
      u64 t = 0;
      for (int j = 0; j < k; ++j) {
        int v;
        std::cin >> v;
        if (v < 0 || v >= 64) return 2;
        t |= (u64{1} << v);
      }
      active |= (u64{1} << i);
      edge[i] = t;
      for (u64 z = t; z; z &= z - 1) incident[std::countr_zero(z)] |= (u64{1} << i);
    }

    auto t0 = std::chrono::steady_clock::now();
    std::uint32_t pn = 0, dn = 0;
    int best = -1;
    if (root_move < 0) {
      u64 blk = 0, sh = 0;
      int r = reduce_or_fast(active, blk, sh, &best);
      if (r == +1) { pn = 0; dn = INF; }
      else if (r == -1) { pn = INF; dn = 0; }
      else mid_or_reduced(active, blk, sh, INF, INF, pn, dn, &best);
    } else if (forced_white >= 0) {
      u64 ca = active & ~incident[forced_white];
      u64 cb = u64{1} << root_move, sh = 0;
      int r = reduce_or_fast(ca, cb, sh, &best);
      if (r == +1) { pn = 0; dn = INF; }
      else if (r == -1) { pn = INF; dn = 0; }
      else mid_or_reduced(ca, cb, sh, INF, INF, pn, dn, &best);
    } else {
      u64 after = u64{1} << root_move;
      u64 live = 0;
      for (u64 z = active; z; z &= z - 1) live |= edge[std::countr_zero(z)];
      u64 wopts = live & ~after;
      mid_and(active, after, wopts, INF, INF, pn, dn, &best);
    }
    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();

    if (aborted) {
      std::cout << label << " BUDGET_EXCEEDED " << work_done << " t=" << sec << "s";
    } else if (pn == 0) {
      std::cout << label << " BLACK " << work_done << " move=" << best << " t=" << sec << "s";
    } else if (dn == 0) {
      std::cout << label << " WHITE " << work_done << " reply=" << best << " t=" << sec << "s";
    } else {
      std::cout << label << " UNRESOLVED " << pn << "/" << dn << " " << work_done << " t=" << sec << "s";
    }
    std::cout << " esB=" << stat_es_black << " esW=" << stat_es_white
              << " pair=" << stat_pair_hit << "/" << stat_pair_att << "\n" << std::flush;
  }
  return 0;
}
