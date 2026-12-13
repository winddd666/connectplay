// Numerical proposal search only. Python independently verifies every release.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using Mapping = std::array<unsigned char, 24>;
using Bits = std::array<uint64_t, 4>;
using Clock = std::chrono::steady_clock;

struct MapHash {
  size_t operator()(const Mapping &p) const {
    uint64_t h = 1469598103934665603ULL;
    for (auto x : p) h = (h ^ x) * 1099511628211ULL;
    return static_cast<size_t>(h);
  }
};

struct Score {
  uint64_t weighted = 0;
  int raw = 0;
  bool operator<(const Score &other) const {
    return weighted < other.weighted || (weighted == other.weighted && raw < other.raw);
  }
};

struct Game {
  int size, lines;
  std::vector<uint32_t> targets;
  std::vector<uint64_t> weights;
  std::vector<int32_t> index;
  std::vector<Bits> signatures;
  std::vector<Mapping> seeds;
  uint64_t evaluations = 0;
  Score raw_champion;
  Mapping raw_mapping{};

  explicit Game(std::istream &in) {
    std::string magic;
    size_t nt, ns;
    if (!(in >> magic >> size >> lines >> nt >> ns) || magic != "TRANSPORT_SWAP_V1" ||
        size < 2 || size > 24 || size % 2 || lines < 1 || lines > 256 ||
        nt < 1 || nt > 10000 || ns < 1 || ns > 100000)
      throw std::runtime_error("invalid bounded input header");
    targets.resize(nt);
    for (auto &t : targets)
      if (!(in >> t) || !t || (t >> size)) throw std::runtime_error("invalid target");
    std::unordered_map<uint32_t, Bits> table;
    std::unordered_set<int> sizes;
    for (auto t : targets) sizes.insert(std::popcount(t));
    uint64_t total = 0;
    for (int i = 0; i < lines; ++i) {
      uint32_t mask;
      uint64_t weight;
      if (!(in >> mask >> weight) || !mask || (mask >> size) || std::popcount(mask) > 7 ||
          weight > (uint64_t(1) << 50)) throw std::runtime_error("invalid line");
      total += weight;
      if (total > (uint64_t(1) << 58)) throw std::runtime_error("weight overflow risk");
      weights.push_back(weight);
      for (uint32_t sub = mask; sub; sub = (sub - 1) & mask)
        if (sizes.contains(std::popcount(sub))) table[sub][i / 64] |= uint64_t(1) << (i % 64);
    }
    index.assign(size_t(1) << size, -1);
    for (const auto &[mask, bits] : table) {
      index[mask] = static_cast<int32_t>(signatures.size());
      signatures.push_back(bits);
    }
    for (size_t n = 0; n < ns; ++n) {
      Mapping p{};
      uint32_t seen = 0;
      for (int i = 0; i < size; ++i) {
        int v;
        if (!(in >> v) || v < 0 || v >= size || (seen & (uint32_t(1) << v)))
          throw std::runtime_error("seed is not a complete bijection");
        p[i] = static_cast<unsigned char>(v);
        seen |= uint32_t(1) << v;
      }
      seeds.push_back(p);
    }
    std::string extra;
    if (in >> extra) throw std::runtime_error("unexpected trailing input");
  }

  Score score(const Mapping &p) {
    ++evaluations;
    Bits union_{};
    for (auto target : targets) {
      uint32_t moved = 0;
      while (target) {
        auto old = std::countr_zero(target);
        moved |= uint32_t(1) << p[old];
        target &= target - 1;
      }
      int32_t entry = index[moved];
      if (entry >= 0) {
        const Bits &bits = signatures[entry];
        for (int j = 0; j < 4; ++j) union_[j] |= bits[j];
      }
    }
    Score result;
    for (int word = 0; word < 4; ++word) {
      auto bits = union_[word];
      result.raw += std::popcount(bits);
      while (bits) {
        const int i = word * 64 + std::countr_zero(bits);
        result.weighted += weights[i];
        bits &= bits - 1;
      }
    }
    if (evaluations == 1 || result.raw > raw_champion.raw ||
        (result.raw == raw_champion.raw && result.weighted > raw_champion.weighted)) {
      raw_champion = result;
      raw_mapping = p;
    }
    return result;
  }
};

