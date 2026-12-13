// Fast 512-bit DFPN Maker-Breaker solver with 4-way associative TT,
// generation-based O(1) reset, and pre-reduced child states.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

namespace {
constexpr int WORDS = 8; // 512 bits
constexpr std::uint32_t INF = 1'000'000'000U;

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
    return {{~w[0],~w[1],~w[2],~w[3],~w[4],~w[5],~w[6],~w[7]}} ;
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
  return std::popcount(m.w[0])+std::popcount(m.w[1])+std::popcount(m.w[2])+std::popcount(m.w[3])
       + std::popcount(m.w[4])+std::popcount(m.w[5])+std::popcount(m.w[6])+std::popcount(m.w[7]);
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

std::array<Mask, 512> edge{}, incident{};

struct TTEntry {
  Mask active, black;
  std::uint32_t pn, dn, work;
  std::uint16_t gen;
  std::int16_t best_move;
  std::uint8_t tag; // 1=OR, 2=AND
};
struct Bucket {
  TTEntry slot[4];
};
constexpr int BUCKET_BITS = 18; // 262,144 buckets * 4 = 1M entries (~150MB, zeroed once)
std::vector<Bucket> tt(1 << BUCKET_BITS);
std::uint16_t cur_gen = 1;
std::uint64_t node_limit = 0, work_done = 0;
int limit_k = 0;
bool aborted = false;

std::uint64_t hash_state(std::uint8_t tag, const Mask& a, const Mask& b) {
  std::uint64_t h = 0x9e3779b97f4a7c15ULL ^ (tag * 0x517cc1b727220a95ULL);
  for (int i = 0; i < WORDS; ++i) {
    h ^= a.w[i] * 0xbf58476d1ce4e5b9ULL + (h << 6) + (h >> 2);
    h ^= b.w[i] * 0x94d049bb133111ebULL + (h << 6) + (h >> 2);
  }
  return h ^ (h >> 32);
}

const TTEntry* tt_find(std::uint8_t tag, const Mask& a, const Mask& b) {
  const Bucket& bk = tt[hash_state(tag, a, b) >> (64 - BUCKET_BITS)];
  for (int i = 0; i < 4; ++i) {
    const TTEntry& e = bk.slot[i];
    if (e.gen == cur_gen && e.tag == tag && e.active == a && e.black == b) return &e;
  }
  return nullptr;
}

void tt_store(std::uint8_t tag, const Mask& a, const Mask& b,
              std::uint32_t pn, std::uint32_t dn, std::uint32_t w, int best_mv) {
  Bucket& bk = tt[hash_state(tag, a, b) >> (64 - BUCKET_BITS)];
  int victim = 0;
  std::uint32_t victim_score = UINT32_MAX;
  for (int i = 0; i < 4; ++i) {
    TTEntry& e = bk.slot[i];
    if (e.gen == cur_gen && e.tag == tag && e.active == a && e.black == b) {
      e.pn = pn; e.dn = dn; e.work += w; e.best_move = static_cast<std::int16_t>(best_mv);
      return;
    }
    if (e.gen != cur_gen) { victim = i; break; }
    std::uint32_t sc = (e.pn == 0 || e.dn == 0) ? (1U << 30) + e.work : e.work;
    if (sc < victim_score) { victim_score = sc; victim = i; }
  }
  bk.slot[victim] = {a, b, pn, dn, w, cur_gen, static_cast<std::int16_t>(best_mv), tag};
}

std::uint32_t sat_add(std::uint32_t a, std::uint32_t b) {
  std::uint64_t s = static_cast<std::uint64_t>(a) + b;
  return s >= INF ? INF : static_cast<std::uint32_t>(s);
}

int reduce_or(Mask& active, Mask& black, Mask& shared_out) {
  std::array<Mask, 512> seen_pairs{};
  for (;;) {
    if (!active) return -1;
    Mask all{}, shared{}, pairs{}, dup_discard{};
    int n_pairs = 0;
    for (Mask z = active; z;) {
      int eid = pop_index(z);
      Mask r = edge[eid] & ~black;
      int sz = popcount(r);
      if (sz <= 1) return +1;
      if (sz == 2) {
        bool dup = false;
        for (int pi = 0; pi < n_pairs; ++pi) {
          if (seen_pairs[pi] == r) { dup = true; break; }
        }
        if (dup) { dup_discard |= bit(eid); continue; }
        if (r & pairs) return +1;
        seen_pairs[n_pairs++] = r;
        pairs |= r;
      }
      shared |= all & r;
      all |= r;
    }
    if (dup_discard) {
      active ^= dup_discard;
      if (!active) return -1;
    }
    Mask leaves = all ^ shared;
    if (!leaves) { shared_out = shared; break; }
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
    if (!discard) { shared_out = shared; break; }
    active ^= discard;
  }
  Mask live{};
  for (Mask z = active; z;) live |= edge[pop_index(z)];
  black &= live;
  return 0;
}

int score_vertex(const Mask& active, const Mask& black, int v) {
  int sc = 0;
  for (Mask z = incident[v] & active; z;) {
    Mask rem = edge[pop_index(z)] & ~black;
    int pc = popcount(rem);
    sc += 1 << (8 - (pc > 7 ? 7 : pc));
  }
  return sc;
}

void mid_and(const Mask& active, const Mask& after, const Mask& white_opts,
             std::uint32_t th_pn, std::uint32_t th_dn,
             std::uint32_t& out_pn, std::uint32_t& out_dn);

void mid_or_reduced(const Mask& active, const Mask& black, const Mask& shared,
                    std::uint32_t th_pn, std::uint32_t th_dn,
                    std::uint32_t& out_pn, std::uint32_t& out_dn, int* root_best = nullptr) {
  if (aborted) { out_pn = out_dn = 1; return; }
  if (const TTEntry* e = tt_find(1, active, black)) {
    if (e->pn >= th_pn || e->dn >= th_dn) {
      out_pn = e->pn; out_dn = e->dn;
      if (root_best) *root_best = e->best_move;
      return;
    }
  }

  struct OrChild {
    int mv, sc;
    std::uint8_t kind; // 0=normal AND, 2=forced-White reduced OR
    Mask c_act, c_blk, c_shared_or_wopts;
  };
  struct RawCand { int mv, sc; };
  std::array<RawCand, 512> raw;
  int nraw = 0;
  for (Mask m = shared; m;) {
    int v = pop_index(m);
    raw[nraw++] = {v, score_vertex(active, black, v)};
  }
  std::sort(raw.begin(), raw.begin() + nraw, [](const RawCand& a, const RawCand& b) {
    return a.sc != b.sc ? a.sc > b.sc : a.mv < b.mv;
  });
  if (limit_k > 0 && nraw > limit_k) nraw = limit_k;

  Mask live{};
  for (Mask z = active; z;) live |= edge[pop_index(z)];

  std::vector<OrChild> ch;
  ch.reserve(nraw);
  for (int i = 0; i < nraw; ++i) {
    int mv = raw[i].mv;
    Mask after = black | bit(mv);
    int fw = -1;
    bool imm_win = false;
    for (Mask z = incident[mv] & active; z;) {
      Mask rem = edge[pop_index(z)] & ~after;
      int sz = popcount(rem);
      if (sz == 0) { imm_win = true; break; }
      if (sz == 1) {
        int w = first_index(rem);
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
    if (fw != -1) {
      Mask ca = active & ~incident[fw], cb = after, csh{};
      int r = reduce_or(ca, cb, csh);
      if (r == +1) {
        out_pn = 0; out_dn = INF;
        tt_store(1, active, black, 0, INF, 1, mv);
        if (root_best) *root_best = mv;
        return;
      }
      if (r == -1) continue; // Dead Black move (White already wins)
      ch.push_back({mv, raw[i].sc, 2, ca, cb, csh});
    } else {
      Mask wopts = live & ~after;
      if (!wopts) continue;
      ch.push_back({mv, raw[i].sc, 0, active, after & live, wopts});
    }
  }
  if (ch.empty()) {
    out_pn = INF; out_dn = 0;
    tt_store(1, active, black, INF, 0, 1, -1);
    return;
  }

  std::uint32_t local_work = 0;
  std::vector<std::uint32_t> c_pn(ch.size()), c_dn(ch.size());
  for (;;) {
    if (node_limit && ++work_done > node_limit) { aborted = true; out_pn = out_dn = 1; return; }
    ++local_work;
    std::uint32_t min_pn = INF, pn2 = INF, sum_dn = 0;
    int best_i = 0;
    for (size_t i = 0; i < ch.size(); ++i) {
      std::uint32_t p = 1, d = 2;
      if (ch[i].kind == 2) {
        if (const TTEntry* e = tt_find(1, ch[i].c_act, ch[i].c_blk)) { p = e->pn; d = e->dn; }
      } else {
        if (const TTEntry* e = tt_find(2, ch[i].c_act, ch[i].c_blk)) { p = e->pn; d = e->dn; }
        else { p = 2; d = 1; }
      }
      c_pn[i] = p; c_dn[i] = d;
      sum_dn = sat_add(sum_dn, d);
      if (p < min_pn) { pn2 = min_pn; min_pn = p; best_i = static_cast<int>(i); }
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
      mid_or_reduced(ch[best_i].c_act, ch[best_i].c_blk, ch[best_i].c_shared_or_wopts,
                     child_th_pn, child_th_dn, np, nd);
    } else {
      mid_and(ch[best_i].c_act, ch[best_i].c_blk, ch[best_i].c_shared_or_wopts,
              child_th_pn, child_th_dn, np, nd);
    }
    if (aborted) { out_pn = out_dn = 1; return; }
  }
}

void mid_and(const Mask& active, const Mask& after, const Mask& white_opts,
             std::uint32_t th_pn, std::uint32_t th_dn,
             std::uint32_t& out_pn, std::uint32_t& out_dn) {
  if (aborted) { out_pn = out_dn = 1; return; }
  if (const TTEntry* e = tt_find(2, active, after)) {
    if (e->pn >= th_pn || e->dn >= th_dn) {
      out_pn = e->pn; out_dn = e->dn;
      return;
    }
  }

  struct RawCand { int mv, sc; };
  std::array<RawCand, 512> raw;
  int nraw = 0;
  for (Mask m = white_opts; m;) {
    int v = pop_index(m);
    raw[nraw++] = {v, score_vertex(active, after, v)};
  }
  std::sort(raw.begin(), raw.begin() + nraw, [](const RawCand& a, const RawCand& b) {
    return a.sc != b.sc ? a.sc > b.sc : a.mv < b.mv;
  });

  struct AndChild {
    int mv;
    Mask c_act, c_blk, c_sh;
  };
  std::vector<AndChild> ch;
  ch.reserve(nraw);
  for (int i = 0; i < nraw; ++i) {
    int w = raw[i].mv;
    Mask ca = active & ~incident[w], cb = after, csh{};
    int r = reduce_or(ca, cb, csh);
    if (r == -1) {
      // White wins immediately by playing w!
      out_pn = INF; out_dn = 0;
      tt_store(2, active, after, INF, 0, 1, w);
      return;
    }
    if (r == +1) continue; // Losing White reply
    ch.push_back({w, ca, cb, csh});
  }
  if (ch.empty()) {
    out_pn = 0; out_dn = INF;
    tt_store(2, active, after, 0, INF, 1, -1);
    return;
  }

  std::uint32_t local_work = 0;
  std::vector<std::uint32_t> c_pn(ch.size()), c_dn(ch.size());
  for (;;) {
    if (node_limit && ++work_done > node_limit) { aborted = true; out_pn = out_dn = 1; return; }
    ++local_work;
    std::uint32_t sum_pn = 0, min_dn = INF, dn2 = INF;
    int best_i = 0;
    for (size_t i = 0; i < ch.size(); ++i) {
      std::uint32_t p = 1, d = 1;
      if (const TTEntry* e = tt_find(1, ch[i].c_act, ch[i].c_blk)) { p = e->pn; d = e->dn; }
      c_pn[i] = p; c_dn[i] = d;
      sum_pn = sat_add(sum_pn, p);
      if (d < min_dn) { dn2 = min_dn; min_dn = d; best_i = static_cast<int>(i); }
      else if (d < dn2) { dn2 = d; }
    }
    if (sum_pn >= th_pn || min_dn >= th_dn) {
      out_pn = sum_pn; out_dn = min_dn;
      tt_store(2, active, after, out_pn, out_dn, local_work, ch[best_i].mv);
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
  int num_edges;
  while (std::cin >> label >> limit_k >> node_limit >> num_edges) {
    if (num_edges > 512) return 2;
    ++cur_gen;
    work_done = 0;
    aborted = false;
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
      }
      active |= bit(i);
      edge[i] = t;
      for (Mask z = t; z;) incident[pop_index(z)] |= bit(i);
    }
    Mask black{}, shared{};
    int r = reduce_or(active, black, shared);
    if (r == +1) {
      std::cout << label << " BLACK 0 first_move=-1\n" << std::flush;
      continue;
    }
    if (r == -1) {
      std::cout << label << " WHITE 0\n" << std::flush;
      continue;
    }
    std::uint32_t pn = 0, dn = 0;
    int best = -1;
    mid_or_reduced(active, black, shared, INF, INF, pn, dn, &best);
    if (aborted) std::cout << label << " BUDGET_EXCEEDED " << work_done << "\n" << std::flush;
    else if (pn == 0) std::cout << label << " BLACK " << work_done << " first_move=" << best << "\n" << std::flush;
    else if (dn == 0) std::cout << label << " WHITE " << work_done << "\n" << std::flush;
    else std::cout << label << " UNRESOLVED " << pn << "/" << dn << "\n" << std::flush;
  }
  return 0;
}
