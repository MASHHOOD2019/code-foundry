// Author: Mashhood Ali
// Day 29 - Disjoint Set Union demo: union/find correctness, cycle
// detection, and Kruskal's minimum spanning tree on a 6-node graph
// whose MST weight is 11 (verified by hand).
//
// Compile and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o dsu_demo
//   ./dsu_demo

#include <algorithm>
#include <cassert>
#include <iostream>
#include <stdexcept>
#include <vector>

#include "disjoint_set.hpp"

namespace {

void check(bool condition, const char* label) {
    assert(condition);
    std::cout << label << " check passed.\n";
}

struct Edge {
    std::size_t from;
    std::size_t to;
    int weight;
};

// Kruskal's algorithm: sort edges by weight, take each edge that joins
// two different components. Returns the total MST weight, or -1 when
// the graph is disconnected (no spanning tree exists).
int kruskal_mst(std::size_t node_count, std::vector<Edge> edges) {
    std::sort(edges.begin(), edges.end(),
              [](const Edge& a, const Edge& b) { return a.weight < b.weight; });
    DisjointSet dsu(node_count);
    int total = 0;
    std::size_t taken = 0;
    for (const Edge& edge : edges) {
        if (dsu.unite(edge.from, edge.to)) {
            total += edge.weight;
            if (++taken == node_count - 1) {
                break;
            }
        }
    }
    return taken == node_count - 1 ? total : -1;
}

}  // namespace

int main() {
    // --- Basic union / find behaviour -------------------------------
    DisjointSet dsu(6);
    check(dsu.components() == 6, "fresh set has 6 components");
    check(dsu.component_size(0) == 1, "fresh element is alone");
    check(!dsu.connected(0, 1), "fresh elements are disconnected");

    check(dsu.unite(0, 1), "first union merges");
    check(!dsu.unite(0, 1), "re-union of the same set is a no-op");
    check(!dsu.unite(1, 0), "union is symmetric");
    check(dsu.connected(0, 1), "unioned elements are connected");
    check(dsu.component_size(0) == 2, "merged component has size 2");
    check(dsu.components() == 5, "one merge leaves 5 components");
    check(!dsu.unite(2, 2), "self-union is a no-op");

    dsu.unite(1, 2);
    dsu.unite(2, 3);
    check(dsu.connected(0, 3), "connectivity is transitive");
    check(dsu.component_size(3) == 4, "chained merges grow one component");
    check(dsu.components() == 3, "three merges leave 3 components");

    bool threw = false;
    try {
        dsu.find(6);
    } catch (const std::out_of_range&) {
        threw = true;
    }
    check(threw, "out-of-range find throws");

    // --- Cycle detection --------------------------------------------
    // Edges 0-1, 1-2 close no cycle; edge 2-0 would, so unite refuses it.
    DisjointSet cycle_check(3);
    check(cycle_check.unite(0, 1), "cycle demo: edge 0-1 accepted");
    check(cycle_check.unite(1, 2), "cycle demo: edge 1-2 accepted");
    check(!cycle_check.unite(2, 0), "cycle demo: edge 2-0 rejected as a cycle");

    // --- Kruskal's MST ----------------------------------------------
    // Sorted edges taken: (1,2,1) (1,3,2) (3,4,2) (0,2,3) (3,5,3).
    // Weight: 1 + 2 + 2 + 3 + 3 = 11. The rest close cycles and are skipped.
    const std::vector<Edge> graph = {{0, 1, 4}, {0, 2, 3}, {1, 2, 1}, {1, 3, 2},
                                     {2, 3, 4}, {3, 4, 2}, {4, 5, 6}, {3, 5, 3},
                                     {2, 5, 5}};
    check(kruskal_mst(6, graph) == 11, "Kruskal MST weight is 11");

    const std::vector<Edge> disconnected = {{0, 1, 1}, {2, 3, 1}};
    check(kruskal_mst(4, disconnected) == -1, "disconnected graph has no MST");

    std::cout << "All Disjoint Set checks passed (union/find, cycle "
                 "detection, Kruskal MST weight 11).\n";
    return 0;
}
