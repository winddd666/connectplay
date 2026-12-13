// Complete capability census for one fixed residual strategy.
//
// Input on stdin:
//   size declared_count [declared...] maximal_count [maximal...]
//
// A mask M is protected by the fixed strategy exactly when no reachable black
// mask contains it; the MAXIMAL reachable black masks from local_capability
// decide that, because M subset of b and b subset of b' implies M subset of b'.
// So we mark every maximal mask and take the downward closure -- everything
// marked is reachable-for-black, everything unmarked is protected.
//
// The downward closure runs on a 2^size bit array in DECREASING mask order:
// mask ^ bit is smaller, so it is still ahead of us in that order and gets its
// own turn to propagate.  This makes the census exact over all 2^size masks,
// not a sample.
//
// Reported: protected/covered counts per popcount, whether every declared
// target is protected (a self-check), and the protected masks that contain no
// declared target -- the genuinely incidental capability, which monotonicity
// alone does not give.
#include <algorithm>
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
    std::cerr << "size " << size << " too large for a 2^size census\n";
    return 1;
  }
  std::vector<Mask> declared(declared_count);
  for (Mask& target : declared) std::cin >> target;
  std::size_t maximal_count = 0;
  std::cin >> maximal_count;
  std::vector<Mask> maximal(maximal_count);
  for (Mask& mask : maximal) std::cin >> mask;

  const std::size_t total = std::size_t{1} << size;
  std::vector<std::uint64_t> covered((total + 63) / 64, 0);
  auto set = [&covered](Mask mask) { covered[mask >> 6] |= std::uint64_t{1} << (mask & 63); };
  auto get = [&covered](Mask mask) {
    return (covered[mask >> 6] >> (mask & 63)) & 1;
  };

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

  std::vector<std::size_t> protected_by_size(size + 1, 0), covered_by_size(size + 1, 0);
  std::vector<std::size_t> free_by_size(size + 1, 0);
  std::vector<Mask> free_samples;

  for (std::size_t i = 0; i < total; ++i) {
    const Mask mask = static_cast<Mask>(i);
    const unsigned count = static_cast<unsigned>(std::popcount(mask));
    bool contains = false;
    for (Mask target : declared)
      if ((mask & target) == target) {
        contains = true;
        break;
      }
    if (get(mask)) {
      ++covered_by_size[count];
    } else {
      ++protected_by_size[count];
      if (!contains) {
        ++free_by_size[count];
        if (free_samples.size() < 40) free_samples.push_back(mask);
      }
    }
  }

  std::cout << "size " << size << "\n";
  std::cout << "declared_count " << declared_count << "\n";
  std::cout << "maximal_count " << maximal_count << "\n";
  bool all_declared_protected = true;
  for (Mask target : declared)
    if (get(target)) all_declared_protected = false;
  std::cout << "all_declared_protected " << (all_declared_protected ? 1 : 0) << "\n";
  std::cout << "census\n";
  for (unsigned k = 0; k <= size; ++k) {
    std::cout << "  " << k << " protected " << protected_by_size[k] << " covered "
              << covered_by_size[k] << " protected_without_declared " << free_by_size[k]
              << "\n";
  }
  std::cout << "free_samples";
  for (Mask mask : free_samples) std::cout << ' ' << mask;
  std::cout << "\n";
  return 0;
}
