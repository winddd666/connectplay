// Exact bounded Maker/Defender search with a budget on quiet Maker moves.
// A quiet move neither wins immediately nor creates an unblocked singleton.
#include <algorithm>
#include <bit>
#include <charconv>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <new>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

using Mask = unsigned __int128;

static unsigned popcount(Mask value) {
  return std::popcount(static_cast<std::uint64_t>(value)) +
         std::popcount(static_cast<std::uint64_t>(value >> 64));
}

static unsigned first_index(Mask value) {
  const auto low = static_cast<std::uint64_t>(value);
  return low ? std::countr_zero(low)
             : 64u + std::countr_zero(static_cast<std::uint64_t>(value >> 64));
}

static std::string decimal(Mask value) {
  if (!value) return "0";
  std::string result;
  while (value) {
    result.push_back(static_cast<char>('0' + value % 10));
    value /= 10;
  }
  std::reverse(result.begin(), result.end());
  return result;
}

static bool parse_mask(std::string_view text, Mask& result) {
  if (text.empty()) return false;
  constexpr Mask maximum = ~Mask{0};
  Mask value = 0;
  for (char byte : text) {
    if (byte < '0' || byte > '9') return false;
    const unsigned digit = static_cast<unsigned>(byte - '0');
    if (value > (maximum - digit) / 10) return false;
    value = value * 10 + digit;
  }
  result = value;
  return true;
}

struct State {
  Mask black;
  Mask white;
  unsigned quiet;
  bool operator==(const State&) const = default;
};

struct StateHash {
  std::size_t operator()(const State& state) const {
    auto mix = [](std::size_t seed, std::uint64_t value) {
      return seed ^ (value + 0x9e3779b97f4a7c15ULL + (seed << 6) + (seed >> 2));
    };
    std::size_t hash = 0x243f6a8885a308d3ULL;
    hash = mix(hash, static_cast<std::uint64_t>(state.black));
    hash = mix(hash, static_cast<std::uint64_t>(state.black >> 64));
    hash = mix(hash, static_cast<std::uint64_t>(state.white));
    hash = mix(hash, static_cast<std::uint64_t>(state.white >> 64));
    return mix(hash, state.quiet);
  }
};

enum class Value : std::uint8_t { refuted, provisional_attack, unknown };

struct Reply {
  unsigned maker;
  unsigned defender;
  State child;
};

class Game {
 public:
  Game(unsigned size, std::uint64_t state_limit, double seconds,
       std::vector<Mask> targets, unsigned quiet_budget, bool certificate)
      : size_(size),
        full_(size == 128 ? ~Mask{0} : (Mask{1} << size) - 1),
        state_limit_(state_limit),
        deadline_(Clock::now() + std::chrono::duration_cast<Clock::duration>(
                                    std::chrono::duration<double>(seconds))),
        targets_(std::move(targets)),
        quiet_budget_(quiet_budget),
        certificate_(certificate) {}

  Value solve() { return solve_state({0, 0, quiet_budget_}); }

  void write_json(Value root) const {
    std::cout << "{\"schema\":\"connectplay-quiet-budget-refutation128-v1\""
              << ",\"board_size\":" << size_ << ",\"raw_targets\":[";
    for (std::size_t i = 0; i < targets_.size(); ++i) {
      if (i) std::cout << ',';
      std::cout << decimal(targets_[i]);
    }
    std::cout << "],\"quiet_budget\":" << quiet_budget_ << ",\"status\":\""
              << name(root) << "\",\"reason\":\"" << reason_ << '"'
              << ",\"visited\":" << visited_ << ",\"memo_hits\":" << memo_hits_
              << ",\"maker_actions\":" << maker_actions_
              << ",\"quiet_actions\":" << quiet_actions_
              << ",\"forced_actions\":" << forced_actions_
              << ",\"defender_replies_tested\":" << defender_replies_tested_;
    if (root == Value::refuted && certificate_) write_certificate();
    std::cout << "}\n";
  }

