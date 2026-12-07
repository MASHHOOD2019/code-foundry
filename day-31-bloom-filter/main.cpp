// Author: Mashhood Ali
// Day 31 - Bloom filter demo: sizing, no false negatives, and a
// measured false-positive rate against the 1% target.
//
// Compile and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o bloom_demo
//   ./bloom_demo

#include <cassert>
#include <cmath>
#include <iostream>
#include <string>

#include "bloom_filter.hpp"

namespace {

void check(bool condition, const char* label) {
    assert(condition);
    std::cout << label << " check passed.\n";
}

}  // namespace

int main() {
    constexpr std::size_t kExpectedItems = 1000;
    constexpr double kTargetRate = 0.01;

    BloomFilter filter(kExpectedItems, kTargetRate);
    std::cout << "filter: " << filter.bit_count() << " bits, "
              << filter.hash_count() << " hash functions for "
              << kExpectedItems << " items at p=" << kTargetRate << "\n";

    // Sizing: optimal m for n=1000, p=0.01 is 9586 bits, k=7.
    check(filter.bit_count() == 9586, "optimal bit count");
    check(filter.hash_count() == 7, "optimal hash count");

    // Insert 1000 distinct keys.
    for (std::size_t i = 0; i < kExpectedItems; ++i) {
        filter.add("user:" + std::to_string(i));
    }

    // No false negatives: every inserted key must test positive.
    for (std::size_t i = 0; i < kExpectedItems; ++i) {
        assert(filter.possibly_contains("user:" + std::to_string(i)));
    }
    check(true, "no false negatives over 1000 inserted keys");

    // Absent keys never seen before: these can only be false
    // positives, never true positives.
    check(!filter.possibly_contains("user:1000"), "absent key rejected");
    check(!filter.possibly_contains(""), "empty key rejected");
    check(!filter.possibly_contains("USER:0"), "case differs, rejected");

    // Measure the real false-positive rate on 10000 unseen keys.
    // At p=0.01 the expectation is ~100; allow up to 2x as slack
    // for sampling noise (standard deviation is about 10).
    std::size_t false_positives = 0;
    constexpr std::size_t kProbes = 10000;
    for (std::size_t i = 0; i < kProbes; ++i) {
        if (filter.possibly_contains("probe:" + std::to_string(i))) {
            ++false_positives;
        }
    }
    const double measured =
        static_cast<double>(false_positives) / static_cast<double>(kProbes);
    std::cout << "measured false-positive rate: " << measured << " ("
              << false_positives << "/" << kProbes << " probes)\n";
    std::cout << "theoretical rate at this fill: "
              << filter.expected_false_positive_rate() << "\n";
    check(measured < 2.0 * kTargetRate, "false-positive rate within 2x target");

    // The count estimate from the fill ratio should be near 1000.
    const double estimate = filter.estimated_count();
    std::cout << "estimated element count: " << estimate << "\n";
    check(std::abs(estimate - 1000.0) < 100.0, "count estimate within 10%");

    // Guards: bad construction is rejected.
    bool threw = false;
    try {
        BloomFilter bad(0, 0.01);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    check(threw, "zero expected items rejected");
    threw = false;
    try {
        BloomFilter bad(100, 1.5);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    check(threw, "false-positive rate outside (0, 1) rejected");

    std::cout << "All Bloom filter checks passed.\n";
    return 0;
}
