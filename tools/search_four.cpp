#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace {

constexpr int kCoreWidth = 6;
constexpr int kCoreHeight = 5;
constexpr int kHalo = 3;
constexpr int kWidth = kCoreWidth + 2 * kHalo;
constexpr int kHeight = kCoreHeight + 2 * kHalo;
constexpr int kSize = kWidth * kHeight;
constexpr int kTarget = 4;

struct Bits {
  std::array<std::uint64_t, 3> words{};

  bool operator==(const Bits&) const = default;

  bool test(int index) const {
    return (words[index / 64] >> (index % 64)) & 1U;
  }

  void set(int index) {
    words[index / 64] |= std::uint64_t{1} << (index % 64);
  }

  int count() const {
    return __builtin_popcountll(words[0]) + __builtin_popcountll(words[1]) +
           __builtin_popcountll(words[2]);
  }
};

Bits operator|(const Bits& left, const Bits& right) {
  return {{left.words[0] | right.words[0], left.words[1] | right.words[1],
           left.words[2] | right.words[2]}};
}

Bits operator&(const Bits& left, const Bits& right) {
  return {{left.words[0] & right.words[0], left.words[1] & right.words[1],
           left.words[2] & right.words[2]}};
}

Bits andNot(const Bits& left, const Bits& right) {
  return {{left.words[0] & ~right.words[0], left.words[1] & ~right.words[1],
           left.words[2] & ~right.words[2]}};
}

struct State {
  Bits black;
  Bits white;
  std::uint8_t outside{};

  bool operator==(const State&) const = default;
};

struct StateHash {
  std::size_t operator()(const State& state) const {
    std::uint64_t value = state.black.words[0] * 0x9e3779b97f4a7c15ULL;
    value ^= state.black.words[1] + 0x9e3779b97f4a7c15ULL + (value << 6) + (value >> 2);
    value ^= state.black.words[2] + 0x9e3779b97f4a7c15ULL + (value << 6) + (value >> 2);
    value ^= state.white.words[0] + 0x9e3779b97f4a7c15ULL + (value << 6) + (value >> 2);
    value ^= state.white.words[1] + 0x9e3779b97f4a7c15ULL + (value << 6) + (value >> 2);
    value ^= state.white.words[2] + 0x9e3779b97f4a7c15ULL + (value << 6) + (value >> 2);
    value ^= state.outside + 0x9e3779b97f4a7c15ULL + (value << 6) + (value >> 2);
    return static_cast<std::size_t>(value);
  }
};

class Search {
 public:
  explicit Search(int maxBlackMoves) : maxBlackMoves_(maxBlackMoves) {
    buildBoard();
  }

