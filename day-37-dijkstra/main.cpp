// Author: Mashhood Ali
// Day 37 - Dijkstra demo: a small road network worked by hand, an
// unreachable vertex, zero-weight edges, rejected negative weights,
// a 200x200 grid route, and a randomized differential test against
// Bellman-Ford (the slow O(V*E) reference) on 200 random graphs.
//
// Compile and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o dijkstra_demo
//   ./dijkstra_demo

#include <cassert>
#include <cstddef>
#include <iostream>
#include <random>
#include <stdexcept>
#include <utility>
#include <vector>

#include "dijkstra.hpp"

namespace {

void check(bool condition, const char* label) {
    assert(condition);
    std::cout << label << " check passed.\n";
}

// Reference implementation: relax every edge V-1 times. Far too
// slow for routing, but simple enough to trust as a test oracle.
std::vector<long long> bellman_ford(
    std::size_t vertex_count,
    const std::vector<std::pair<std::pair<std::size_t, std::size_t>,
                                long long>>& edges,
    std::size_t source) {
    std::vector<long long> distance(vertex_count, Graph::kInfinity);
    distance[source] = 0;
    for (std::size_t round = 0; round + 1 < vertex_count; ++round) {
        bool changed = false;
        for (const auto& [ends, weight] : edges) {
            const auto [from, to] = ends;
            if (distance[from] != Graph::kInfinity &&
                distance[from] + weight < distance[to]) {
                distance[to] = distance[from] + weight;
                changed = true;
            }
        }
        if (!changed) {
            break;
        }
    }
    return distance;
}

}  // namespace

int main() {
    // Road network, worked by hand (undirected, weight = minutes):
    //   0 -4- 1 -2- 2
    //   |     |     |
    //   1     5     1
    //   |     |     |
    //   3 -3- 4 -2- 5
    // Best 0 -> 5 is 0-3-4-5 = 1+3+2 = 6, beating 0-1-2-5 = 7.
    Graph roads(6);
    roads.add_undirected_edge(0, 1, 4);
    roads.add_undirected_edge(1, 2, 2);
    roads.add_undirected_edge(0, 3, 1);
    roads.add_undirected_edge(1, 4, 5);
    roads.add_undirected_edge(2, 5, 1);
    roads.add_undirected_edge(3, 4, 3);
    roads.add_undirected_edge(4, 5, 2);

    const auto route = roads.shortest_path(0, 5);
    check(route.has_value(), "route 0 -> 5 exists");
    check(route->first == 6, "route 0 -> 5 costs 6");
    check(route->second ==
              std::vector<std::size_t>({0, 3, 4, 5}),
          "route 0 -> 5 goes 0-3-4-5");
    std::cout << "Fastest 0 -> 5:";
    for (std::size_t vertex : route->second) {
        std::cout << ' ' << vertex;
    }
    std::cout << " (" << route->first << " minutes)\n";

    const Graph::Result all = roads.shortest_paths(0);
    check(all.distance ==
              std::vector<long long>({0, 4, 6, 1, 4, 6}),
          "all distances from 0");

    // Source to itself is the empty trip: cost 0, path of one.
    const auto self = roads.shortest_path(3, 3);
    check(self.has_value() && self->first == 0 &&
              self->second == std::vector<std::size_t>({3}),
          "source to itself");

    // An isolated vertex is unreachable, reported as such instead
    // of a made-up distance.
    Graph split(4);
    split.add_undirected_edge(0, 1, 3);
    split.add_undirected_edge(2, 3, 3);
    check(!split.shortest_path(0, 3).has_value(),
          "unreachable target returns nullopt");
    check(split.shortest_paths(0).distance[3] == Graph::kInfinity,
          "unreachable distance is infinity");

    // Zero-weight edges are legal and must not break settling.
    Graph free_hop(3);
    free_hop.add_edge(0, 1, 0);
    free_hop.add_edge(1, 2, 5);
    free_hop.add_edge(0, 2, 9);
    const auto free_route = free_hop.shortest_path(0, 2);
    check(free_route.has_value() && free_route->first == 5,
          "zero-weight edge route");

    // Negative weights and bad vertices are rejected loudly.
    bool threw = false;
    try {
        roads.add_edge(0, 1, -1);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    check(threw, "negative weight throws");
    threw = false;
    try {
        roads.shortest_path(0, 99);
    } catch (const std::out_of_range&) {
        threw = true;
    }
    check(threw, "bad vertex throws");

    // Grid routing: 200x200 cells, unit cost to each neighbour.
    // Corner to corner must cost exactly 199 + 199 = 398 steps.
    const std::size_t side = 200;
    Graph grid(side * side);
    for (std::size_t row = 0; row < side; ++row) {
        for (std::size_t col = 0; col < side; ++col) {
            const std::size_t here = row * side + col;
            if (col + 1 < side) {
                grid.add_undirected_edge(here, here + 1, 1);
            }
            if (row + 1 < side) {
                grid.add_undirected_edge(here, here + side, 1);
            }
        }
    }
    const auto grid_route = grid.shortest_path(0, side * side - 1);
    check(grid_route.has_value() && grid_route->first == 398,
          "200x200 grid corner to corner costs 398");
    check(grid_route->second.size() == 399,
          "grid path visits 399 cells");
    std::cout << "Grid 200x200 (" << grid.vertex_count()
              << " cells, " << grid.edge_count()
              << " directed edges): corner to corner = "
              << grid_route->first << " steps\n";

    // Randomized differential test: 200 random directed graphs,
    // every distance compared against Bellman-Ford.
    std::mt19937 rng(20261213);
    for (int trial = 0; trial < 200; ++trial) {
        const std::size_t vertices = 2 + rng() % 40;
        Graph graph(vertices);
        std::vector<std::pair<std::pair<std::size_t, std::size_t>,
                              long long>>
            edges;
        const std::size_t edge_target = rng() % (vertices * 4);
        for (std::size_t i = 0; i < edge_target; ++i) {
            const std::size_t from = rng() % vertices;
            const std::size_t to = rng() % vertices;
            const long long weight =
                static_cast<long long>(rng() % 50);
            graph.add_edge(from, to, weight);
            edges.push_back({{from, to}, weight});
        }
        const std::size_t source = rng() % vertices;
        assert(graph.shortest_paths(source).distance ==
               bellman_ford(vertices, edges, source));
    }
    std::cout << "randomized differential test (200 graphs vs "
                 "Bellman-Ford) check passed.\n";

    std::cout << "All Dijkstra checks passed.\n";
    return 0;
}
