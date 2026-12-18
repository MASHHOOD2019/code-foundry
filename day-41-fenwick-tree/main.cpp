// Author: Mashhood Ali
// Day 41 - Fenwick tree demo: prefix and range sums, point
// updates, order statistics with find_kth (the k-th unit of
// mass, like finding the median of a frequency table), rejected
// out-of-range access, and a randomized differential test
// against a naive array.
//
// Compile and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o fenwick_demo
//   ./fenwick_demo

#include <cassert>
#include <cstddef>
#include <iostream>
#include <random>
#include <stdexcept>
#include <vector>

#include "fenwick_tree.hpp"

namespace {

void check(bool condition, const char* label) {
    assert(condition);
    std::cout << label << " check passed.\n";
}

template <typename F>
bool throws_out_of_range(F&& f) {
    try {
        f();
    } catch (const std::out_of_range&) {
        return true;
    }
    return false;
}

}  // namespace

int main() {
    // Basic sums over a known array.
    FenwickTree tree(std::vector<long long>{3, 2, -1, 6, 5, 4, -3, 3});
    check(tree.size() == 8, "size");
    check(tree.prefix_sum(0) == 3, "prefix sum of first element");
    check(tree.prefix_sum(3) == 10, "prefix sum to index 3");
    check(tree.range_sum(2, 5) == 14, "range sum [2, 5]");
    check(tree.range_sum(4, 4) == 5, "single-element range sum");
    check(tree.total() == 19, "total");

    // Point updates and assignment.
    tree.add(2, 10);  // -1 -> 9
    check(tree.get(2) == 9, "add updates the element");
    check(tree.total() == 29, "total after add");
    tree.set(0, 0);
    check(tree.prefix_sum(1) == 2, "prefix sum after set");
    check(tree.total() == 26, "total after set");

    // Empty and single-element trees.
    FenwickTree empty(0);
    check(empty.empty() && empty.total() == 0, "empty tree");
    FenwickTree single(std::vector<long long>{42});
    check(single.prefix_sum(0) == 42 && single.find_kth(42) == 0,
          "single element");

    // Out-of-range access is rejected, not silently clipped.
    check(throws_out_of_range([&] { tree.prefix_sum(8); }),
          "prefix_sum past the end throws");
    check(throws_out_of_range([&] { tree.add(8, 1); }),
          "add past the end throws");
    check(throws_out_of_range([&] { tree.range_sum(5, 2); }),
          "reversed range throws");

    // find_kth on a frequency table: counts per bucket, so
    // find_kth finds which bucket the k-th item falls in.
    FenwickTree freq(std::vector<long long>{0, 3, 0, 5, 2});
    check(freq.find_kth(1) == 1, "find_kth(1) skips empty bucket");
    check(freq.find_kth(3) == 1, "find_kth at bucket boundary");
    check(freq.find_kth(4) == 3, "find_kth into next bucket");
    check(freq.find_kth(10) == 4, "find_kth of the last item");
    check(throws_out_of_range([&] { freq.find_kth(0); }),
          "find_kth(0) throws");
    check(throws_out_of_range([&] { freq.find_kth(11); }),
          "find_kth past total throws");

    // find_kth refuses to guess when prefix sums can decrease.
    FenwickTree with_negative(std::vector<long long>{5, -2, 5});
    bool logic_thrown = false;
    try {
        with_negative.find_kth(3);
    } catch (const std::logic_error&) {
        logic_thrown = true;
    }
    check(logic_thrown, "find_kth with a negative element throws");
    with_negative.set(1, 0);
    check(with_negative.find_kth(6) == 2,
          "find_kth works again once negatives are gone");

    // Randomized differential test against a naive array:
    // 50,000 mixed updates and queries, every answer compared.
    std::mt19937 rng(41);
    const std::size_t n = 500;
    std::vector<long long> naive(n, 0);
    FenwickTree big(n);
    std::uniform_int_distribution<std::size_t> pick_index(0, n - 1);
    std::uniform_int_distribution<long long> pick_delta(-100, 100);
    std::uniform_int_distribution<int> pick_op(0, 2);
    for (int step = 0; step < 50000; ++step) {
        const int op = pick_op(rng);
        if (op == 0) {
            const std::size_t i = pick_index(rng);
            const long long delta = pick_delta(rng);
            big.add(i, delta);
            naive[i] += delta;
        } else if (op == 1) {
            const std::size_t i = pick_index(rng);
            long long expected = 0;
            for (std::size_t j = 0; j <= i; ++j) {
                expected += naive[j];
            }
            assert(big.prefix_sum(i) == expected);
        } else {
            std::size_t l = pick_index(rng);
            std::size_t r = pick_index(rng);
            if (l > r) {
                std::swap(l, r);
            }
            long long expected = 0;
            for (std::size_t j = l; j <= r; ++j) {
                expected += naive[j];
            }
            assert(big.range_sum(l, r) == expected);
        }
    }
    std::cout << "Randomized differential test (50,000 operations "
                 "against a naive array) passed.\n";

    // Randomized find_kth against a linear scan.
    std::vector<long long> counts(n);
    std::uniform_int_distribution<long long> pick_count(0, 20);
    long long total = 0;
    for (std::size_t i = 0; i < n; ++i) {
        counts[i] = pick_count(rng);
        total += counts[i];
    }
    FenwickTree counts_tree(counts);
    std::uniform_int_distribution<long long> pick_k(1, total);
    for (int trial = 0; trial < 2000; ++trial) {
        const long long k = pick_k(rng);
        long long running = 0;
        std::size_t expected = 0;
        for (std::size_t i = 0; i < n; ++i) {
            running += counts[i];
            if (running >= k) {
                expected = i;
                break;
            }
        }
        assert(counts_tree.find_kth(k) == expected);
    }
    std::cout << "Randomized find_kth test (2,000 lookups against "
                 "a linear scan) passed.\n";

    std::cout << "All Fenwick tree checks passed.\n";
    return 0;
}