  bool solve(int openingX, int openingY, const char* certificatePath) {
    Bits black;
    black.set(index(openingX + kHalo, openingY + kHalo));
    const auto started = std::chrono::steady_clock::now();
    const bool result = whiteTurn({black, {}, 0});
    const auto elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - started);
    std::cout << "core=6x5 halo=12x11 depth=" << maxBlackMoves_ << " result="
              << std::boolalpha << result << " nodes=" << nodes_ << " black_states="
              << blackMemo_.size() << " white_states=" << whiteMemo_.size()
              << " seconds=" << elapsed.count() << '\n';
    if (result) {
      std::unordered_set<State, StateHash> needed;
      std::unordered_set<State, StateHash> whiteStates;
      collectWhite({black, {}, 0}, needed, whiteStates);
      std::cout << "certificate_choices=" << needed.size()
                << " white_states=" << whiteStates.size() << '\n';
      if (certificatePath != nullptr) {
        writeCertificate(certificatePath, openingX, openingY, needed, whiteStates);
      }
    }
    return result;
  }

 private:
  static int index(int x, int y) { return y * kWidth + x; }

  void buildBoard() {
    for (int y = kHalo; y < kHalo + kCoreHeight; ++y) {
      for (int x = kHalo; x < kHalo + kCoreWidth; ++x) {
        core_.set(index(x, y));
      }
    }

    constexpr std::array<std::pair<int, int>, 4> directions{{{1, 0}, {0, 1}, {1, 1},
                                                              {1, -1}}};
    for (const auto [dx, dy] : directions) {
      for (int y = 0; y < kHeight; ++y) {
        for (int x = 0; x < kWidth; ++x) {
          const int endX = x + (kTarget - 1) * dx;
          const int endY = y + (kTarget - 1) * dy;
          if (endX < 0 || endX >= kWidth || endY < 0 || endY >= kHeight) {
            continue;
          }
          Bits line;
          const std::size_t lineIndex = lines_.size();
          for (int offset = 0; offset < kTarget; ++offset) {
            const int point = index(x + offset * dx, y + offset * dy);
            line.set(point);
            linesByPoint_[point].push_back(lineIndex);
            ++lineCounts_[point];
          }
          lines_.push_back(line);
        }
      }
    }

    for (int point = 0; point < kSize; ++point) {
      allOrder_.push_back(point);
      if (core_.test(point)) {
        coreOrder_.push_back(point);
      }
    }
    const auto order = [this](int left, int right) {
      if (lineCounts_[left] != lineCounts_[right]) {
        return lineCounts_[left] > lineCounts_[right];
      }
      const int leftX = left % kWidth;
      const int leftY = left / kWidth;
      const int rightX = right % kWidth;
      const int rightY = right / kWidth;
      const int leftDistance = std::abs(2 * leftX - (kWidth - 1)) +
                               std::abs(2 * leftY - (kHeight - 1));
      const int rightDistance = std::abs(2 * rightX - (kWidth - 1)) +
                                std::abs(2 * rightY - (kHeight - 1));
      return leftDistance < rightDistance;
    };
    std::sort(coreOrder_.begin(), coreOrder_.end(), order);
    std::sort(allOrder_.begin(), allOrder_.end(), order);
  }

  bool hasWin(const Bits& stones) const {
    for (const Bits& line : lines_) {
      if ((stones & line) == line) {
        return true;
      }
    }
    return false;
  }

  std::vector<int> winningMoves(const Bits& stones, const Bits& occupied) const {
    Bits found;
    for (const Bits& line : lines_) {
      const Bits own = stones & line;
      if (own.count() != kTarget - 1) {
        continue;
      }
      const Bits missing = andNot(line, stones);
      if ((missing & occupied).count() == 0) {
        found = found | missing;
      }
    }
    std::vector<int> result;
    for (int point = 0; point < kSize; ++point) {
      if (found.test(point)) {
        result.push_back(point);
      }
    }
    return result;
  }

  std::vector<int> blackCandidates(const State& state, const Bits& occupied) const {
    std::vector<std::pair<int, int>> scored;
    for (int move : coreOrder_) {
      if (occupied.test(move)) {
        continue;
      }
      Bits next = state.black;
      next.set(move);
      const int threats = static_cast<int>(winningMoves(next, next | state.white).size());
      int potential = 0;
      for (const std::size_t lineIndex : linesByPoint_[move]) {
        const Bits& line = lines_[lineIndex];
        if (!line.test(move) || (line & state.white).count() != 0) {
          continue;
        }
        potential += (line & next).count();
      }
      scored.emplace_back(-(threats * 1000 + potential * 10 + lineCounts_[move]), move);
    }
    std::sort(scored.begin(), scored.end());
    std::vector<int> result;
    result.reserve(scored.size());
    for (const auto [score, move] : scored) {
      static_cast<void>(score);
      result.push_back(move);
    }
    return result;
  }

  bool blackTurn(const State& state) {
    ++nodes_;
    if (const auto found = blackMemo_.find(state); found != blackMemo_.end()) {
      return found->second;
    }
    const Bits occupied = state.black | state.white;
    const std::vector<int> wins = winningMoves(state.black, occupied);
    if (!wins.empty()) {
      blackMemo_.emplace(state, true);
      return true;
    }
    if (state.black.count() >= maxBlackMoves_) {
      blackMemo_.emplace(state, false);
      return false;
    }

    const std::vector<int> whiteThreats = winningMoves(state.white, occupied);
    if (whiteThreats.size() > 1 ||
        (whiteThreats.size() == 1 && !core_.test(whiteThreats.front()))) {
      blackMemo_.emplace(state, false);
      return false;
    }
    const std::vector<int> candidates = whiteThreats.empty()
                                            ? blackCandidates(state, occupied)
                                            : whiteThreats;
    for (int move : candidates) {
      if (state.white.test(move)) {
        continue;
      }
      State next = state;
      next.black.set(move);
      if (hasWin(next.black) || whiteTurn(next)) {
        if (whiteThreats.empty()) {
          choices_.insert_or_assign(state, move);
        }
        blackMemo_.emplace(state, true);
        return true;
      }
    }
    blackMemo_.emplace(state, false);
    return false;
  }

  bool whiteTurn(const State& state) {
    ++nodes_;
    if (const auto found = whiteMemo_.find(state); found != whiteMemo_.end()) {
      return found->second;
    }
    const Bits occupied = state.black | state.white;
    if (!winningMoves(state.white, occupied).empty() || state.outside + 1 >= kTarget) {
      whiteMemo_.emplace(state, false);
      return false;
    }

    const std::vector<int> blackThreats = winningMoves(state.black, occupied);
    if (blackThreats.size() > 1) {
      whiteMemo_.emplace(state, true);
      return true;
    }
    if (blackThreats.size() == 1) {
      State next = state;
      const int forced = blackThreats.front();
      next.white.set(forced);
      if (!core_.test(forced)) {
        ++next.outside;
      }
      const bool result = blackTurn(next);
      whiteMemo_.emplace(state, result);
      return result;
    }

    State pass = state;
    ++pass.outside;
    if (!blackTurn(pass)) {
      whiteMemo_.emplace(state, false);
      return false;
    }
    for (int move : allOrder_) {
      if (occupied.test(move)) {
        continue;
      }
      State next = state;
      next.white.set(move);
      if (!core_.test(move)) {
        ++next.outside;
      }
      if (next.outside >= kTarget || hasWin(next.white) || !blackTurn(next)) {
        whiteMemo_.emplace(state, false);
        return false;
      }
    }
    whiteMemo_.emplace(state, true);
    return true;
  }

  void collectBlack(const State& state, std::unordered_set<State, StateHash>& needed,
                    std::unordered_set<State, StateHash>& whiteStates) {
    const Bits occupied = state.black | state.white;
    if (!winningMoves(state.black, occupied).empty()) {
      return;
    }
    const std::vector<int> whiteThreats = winningMoves(state.white, occupied);
    int move;
    if (whiteThreats.size() == 1) {
      move = whiteThreats.front();
    } else {
      const auto found = choices_.find(state);
      if (found == choices_.end()) {
        std::cerr << "missing certificate choice\n";
        std::abort();
      }
      if (!needed.insert(state).second) {
        return;
      }
      move = found->second;
    }
    State next = state;
    next.black.set(move);
    if (!hasWin(next.black)) {
      collectWhite(next, needed, whiteStates);
    }
  }

  void collectWhite(const State& state, std::unordered_set<State, StateHash>& needed,
                    std::unordered_set<State, StateHash>& whiteStates) {
    if (!whiteStates.insert(state).second) {
      return;
    }
    const Bits occupied = state.black | state.white;
    const std::vector<int> blackThreats = winningMoves(state.black, occupied);
    if (blackThreats.size() > 1) {
      return;
    }
    if (blackThreats.size() == 1) {
      State next = state;
      const int forced = blackThreats.front();
      next.white.set(forced);
      if (!core_.test(forced)) {
        ++next.outside;
      }
      collectBlack(next, needed, whiteStates);
      return;
    }
    State pass = state;
    ++pass.outside;
    collectBlack(pass, needed, whiteStates);
    for (int move : allOrder_) {
      if (occupied.test(move)) {
        continue;
      }
      State next = state;
      next.white.set(move);
      if (!core_.test(move)) {
        ++next.outside;
      }
      collectBlack(next, needed, whiteStates);
    }
  }

  void writeCertificate(const char* path, int openingX, int openingY,
                        const std::unordered_set<State, StateHash>& needed,
                        const std::unordered_set<State, StateHash>& whiteStates) const {
    std::vector<State> states(needed.begin(), needed.end());
    const auto less = [](const State& left, const State& right) {
      const auto leftKey = std::tuple{left.black.words[0], left.black.words[1],
                                      left.black.words[2], left.white.words[0],
                                      left.white.words[1], left.white.words[2], left.outside};
      const auto rightKey = std::tuple{right.black.words[0], right.black.words[1],
                                       right.black.words[2], right.white.words[0],
                                       right.white.words[1], right.white.words[2], right.outside};
      return leftKey < rightKey;
    };
    std::sort(states.begin(), states.end(), less);
    std::vector<State> sortedWhite(whiteStates.begin(), whiteStates.end());
    std::sort(sortedWhite.begin(), sortedWhite.end(), less);

    std::ofstream output(path);
    if (!output) {
      std::cerr << "cannot write certificate: " << path << '\n';
      std::abort();
    }
    output << "connectplay-g4-v2\n";
    output << kCoreWidth << ' ' << kCoreHeight << ' ' << kHalo << ' ' << maxBlackMoves_
           << ' ' << openingX << ' ' << openingY << '\n';
    output << states.size() << ' ' << sortedWhite.size() << '\n';
    for (const State& state : states) {
      const int move = choices_.at(state);
      output << "C " << state.black.words[0] << ' ' << state.black.words[1] << ' '
             << state.black.words[2] << ' ' << state.white.words[0] << ' '
             << state.white.words[1] << ' ' << state.white.words[2] << ' '
             << static_cast<int>(state.outside) << ' ' << move << '\n';
    }
    for (const State& state : sortedWhite) {
      output << "W " << state.black.words[0] << ' ' << state.black.words[1] << ' '
             << state.black.words[2] << ' ' << state.white.words[0] << ' '
             << state.white.words[1] << ' ' << state.white.words[2] << ' '
             << static_cast<int>(state.outside) << '\n';
    }
  }

  int maxBlackMoves_;
  Bits core_;
  std::vector<Bits> lines_;
  std::array<std::vector<std::size_t>, kSize> linesByPoint_;
  std::array<int, kSize> lineCounts_{};
  std::vector<int> coreOrder_;
  std::vector<int> allOrder_;
  std::unordered_map<State, bool, StateHash> blackMemo_;
  std::unordered_map<State, bool, StateHash> whiteMemo_;
  std::unordered_map<State, int, StateHash> choices_;
  std::uint64_t nodes_{};
};

}  // namespace

int main(int argc, char** argv) {
  const int depth = argc > 1 ? std::stoi(argv[1]) : 5;
  const int openingX = argc > 2 ? std::stoi(argv[2]) : 2;
  const int openingY = argc > 3 ? std::stoi(argv[3]) : 2;
  const char* certificatePath = argc > 4 ? argv[4] : nullptr;
  Search search(depth);
  return search.solve(openingX, openingY, certificatePath) ? 0 : 1;
}
