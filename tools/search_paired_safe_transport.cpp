// Proposal-only search for arbitrary label transports on paired 24-cell tiles.
// Python independently replays any positive local defense and all rooted lines.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using Mapping = std::array<unsigned char, 24>;
using Signature = std::array<uint64_t, 2>;

struct Family {
  int source_index;
  std::vector<uint32_t> targets;
};

struct Case {
  int source_index;
  std::unordered_map<uint32_t, Signature> target_lines;
};

struct Score {
  int covered;
  bool operator<(const Score &other) const { return covered < other.covered; }
};

uint32_t move_mask(uint32_t target, const Mapping &mapping) {
  uint32_t moved = 0;
  while (target) {
    const int old = std::countr_zero(target);
    moved |= uint32_t(1) << mapping[old];
    target &= target - 1;
  }
  return moved;
}

Score score(const Family &family, const Case &problem, const Mapping &mapping) {
  Signature covered{};
  for (const auto target : family.targets) {
    const auto found = problem.target_lines.find(move_mask(target, mapping));
    if (found == problem.target_lines.end()) continue;
    covered[0] |= found->second[0];
    covered[1] |= found->second[1];
  }
  return {std::popcount(covered[0]) + std::popcount(covered[1])};
}

void emit(const char *event, const Case &problem, const Family &family,
          const Mapping &mapping, Score value, uint64_t evaluations,
          std::chrono::steady_clock::time_point started) {
  const double seconds = std::chrono::duration<double>(
      std::chrono::steady_clock::now() - started).count();
  std::cout << "{\"event\":\"" << event << "\",\"case_index\":"
            << problem.source_index << ",\"family_index\":" << family.source_index
            << ",\"covered\":" << value.covered << ",\"evaluations\":"
            << evaluations << ",\"seconds\":" << seconds << ",\"permutation\":[";
  for (int index = 0; index < 24; ++index) {
    if (index) std::cout << ',';
    std::cout << int(mapping[index]);
  }
  std::cout << "]}" << std::endl;
}

int main(int argc, char **argv) {
  try {
    if (argc != 5)
      throw std::runtime_error("INPUT RNG_SEED RESTARTS MAX_EVALUATIONS");
    const uint64_t random_seed = std::stoull(argv[2]);
    const int restarts = std::stoi(argv[3]);
    const uint64_t max_evaluations = std::stoull(argv[4]);
    if (restarts < 1 || restarts > 1000 || max_evaluations < 1 ||
        max_evaluations > 10000000000ULL)
      throw std::runtime_error("invalid bounded search budget");
    std::ifstream input(argv[1]);
    std::string magic;
    int size, family_count, case_count;
    if (!(input >> magic >> size >> family_count >> case_count) ||
        magic != "PAIRED_SAFE_TRANSPORT_HEURISTIC_V1" || size != 24 ||
        family_count < 1 || case_count < 1)
      throw std::runtime_error("invalid input header");
    std::vector<Family> families;
    std::unordered_set<int> target_sizes;
    for (int item = 0; item < family_count; ++item) {
      Family family;
      int count;
      if (!(input >> family.source_index >> count) || count < 1 || count > 1000)
        throw std::runtime_error("invalid family header");
      for (int index = 0; index < count; ++index) {
        uint32_t target;
        if (!(input >> target) || !target || target >> 24)
          throw std::runtime_error("invalid family target");
        family.targets.push_back(target);
        target_sizes.insert(std::popcount(target));
      }
      families.push_back(std::move(family));
    }
    std::vector<Case> cases;
    for (int item = 0; item < case_count; ++item) {
      Case problem;
      int line_count;
      if (!(input >> problem.source_index >> line_count) || line_count != 96)
        throw std::runtime_error("each case needs all 96 rooted lines");
      for (int line = 0; line < line_count; ++line) {
        int parts;
        if (!(input >> parts) || parts < 1 || parts > 7)
          throw std::runtime_error("invalid rooted-line parts");
        for (int part = 0; part < parts; ++part) {
          uint32_t mask;
          if (!(input >> mask) || !mask || mask >> 24 || std::popcount(mask) > 7)
            throw std::runtime_error("invalid local line intersection");
          for (uint32_t subset = mask; subset; subset = (subset - 1) & mask) {
            if (!target_sizes.contains(std::popcount(subset))) continue;
            auto &signature = problem.target_lines[subset];
            signature[line / 64] |= uint64_t(1) << (line % 64);
          }
        }
      }
      cases.push_back(std::move(problem));
    }
    std::string extra;
    if (input >> extra) throw std::runtime_error("unexpected trailing input");

    const auto started = std::chrono::steady_clock::now();
    std::mt19937_64 random(random_seed);
    uint64_t evaluations = 0;
    int best_covered = -1;
    Mapping identity{};
    for (int index = 0; index < 24; ++index) identity[index] = index;
    for (const auto &problem : cases) {
      for (const auto &family : families) {
        for (int restart = 0; restart < restarts && evaluations < max_evaluations;
             ++restart) {
          Mapping current = identity;
          if (restart) std::shuffle(current.begin(), current.end(), random);
          Score current_score = score(family, problem, current);
          ++evaluations;
          if (current_score.covered > best_covered) {
            best_covered = current_score.covered;
            emit("improvement", problem, family, current, current_score,
                 evaluations, started);
          }
          if (current_score.covered == 96) {
            emit("candidate", problem, family, current, current_score,
                 evaluations, started);
            return 0;
          }
          for (int descent = 0; descent < 16 && evaluations < max_evaluations;
               ++descent) {
            Mapping choice = current;
            Score choice_score = current_score;
            for (int left = 0; left < 24 && evaluations < max_evaluations; ++left) {
              for (int right = left + 1;
                   right < 24 && evaluations < max_evaluations; ++right) {
                std::swap(current[left], current[right]);
                const auto value = score(family, problem, current);
                ++evaluations;
                if (choice_score < value) {
                  choice = current;
                  choice_score = value;
                }
                std::swap(current[left], current[right]);
              }
            }
            if (!(current_score < choice_score)) break;
            current = choice;
            current_score = choice_score;
            if (current_score.covered > best_covered) {
              best_covered = current_score.covered;
              emit("improvement", problem, family, current, current_score,
                   evaluations, started);
            }
            if (current_score.covered == 96) {
              emit("candidate", problem, family, current, current_score,
                   evaluations, started);
              return 0;
            }
          }
        }
      }
    }
    std::cout << "{\"event\":\"budget_exhausted\",\"covered\":"
              << best_covered << ",\"evaluations\":" << evaluations
              << ",\"candidate\":false}" << std::endl;
    return 0;
  } catch (const std::exception &error) {
    std::cerr << error.what() << '\n';
    return 2;
  }
}
