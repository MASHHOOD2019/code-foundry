// Author: Mashhood Ali
// Day 29 - Disjoint Set Union (Union-Find) with path compression and
// union by rank, plus Kruskal's minimum spanning tree built on top.
//
// Complexity: find() and unite() run in amortized O(alpha(n)) time,
// where alpha is the inverse Ackermann function - effectively constant
// (alpha(n) <= 5 for any n that fits in memory). Kruskal's algorithm
// is O(E log E), dominated by sorting the edges; the DSU work inside
// the loop is near-linear.

#ifndef DISJOINT_SET_HPP
#define DISJOINT_SET_HPP

#include <cstddef>
#include <stdexcept>
#include <vector>

class DisjointSet {
public:
    explicit DisjointSet(std::size_t n) : parent_(n), rank_(n, 0), size_(n, 1), components_(n) {
        if (n == 0) {
            throw std::invalid_argument("DisjointSet needs at least one element");
        }
        for (std::size_t i = 0; i < n; ++i) {
            parent_[i] = i;
        }
    }

    // Representative of x's set. Path compression flattens the tree on
    // the way up, so repeated finds stay near-constant time.
    std::size_t find(std::size_t x) {
        check_bounds(x);
        std::size_t root = x;
        while (parent_[root] != root) {
            root = parent_[root];
        }
        while (parent_[x] != x) {
            const std::size_t next = parent_[x];
            parent_[x] = root;
            x = next;
        }
        return root;
    }

    // Merges the sets containing x and y. Returns false when they were
    // already in the same set (the edge would close a cycle), true when
    // a real merge happened. Union by rank keeps the tree shallow: the
    // shorter tree is always attached under the taller one.
    bool unite(std::size_t x, std::size_t y) {
        const std::size_t root_x = find(x);
        const std::size_t root_y = find(y);
        if (root_x == root_y) {
            return false;
        }
        if (rank_[root_x] < rank_[root_y]) {
            attach(root_x, root_y);
        } else if (rank_[root_x] > rank_[root_y]) {
            attach(root_y, root_x);
        } else {
            attach(root_y, root_x);
            ++rank_[root_x];
        }
        --components_;
        return true;
    }

    bool connected(std::size_t x, std::size_t y) { return find(x) == find(y); }

    std::size_t component_size(std::size_t x) { return size_[find(x)]; }

    std::size_t components() const { return components_; }

    std::size_t size() const { return parent_.size(); }

private:
    void check_bounds(std::size_t x) const {
        if (x >= parent_.size()) {
            throw std::out_of_range("DisjointSet index out of range");
        }
    }

    void attach(std::size_t child, std::size_t parent) {
        parent_[child] = parent;
        size_[parent] += size_[child];
    }

    std::vector<std::size_t> parent_;
    std::vector<std::size_t> rank_;
    std::vector<std::size_t> size_;
    std::size_t components_;
};

#endif  // DISJOINT_SET_HPP
