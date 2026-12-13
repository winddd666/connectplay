// Exact local Maker-Breaker search. Certificates are checked by Python.
// Input records: size state_budget certificate_flag target_count target_masks...
#include <algorithm>
#include <bit>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using Mask = std::uint32_t;
using Key = std::uint64_t;

struct Limit {};
struct Choice { Mask black, white; int move; };

class Game {
 public:
  Game(int size, std::uint64_t budget, std::vector<Mask> targets, bool remember = false)
      : full_((Mask{1} << size) - 1), budget_(budget), targets_(std::move(targets)),
        remember_(remember) {}

  bool safe(Mask black = 0, Mask white = 0) {
    const Key key = pack(black, white);
    const auto found = memo_.find(key);
    if (found != memo_.end()) return found->second;
    if (++visited > budget_) throw Limit{};
    const bool value = solve(black, white);
    memo_.emplace(key, value);
    return value;
  }

  void certificate(bool defender) { collect(0, 0, defender); }
  std::uint64_t visited = 0;
  std::vector<Choice> choices;

 private:
  static Key pack(Mask black, Mask white) { return (Key{white} << 32) | black; }
  static Mask first(Mask bits) { return bits & (~bits + 1); }
  bool won(Mask black) const {
    return std::any_of(targets_.begin(), targets_.end(),
                       [black](Mask t) { return (t & black) == t; });
  }
  bool blocked(Mask white) const {
    return std::all_of(targets_.begin(), targets_.end(),
                       [white](Mask t) { return (t & white) != 0; });
  }
  void record(Mask black, Mask white, Mask move) {
    if (choice_keys_.insert(pack(black, white)).second)
      choices.push_back({black, white, std::countr_zero(move)});
  }
  void remember(Mask black, Mask white, Mask move) {
    if (remember_) decisions_[pack(black, white)] = move;
  }

  bool solve(Mask black, Mask white) {
    std::vector<Mask> live;
    Mask threats = 0;
    for (Mask target : targets_) {
      if (target & white) continue;
      const Mask missing = target & ~black;
      if (!missing) return false;
      live.push_back(target);
      if (std::has_single_bit(missing)) threats |= missing;
    }
    if (live.empty()) return true;
    const bool black_turn = std::popcount(black) == std::popcount(white);
    if (black_turn && threats) {
      remember(black, white, first(threats));
      return false;
    }
    if (!black_turn && threats) {
      if (!std::has_single_bit(threats)) return false;
      const bool value = safe(black, white | threats);
      if (value) remember(black, white, threats);
      return value;
    }
    std::vector<std::pair<std::uint64_t, Mask>> moves;
    for (Mask empty = full_ & ~(black | white); empty; empty &= empty - 1) {
      const Mask bit = first(empty);
      std::uint64_t score = 0;
      for (Mask target : live) {
        if (target & bit) score += std::uint64_t{1} << (3 * std::popcount(target & black));
      }
      moves.emplace_back(score, bit);
    }
    std::sort(moves.begin(), moves.end(), [](const auto& a, const auto& b) {
      return a.first != b.first ? a.first > b.first : a.second < b.second;
    });
    for (const auto& [score, bit] : moves) {
      (void)score;
      if (black_turn && !safe(black | bit, white)) {
        remember(black, white, bit);
        return false;
      }
      if (!black_turn && safe(black, white | bit)) {
        remember(black, white, bit);
        return true;
      }
    }
    return black_turn;
  }

  void collect(Mask black, Mask white, bool defender) {
    if (!seen_.insert(pack(black, white)).second) return;
    if (won(black)) {
      if (defender) throw std::logic_error("unsafe defense leaf");
      return;
    }
    if (blocked(white)) {
      if (!defender) throw std::logic_error("failed attack leaf");
      return;
    }
    const Mask empty = full_ & ~(black | white);
    if (defender) {
      for (Mask available = empty; available; available &= available - 1) {
        const Mask black_bit = first(available);
        const Mask after = black | black_bit;
        if (won(after)) throw std::logic_error("Black wins before response");
        if (!safe(after, white)) throw std::logic_error("missing defense");
        const Mask reply = decisions_.at(pack(after, white));
        record(after, white, reply);
        collect(after, white | reply, defender);
      }
    } else {
      if (safe(black, white)) throw std::logic_error("missing attack");
      const Mask move = decisions_.at(pack(black, white));
      record(black, white, move);
      if (!won(black | move)) {
        for (Mask options = empty & ~move; options; options &= options - 1) {
          collect(black | move, white | first(options), defender);
        }
      }
    }
  }

  Mask full_;
  std::uint64_t budget_;
  std::vector<Mask> targets_;
  bool remember_;
  std::unordered_map<Key, bool> memo_;
  std::unordered_map<Key, Mask> decisions_;
  std::unordered_set<Key> seen_;
  std::unordered_set<Key> choice_keys_;
};

int main() {
  int size, certificate_flag, count;
  std::uint64_t budget;
  while (std::cin >> size >> budget >> certificate_flag >> count) {
    if (size < 2 || size > 24 || size % 2 || count < 0 || count > 10000 ||
        (certificate_flag != 0 && certificate_flag != 1)) return 2;
    std::vector<Mask> targets(count);
    for (auto& target : targets) {
      if (!(std::cin >> target) || !target || (target >> size)) return 2;
    }
    Game game(size, budget, targets, certificate_flag != 0);
    try {
      const bool value = game.safe();
      if (certificate_flag) game.certificate(value);
      std::cout << "{\"status\":\"" << (value ? "safe" : "unsafe")
                << "\",\"visited\":" << game.visited << ",\"choices\":[";
      bool comma = false;
      for (const auto& row : game.choices) {
        if (comma) std::cout << ',';
        comma = true;
        std::cout << '[' << row.black << ',' << row.white << ',' << row.move << ']';
      }
      std::cout << "]}\n";
    } catch (const Limit&) {
      std::cout << "{\"status\":\"unknown\",\"visited\":" << game.visited << "}\n";
    }
    std::cout.flush();
  }
  return std::cin.eof() ? 0 : 2;
}
