// Author: Mashhood Ali
// Day 35 - Lazy segment tree demo: range add + range sum, verified
// against a naive array over 100000 randomized operations, plus
// edge cases (empty tree, single element, full-range updates) and
// a leaderboard-style workload: 100000 players, 20000 range
// bonuses, one final total.
//
// Compile and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o segtree_demo
//   ./segtree_demo

#include <cassert>
#include <cstdint>
#include <iostream>
#include <random>
#include <stdexcept>
#include <vector>

#include "segment_tree.hpp"

namespace {

void check(bool condition, const char* label) {
    assert(condition);
    std::cout << label << " check passed.\n";
}

long long naive_sum(const std::vector<long long>& data, std::size_t left,
                    std::size_t right) {
    long long total = 0;
    for (std::size_t i = left; i <= right; ++i) {
        total += data[i];
    }
    return total;
}

}  // namespace

int main() {
    // Empty tree: queries return 0, updates are no-ops.
    SegmentTree empty({});
    check(empty.size() == 0, "empty tree size");
    check(empty.range_sum(0, 0) == 0, "empty tree sum");
    empty.range_add(0, 0, 5);
    check(empty.range_sum(0, 0) == 0, "empty tree update is a no-op");
    bool threw = false;
    try {
        empty.range_sum(0, 1);
    } catch (const std::out_of_range&) {
        threw = true;
    }
    check(threw, "empty tree out-of-range throws");

    // Single element: a range of one behaves like a plain value.
    SegmentTree single({42});
    check(single.range_sum(0, 0) == 42, "single element sum");
    single.range_add(0, 0, 8);
    check(single.point_query(0) == 50, "single element add");

    // Fixed example, worked by hand:
    //   [1, 3, 5, 7, 9, 11], add 10 to [1, 3]
    //   -> [1, 13, 15, 17, 9, 11], total 66
    SegmentTree tree({1, 3, 5, 7, 9, 11});
    check(tree.range_sum(0, 5) == 36, "initial total");
    check(tree.range_sum(2, 4) == 21, "initial partial sum");
    tree.range_add(1, 3, 10);
    check(tree.range_sum(0, 5) == 66, "total after range add");
    check(tree.range_sum(1, 3) == 45, "updated range sum");
    check(tree.range_sum(0, 0) == 1, "untouched prefix element");
    check(tree.range_sum(4, 5) == 20, "untouched suffix sum");
    check(tree.point_query(2) == 15, "point query after range add");

    // Overlapping updates must compose, including a full-range
    // update that only tags the root.
    tree.range_add(0, 5, 100);
    tree.range_add(2, 2, -50);
    check(tree.range_sum(0, 5) == 66 + 600 - 50, "overlapping adds");
    check(tree.point_query(2) == 15 + 100 - 50, "overlapping point query");

    // Out-of-bounds ranges are rejected, never silently clipped.
    threw = false;
    try {
        tree.range_sum(0, 6);
    } catch (const std::out_of_range&) {
        threw = true;
    }
    check(threw, "range past the end throws");
    threw = false;
    try {
        tree.range_add(3, 2, 1);
    } catch (const std::out_of_range&) {
        threw = true;
    }
    check(threw, "reversed range throws");

    // Randomized differential test: 100000 mixed range adds and
    // range sums on 1000 elements, checked against a naive array
    // after every operation. A fixed seed keeps it reproducible.
    const std::size_t n = 1000;
    std::vector<long long> naive(n);
    std::mt19937_64 rng(20261211);
    std::uniform_int_distribution<long long> value(-100, 100);
    for (long long& x : naive) {
        x = value(rng);
    }
    SegmentTree fuzz(naive);
    std::uniform_int_distribution<std::size_t> index(0, n - 1);
    std::size_t adds = 0;
    std::size_t queries = 0;
    for (int step = 0; step < 100000; ++step) {
        std::size_t left = index(rng);
        std::size_t right = index(rng);
        if (left > right) {
            std::swap(left, right);
        }
        if (step % 3 == 0) {
            const long long delta = value(rng);
            fuzz.range_add(left, right, delta);
            for (std::size_t i = left; i <= right; ++i) {
                naive[i] += delta;
            }
            ++adds;
        } else {
            assert(fuzz.range_sum(left, right) ==
                   naive_sum(naive, left, right));
            ++queries;
        }
    }
    std::cout << "fuzz: " << adds << " range adds, " << queries
              << " range sums, all matched the naive array\n";
    check(fuzz.range_sum(0, n - 1) == naive_sum(naive, 0, n - 1),
          "fuzz final total");

    // Leaderboard workload: 100000 players start at 0, 20000
    // range bonuses of +5 land on random slices, and the total
    // must equal 5 * (sum of slice lengths) exactly.
    const std::size_t players = 100000;
    SegmentTree board(std::vector<long long>(players, 0));
    std::uniform_int_distribution<std::size_t> player(0, players - 1);
    long long expected_total = 0;
    for (int bonus = 0; bonus < 20000; ++bonus) {
        std::size_t left = player(rng);
        std::size_t right = player(rng);
        if (left > right) {
            std::swap(left, right);
        }
        board.range_add(left, right, 5);
        expected_total += 5 * static_cast<long long>(right - left + 1);
    }
    const long long total = board.range_sum(0, players - 1);
    std::cout << "leaderboard total after 20000 bonuses: " << total << '\n';
    check(total == expected_total, "leaderboard total is exact");

    std::cout << "All segment tree checks passed.\n";
    return 0;
}
