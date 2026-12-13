// List the genuinely incidental capability of one fixed residual strategy.
//
// Input on stdin:
//   size declared_count [declared...] maximal_count [maximal...] popcount
//
// A mask is PROTECTED when no reachable black mask contains it; the maximal
// reachable black masks from local_capability decide that by downward closure.
// A protected mask is FREE when it contains no declared target -- the coverage
// that monotonicity alone does not already give.
//
// The closure runs on a 2^size bit array in DECREASING mask order, so mask^bit
// is still ahead and gets its own turn to propagate.  Only masks of the
// requested popcount are printed, so the caller can ask whether the extra
// coverage reaches the sizes a real line actually needs.
#include <bit>
#include <cstdint>
#include <iostream>
#include <vector>

using Mask = std::uint32_t;

int main() {
  std::ios::sync_with_stdio(false);
  unsigned size = 0, declared_count = 0;
  if (!(std::cin >> size >> declared_count)) return 1;
  if (size > 28) {
    std::cerr << "size " << size << " too large for a 2^size closure\n";
    return 1;
  }
  std::vector<Mask> declared(declared_count);
  for (Mask& target : declared) std::cin >> target;
  std::size_t maximal_count = 0;
  std::cin >> maximal_count;
  std::vector<Mask> maximal(maximal_count);
  for (Mask& mask : maximal) std::cin >> mask;
  unsigned wanted = 0;
  std::cin >> wanted;

  const std::size_t total = std::size_t{1} << size;
  std::vector<std::uint64_t> covered((total + 63) / 64, 0);
  auto set = [&covered](Mask mask) { covered[mask >> 6] |= std::uint64_t{1} << (mask & 63); };
  auto get = [&covered](Mask mask) { return (covered[mask >> 6] >> (mask & 63)) & 1; };

  for (Mask mask : maximal) set(mask);
  for (std::size_t i = total; i-- > 0;) {
    const Mask mask = static_cast<Mask>(i);
    if (!get(mask)) continue;
    Mask rest = mask;
    while (rest) {
      const Mask bit = rest & (~rest + 1);
      rest ^= bit;
      set(mask ^ bit);
    }
  }

  // Enumerate exactly the masks of the requested popcount, in increasing order.
  std::size_t free_count = 0;
  Mask mask = static_cast<Mask>((Mask{1} << wanted) - 1);
  const Mask limit = Mask{1} << size;
  while (mask < limit) {
    if (!get(mask)) {
      bool contains = false;
      for (Mask target : declared)
        if ((mask & target) == target) {
          contains = true;
          break;
        }
      if (!contains) {
        std::cout << mask << "\n";
        ++free_count;
      }
    }
    // next mask with the same popcount
    const Mask low = mask & (~mask + 1);
    const Mask ripple = mask + low;
    if (ripple == 0) break;
    mask = ripple | (((mask ^ ripple) >> 2) / low);
  }
  std::cerr << "free_count " << free_count << "\n";
  return 0;
}