 private:
  using Clock = std::chrono::steady_clock;

  static const char* name(Value value) {
    if (value == Value::refuted) return "refuted";
    if (value == Value::provisional_attack) return "provisional_attack";
    return "unknown";
  }

  Value limited() {
    if (!reason_.empty()) return Value::unknown;
    if (visited_ >= state_limit_) {
      reason_ = "state_limit";
      return Value::unknown;
    }
    if (Clock::now() >= deadline_) {
      reason_ = "time_limit";
      return Value::unknown;
    }
    return Value::refuted;
  }

  Value remember(const State& state, Value value, std::vector<Reply> replies = {}) {
    memo_.emplace(state, value);
    if (value == Value::refuted && certificate_) refutations_.emplace(state, std::move(replies));
    return value;
  }

  Value solve_state(const State& state) {
    if (const auto found = memo_.find(state); found != memo_.end()) {
      ++memo_hits_;
      return found->second;
    }
    if (limited() == Value::unknown) return Value::unknown;
    ++visited_;

    std::vector<Mask> live;
    live.reserve(targets_.size());
    for (Mask target : targets_) {
      if (target & state.white) continue;
      const Mask remaining = target & ~state.black;
      if (popcount(remaining) <= 1)
        return remember(state, Value::provisional_attack);
      live.push_back(remaining);
    }
    if (live.empty()) return remember(state, Value::refuted);

    const Mask free = full_ & ~(state.black | state.white);
    Mask moves = state.quiet ? free : 0;
    if (!state.quiet)
      for (Mask edge : live)
        if (popcount(edge) == 2) moves |= edge;

    std::vector<Reply> refutations;
    bool unknown_move = false;
    for (Mask pending = moves; pending; pending &= pending - 1) {
      if (limited() == Value::unknown) return Value::unknown;
      const Mask move = pending & (~pending + 1);
      ++maker_actions_;
      Mask threats = 0;
      for (Mask edge : live)
        if ((edge & move) && popcount(edge) == 2) threats |= edge ^ move;
      if (popcount(threats) >= 2)
        return remember(state, Value::provisional_attack);

      if (threats) {
        ++forced_actions_;
        const Mask reply = threats;
        const State child{state.black | move, state.white | reply, state.quiet};
        const Value value = solve_state(child);
        if (value == Value::provisional_attack)
          return remember(state, Value::provisional_attack);
        if (value == Value::unknown) {
          if (!reason_.empty()) return Value::unknown;
          unknown_move = true;
        } else {
          refutations.push_back({first_index(move), first_index(reply), child});
        }
        continue;
      }

      ++quiet_actions_;
      bool refuted_move = false;
      bool unknown_reply = false;
      Reply selected{};
      std::vector<std::pair<unsigned, Mask>> replies;
      for (Mask pending_replies = free ^ move; pending_replies;
           pending_replies &= pending_replies - 1) {
        const Mask reply = pending_replies & (~pending_replies + 1);
        unsigned score = 0;
        for (Mask edge : live) score += bool(edge & reply);
        replies.emplace_back(score, reply);
      }
      std::sort(replies.begin(), replies.end(), [](const auto& left, const auto& right) {
        if (left.first != right.first) return left.first > right.first;
        return left.second < right.second;
      });
      for (const auto& [score, reply] : replies) {
        (void)score;
        if (limited() == Value::unknown) return Value::unknown;
        ++defender_replies_tested_;
        const State child{state.black | move, state.white | reply, state.quiet - 1};
        const Value value = solve_state(child);
        if (value == Value::refuted) {
          selected = {first_index(move), first_index(reply), child};
          refuted_move = true;
          break;
        }
        if (value == Value::unknown) {
          if (!reason_.empty()) return Value::unknown;
          unknown_reply = true;
        }
      }
      if (refuted_move) {
        refutations.push_back(selected);
      } else if (unknown_reply) {
        unknown_move = true;
      } else {
        return remember(state, Value::provisional_attack);
      }
    }
    if (unknown_move) return Value::unknown;
    return remember(state, Value::refuted, std::move(refutations));
  }

