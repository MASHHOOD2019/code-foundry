// Author: Mashhood Ali
// Day 35 - Lazy segment tree: range add + range sum in O(log n).
//
// The workhorse behind range aggregates in databases, time-series
// engines, and game leaderboards: a binary tree over the array where
// each node stores the sum of its interval, and a lazy tag records a
// pending range add so an update touches only O(log n) nodes instead
// of rewriting every element. A query or update that only partly
// overlaps a node pushes the tag down first, so the tree stays
// correct without ever visiting the whole interval.
//
// Complexity (n = array size):
//   build        O(n)
//   range_add    O(log n)
//   range_sum    O(log n)
//   space        O(n)

#ifndef SEGMENT_TREE_HPP
#define SEGMENT_TREE_HPP

#include <cstddef>
#include <stdexcept>
#include <vector>

class SegmentTree {
public:
    // Build over `data`. An empty array is allowed; every query
    // and update on it is a no-op that returns 0 / does nothing.
    explicit SegmentTree(const std::vector<long long>& data)
        : size_(data.size()) {
        if (size_ == 0) {
            return;
        }
        tree_.assign(4 * size_, 0);
        lazy_.assign(4 * size_, 0);
        build(1, 0, size_ - 1, data);
    }

    // Add `value` to every element in [left, right] (inclusive).
    // Throws std::out_of_range on an invalid range.
    void range_add(std::size_t left, std::size_t right, long long value) {
        check_range(left, right);
        if (size_ == 0) {
            return;
        }
        update(1, 0, size_ - 1, left, right, value);
    }

    // Sum of the elements in [left, right] (inclusive).
    // Throws std::out_of_range on an invalid range.
    long long range_sum(std::size_t left, std::size_t right) const {
        check_range(left, right);
        if (size_ == 0) {
            return 0;
        }
        return query(1, 0, size_ - 1, left, right);
    }

    // Value at a single index, after all pending updates.
    long long point_query(std::size_t index) const {
        return range_sum(index, index);
    }

    std::size_t size() const { return size_; }

private:
    void check_range(std::size_t left, std::size_t right) const {
        if (size_ == 0) {
            if (left != 0 || right != 0) {
                throw std::out_of_range("range on empty segment tree");
            }
            return;
        }
        if (left > right || right >= size_) {
            throw std::out_of_range("segment tree range out of bounds");
        }
    }

    void build(std::size_t node, std::size_t lo, std::size_t hi,
               const std::vector<long long>& data) {
        if (lo == hi) {
            tree_[node] = data[lo];
            return;
        }
        const std::size_t mid = lo + (hi - lo) / 2;
        build(node * 2, lo, mid, data);
        build(node * 2 + 1, mid + 1, hi, data);
        tree_[node] = tree_[node * 2] + tree_[node * 2 + 1];
    }

    // Apply a pending add to a node covering [lo, hi]: its stored
    // sum grows by value * length, and the tag remembers it for
    // the children until they are pushed.
    void apply(std::size_t node, std::size_t lo, std::size_t hi,
               long long value) const {
        tree_[node] += value * static_cast<long long>(hi - lo + 1);
        lazy_[node] += value;
    }

    // Push this node's pending add down to its children before
    // a partial-overlap update or query descends.
    void push(std::size_t node, std::size_t lo, std::size_t hi) const {
        if (lazy_[node] == 0 || lo == hi) {
            return;
        }
        const std::size_t mid = lo + (hi - lo) / 2;
        apply(node * 2, lo, mid, lazy_[node]);
        apply(node * 2 + 1, mid + 1, hi, lazy_[node]);
        lazy_[node] = 0;
    }

    void update(std::size_t node, std::size_t lo, std::size_t hi,
                std::size_t left, std::size_t right, long long value) {
        if (right < lo || hi < left) {
            return;  // no overlap
        }
        if (left <= lo && hi <= right) {
            apply(node, lo, hi, value);  // full overlap: tag and stop
            return;
        }
        push(node, lo, hi);
        const std::size_t mid = lo + (hi - lo) / 2;
        update(node * 2, lo, mid, left, right, value);
        update(node * 2 + 1, mid + 1, hi, left, right, value);
        tree_[node] = tree_[node * 2] + tree_[node * 2 + 1];
    }

    long long query(std::size_t node, std::size_t lo, std::size_t hi,
                    std::size_t left, std::size_t right) const {
        if (right < lo || hi < left) {
            return 0;  // no overlap
        }
        if (left <= lo && hi <= right) {
            return tree_[node];  // full overlap
        }
        push(node, lo, hi);
        const std::size_t mid = lo + (hi - lo) / 2;
        return query(node * 2, lo, mid, left, right) +
               query(node * 2 + 1, mid + 1, hi, left, right);
    }

    std::size_t size_;
    // tree_ and lazy_ are mutated by push/apply even during a
    // const query, so they are mutable: the logical state of the
    // tree never changes, only where the pending adds are stored.
    mutable std::vector<long long> tree_;
    mutable std::vector<long long> lazy_;
};

#endif  // SEGMENT_TREE_HPP