void emit(const std::string &event, const Game &game, const Mapping &p, Score s,
          double seconds, uint64_t restarts, uint64_t checked_states) {
  std::cout << "{\"event\":\"" << event << "\",\"score\":" << s.weighted
            << ",\"raw\":" << s.raw << ",\"evaluations\":" << game.evaluations
            << ",\"seconds\":" << seconds << ",\"restarts\":" << restarts
            << ",\"distinct_local_states\":" << checked_states
            << ",\"maximum_raw_seen\":" << game.raw_champion.raw << ",\"permutation\":[";
  for (int i = 0; i < game.size; ++i) {
    if (i) std::cout << ',';
    std::cout << int(p[i]);
  }
  std::cout << "],\"proposal_only\":true}" << std::endl;
}

int main(int argc, char **argv) {
  try {
    if (argc == 2 && std::string(argv[1]) == "--score-batch") {
      Game game(std::cin);
      for (const auto &p : game.seeds) emit("score", game, p, game.score(p), 0, 0, 0);
      return 0;
    }
    if (argc != 7 || std::string(argv[1]) != "--search")
      throw std::runtime_error("--search INPUT SECONDS MAX_EVALS RNG_SEED THRESHOLD");
    const double seconds = std::stod(argv[3]);
    const uint64_t max_evals = std::stoull(argv[4]);
    const uint64_t random_seed = std::stoull(argv[5]);
    const uint64_t threshold = std::stoull(argv[6]);
    if (!std::isfinite(seconds) || seconds <= 0 || seconds > 600 || !max_evals ||
        max_evals > 1000000000 || !threshold) throw std::runtime_error("unbounded search");
    std::ifstream input(argv[2]);
    if (!input) throw std::runtime_error("input cannot be opened");
    auto began = Clock::now();
    Game game(input);
    if (max_evals < game.seeds.size()) throw std::runtime_error("budget omits mandatory seed scores");
    auto elapsed = [&] { return std::chrono::duration<double>(Clock::now() - began).count(); };
    auto expired = [&] { return game.evaluations >= max_evals || elapsed() >= seconds; };
    std::mt19937_64 random(random_seed);
    std::vector<std::pair<Score, Mapping>> ranking;
    for (const auto &p : game.seeds) ranking.emplace_back(game.score(p), p);
    std::stable_sort(ranking.begin(), ranking.end(), [](const auto &a, const auto &b) {
      return b.first < a.first;
    });
    Mapping best = ranking.front().second;
    Score best_score = ranking.front().first;
    const Score initial = best_score;
    uint64_t restarts = 0;
    std::unordered_set<Mapping, MapHash> visited;
    emit("initial", game, best, best_score, elapsed(), restarts, visited.size());
    while (!expired() && best_score.weighted < threshold) {
      ++restarts;
      size_t keep = std::min<size_t>(64, ranking.size());
      Mapping current = restarts % 4 == 0 ? best : ranking[random() % keep].second;
      if (restarts > keep) {
        unsigned moves = 1 + unsigned(random() % 5);
        for (unsigned j = 0; j < moves; ++j) {
          int a = static_cast<int>(random() % game.size);
          int b = static_cast<int>(random() % (game.size - 1));
          if (b >= a) ++b;
          std::swap(current[a], current[b]);
        }
      }
      Score current_score = game.score(current);
      if (best_score < current_score) {
        best = current;
        best_score = current_score;
        emit("improvement", game, best, best_score, elapsed(), restarts, visited.size());
      }
      if (best_score.weighted >= threshold) break;
      for (int descent = 0; descent < 64 && !expired(); ++descent) {
        if (visited.size() < 500000 && !visited.insert(current).second) break;
        Mapping chosen = current;
        Score chosen_score = current_score;
        for (int a = 0; a < game.size && !expired(); ++a)
          for (int b = a + 1; b < game.size; ++b) {
            if (expired()) break;
            std::swap(current[a], current[b]);
            Score value = game.score(current);
            if (chosen_score < value) { chosen = current; chosen_score = value; }
            std::swap(current[a], current[b]);
          }
        if (!(current_score < chosen_score)) break;
        current = chosen;
        current_score = chosen_score;
        if (best_score < current_score) {
          best = current;
          best_score = current_score;
          emit("improvement", game, best, best_score, elapsed(), restarts, visited.size());
          if (best_score.weighted >= threshold) break;
        }
      }
    }
    emit("raw_champion", game, game.raw_mapping, game.raw_champion,
         elapsed(), restarts, visited.size());
    emit(best_score.weighted >= threshold ? "threshold_proposal" : "budget_exhausted",
         game, best, best_score, elapsed(), restarts, visited.size());
    if (best_score < initial) throw std::runtime_error("best proposal regressed");
    return 0;
  } catch (const std::exception &error) {
    std::cerr << error.what() << '\n';
    return 2;
  }
}
