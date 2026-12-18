// Author: Mashhood Ali
// Day 41 - Fenwick tree (binary indexed tree).
//
// A Fenwick tree stores an array of numbers and answers prefix
// sums in O(log n) while still letting single elements change in
// O(log n). A plain array updates in O(1) but needs O(n) per
// prefix sum; a prefix-sum array answers in O(1) but needs O(n)
// per update. The Fenwick tree is the standard middle ground and
// is what sits under order-statistic trees, inversion counting
// and frequency tables in production code.
//
// How it works: internally the array is 1-indexed. Slot i stores
// the sum of the lowbit(i) = i & -i elements ending at i, so a
// prefix sum walks down by clearing the lowest set bit and an
// update walks up by adding it. Each walk touches at most
// log2(n) + 1 slots.
//
// Operations (n = size):
//   add(index, delta)   O(log n)  point update
//   set(index, value)   O(log n)  point assignment
//   prefix_sum(index)   O(log n)  sum of [0, index]
//   range_sum(l, r)     O(log n)  sum of [l, r]
//   total()             O(log n)  sum of everything
//   find_kth(k)         O(log n)  smallest index whose prefix
//                                 sum is >= k (1-based k); needs
//                                 every element >= 0, checked
//   Construction from a vector is O(n): each slot pushes its
//   value into the next slot responsible for covering it,
//   instead of n separate O(log n) updates.
//   Memory is O(n): two arrays of n + 1 numbers.
//
// Indices are 0-based at the API and bounds-checked; out-of-range
// access throws std::out_of_range instead of reading garbage.

#pragma once

#include <cstddef>
#include <stdexcept>
#include <vector>

class FenwickTree {
public:
    explicit FenwickTree(std::size_t size)
        : n_(size), bit_(size + 1, 0), values_(size, 0) {}

    // O(n) build from initial values.
    explicit FenwickTree(const std::vector<long long>& values)
        : n_(values.size()), bit_(values.size() + 1, 0), values_(values) {
        for (std::size_t i = 0; i < n_; ++i) {
            if (values_[i] < 0) {
                ++negative_count_;
            }
            bit_[i + 1] += values_[i];
            const std::size_t parent = (i + 1) + lowbit(i + 1);
            if (parent <= n_) {
                bit_[parent] += bit_[i + 1];
            }
        }
    }

    std::size_t size() const { return n_; }
    bool empty() const { return n_ == 0; }

    void add(std::size_t index, long long delta) {
        check_index(index);
        if (values_[index] < 0 && values_[index] + delta >= 0) {
            --negative_count_;
        } else if (values_[index] >= 0 && values_[index] + delta < 0) {
            ++negative_count_;
        }
        values_[index] += delta;
        for (std::size_t i = index + 1; i <= n_; i += lowbit(i)) {
            bit_[i] += delta;
        }
    }

    void set(std::size_t index, long long value) {
        check_index(index);
        add(index, value - values_[index]);
    }

    long long get(std::size_t index) const {
        check_index(index);
        return values_[index];
    }

    // Sum of elements [0, index]. Inclusive on both ends.
    long long prefix_sum(std::size_t index) const {
        check_index(index);
        long long sum = 0;
        for (std::size_t i = index + 1; i > 0; i -= lowbit(i)) {
            sum += bit_[i];
        }
        return sum;
    }

    // Sum of elements [left, right]. Inclusive on both ends.
    long long range_sum(std::size_t left, std::size_t right) const {
        check_index(left);
        check_index(right);
        if (left > right) {
            throw std::out_of_range("range_sum: left > right");
        }
        const long long up_to_right = prefix_sum(right);
        const long long before_left = left == 0 ? 0 : prefix_sum(left - 1);
        return up_to_right - before_left;
    }

    long long total() const {
        return n_ == 0 ? 0 : prefix_sum(n_ - 1);
    }

    // Smallest index i with prefix_sum(i) >= k, for 1-based k
    // (k = 1 is the first unit of mass). Binary lifting over the
    // tree array: start from the highest power of two <= n and
    // greedily skip whole blocks whose sum is still below k.
    // Requires every element >= 0 so prefix sums never decrease;
    // throws std::logic_error if a negative element exists and
    // std::out_of_range if k is outside [1, total()].
    std::size_t find_kth(long long k) const {
        if (negative_count_ > 0) {
            throw std::logic_error(
                "find_kth needs every element >= 0");
        }
        if (k < 1 || k > total()) {
            throw std::out_of_range("find_kth: k outside [1, total]");
        }
        std::size_t index = 0;  // 1-based position, prefix < original k
        std::size_t step = 1;
        while (step * 2 <= n_) {
            step *= 2;
        }
        for (; step > 0; step /= 2) {
            const std::size_t next = index + step;
            if (next <= n_ && bit_[next] < k) {
                k -= bit_[next];
                index = next;
            }
        }
        // index is the largest position with prefix sum < original
        // k, so the answer is the next element: 0-based index.
        return index;
    }

private:
    static std::size_t lowbit(std::size_t i) { return i & (~i + 1); }

    void check_index(std::size_t index) const {
        if (index >= n_) {
            throw std::out_of_range("FenwickTree index out of range");
        }
    }

    std::size_t n_;
    std::vector<long long> bit_;     // 1-indexed tree slots
    std::vector<long long> values_;  // current element values
    std::size_t negative_count_ = 0;
};