  void write_state(const State& state) const {
    std::cout << '[' << decimal(state.black) << ',' << decimal(state.white) << ','
              << state.quiet << ']';
  }

  void write_certificate() const {
    const State root{0, 0, quiet_budget_};
    std::vector<State> pending{root};
    std::unordered_set<State, StateHash> seen;
    std::vector<State> nodes;
    while (!pending.empty()) {
      const State state = pending.back();
      pending.pop_back();
      if (!seen.insert(state).second) continue;
      nodes.push_back(state);
      const auto found = refutations_.find(state);
      if (found == refutations_.end())
        throw std::logic_error("missing refutation state while writing certificate");
      for (const Reply& reply : found->second) pending.push_back(reply.child);
    }
    std::sort(nodes.begin(), nodes.end(), [](const State& left, const State& right) {
      if (left.black != right.black) return left.black < right.black;
      if (left.white != right.white) return left.white < right.white;
      return left.quiet < right.quiet;
    });
    std::cout << ",\"nodes\":[";
    for (std::size_t i = 0; i < nodes.size(); ++i) {
      if (i) std::cout << ',';
      const State& state = nodes[i];
      const auto& replies = refutations_.at(state);
      std::cout << "{\"state\":";
      write_state(state);
      std::cout << ",\"replies\":[";
      for (std::size_t j = 0; j < replies.size(); ++j) {
        if (j) std::cout << ',';
        const Reply& reply = replies[j];
        std::cout << '[' << reply.maker << ',' << reply.defender << ',';
        write_state(reply.child);
        std::cout << ']';
      }
      std::cout << "]}";
    }
    std::cout << ']';
  }

  unsigned size_;
  Mask full_;
  std::uint64_t state_limit_;
  Clock::time_point deadline_;
  std::vector<Mask> targets_;
  unsigned quiet_budget_;
  bool certificate_;
  std::string reason_;
  std::uint64_t visited_ = 0;
  std::uint64_t memo_hits_ = 0;
  std::uint64_t maker_actions_ = 0;
  std::uint64_t quiet_actions_ = 0;
  std::uint64_t forced_actions_ = 0;
  std::uint64_t defender_replies_tested_ = 0;
  std::unordered_map<State, Value, StateHash> memo_;
  std::unordered_map<State, std::vector<Reply>, StateHash> refutations_;
};

int main() {
  unsigned size = 0, quiet = 0, certificate = 0, count = 0;
  std::uint64_t state_limit = 0;
  double seconds = 0;
  if (!(std::cin >> size >> state_limit >> seconds >> quiet >> certificate >> count) ||
      size < 2 || size > 128 || size % 2 || !state_limit || seconds <= 0 ||
      quiet > size / 2 || certificate > 1 || !count)
    return 2;
  const Mask full = size == 128 ? ~Mask{0} : (Mask{1} << size) - 1;
  std::vector<Mask> targets;
  targets.reserve(count);
  for (unsigned i = 0; i < count; ++i) {
    std::string token;
    Mask target = 0;
    if (!(std::cin >> token) || !parse_mask(token, target) || !target || (target & ~full))
      return 2;
    targets.push_back(target);
  }
  try {
    Game game(size, state_limit, seconds, targets, quiet, certificate != 0);
    const Value result = game.solve();
    game.write_json(result);
  } catch (const std::bad_alloc&) {
    std::cout << "{\"schema\":\"connectplay-quiet-budget-refutation128-v1\","
                 "\"board_size\":"
              << size << ",\"raw_targets\":[";
    for (std::size_t i = 0; i < targets.size(); ++i) {
      if (i) std::cout << ',';
      std::cout << decimal(targets[i]);
    }
    std::cout << "],\"quiet_budget\":" << quiet
              << ",\"status\":\"unknown\",\"reason\":\"memory_limit\"}\n";
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 3;
  }
  return 0;
}
