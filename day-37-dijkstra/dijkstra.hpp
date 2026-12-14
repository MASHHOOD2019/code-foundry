// Author: Mashhood Ali
// Day 37 - Dijkstra shortest paths with a binary heap.
//
// The routing core behind maps, network link-state protocols, and
// game pathfinding on weighted graphs: from one source, repeatedly
// settle the unsettled vertex with the smallest known distance and
// relax its outgoing edges. A min-heap gives that vertex in
// O(log V); stale heap entries left behind by a better distance are
// skipped when popped (lazy deletion), so no decrease-key operation
// is needed. Correct only for non-negative weights, so negative
// edges are rejected at insertion instead of silently producing a
// wrong answer later.
//
// Complexity (V = vertices, E = edges):
//   add_edge        O(1) amortised
//   shortest_paths  O((V + E) log V)
//   shortest_path   O((V + E) log V) worst case, stops early once
//                   the target is settled
//   space           O(V + E)

#ifndef DIJKSTRA_HPP
#define DIJKSTRA_HPP

#include <cstddef>
#include <limits>
#include <optional>
#include <queue>
#include <stdexcept>
#include <utility>
#include <vector>

class Graph {
public:
    static constexpr long long kInfinity =
        std::numeric_limits<long long>::max();

    struct Result {
        std::vector<long long> distance;  // kInfinity = unreachable
        std::vector<int> previous;        // -1 = source or unreachable
    };

    explicit Graph(std::size_t vertex_count)
        : adjacency_(vertex_count) {}

    std::size_t vertex_count() const { return adjacency_.size(); }
    std::size_t edge_count() const { return edge_count_; }

    // Directed edge from -> to with a non-negative weight.
    // Throws std::out_of_range for a bad vertex and
    // std::invalid_argument for a negative weight.
    void add_edge(std::size_t from, std::size_t to, long long weight) {
        check_vertex(from);
        check_vertex(to);
        if (weight < 0) {
            throw std::invalid_argument(
                "Dijkstra requires non-negative edge weights");
        }
        adjacency_[from].push_back({to, weight});
        ++edge_count_;
    }

    // The same road in both directions (the usual map case).
    void add_undirected_edge(std::size_t a, std::size_t b,
                             long long weight) {
        add_edge(a, b, weight);
        add_edge(b, a, weight);
    }

    // Shortest distances from `source` to every vertex, with the
    // predecessor of each vertex on one shortest path.
    Result shortest_paths(std::size_t source) const {
        return run(source, std::nullopt);
    }

    // One shortest path from `source` to `target` as
    // (total weight, vertices from source to target), or
    // std::nullopt when the target is unreachable. Stops as soon
    // as the target is settled, which on a large graph is usually
    // long before every vertex has been visited.
    std::optional<std::pair<long long, std::vector<std::size_t>>>
    shortest_path(std::size_t source, std::size_t target) const {
        check_vertex(target);
        Result result = run(source, target);
        if (result.distance[target] == kInfinity) {
            return std::nullopt;
        }
        std::vector<std::size_t> path;
        for (int at = static_cast<int>(target); at != -1;
             at = result.previous[static_cast<std::size_t>(at)]) {
            path.push_back(static_cast<std::size_t>(at));
        }
        // Collected target-first; flip into source-first order.
        for (std::size_t i = 0, j = path.size() - 1; i < j; ++i, --j) {
            std::swap(path[i], path[j]);
        }
        return std::make_pair(result.distance[target], std::move(path));
    }

private:
    struct Edge {
        std::size_t to;
        long long weight;
    };

    void check_vertex(std::size_t vertex) const {
        if (vertex >= adjacency_.size()) {
            throw std::out_of_range("vertex index out of range");
        }
    }

    Result run(std::size_t source,
               std::optional<std::size_t> early_target) const {
        check_vertex(source);
        Result result;
        result.distance.assign(adjacency_.size(), kInfinity);
        result.previous.assign(adjacency_.size(), -1);
        result.distance[source] = 0;

        // Min-heap of (distance, vertex); std::greater flips the
        // default max-heap ordering of std::priority_queue.
        using Entry = std::pair<long long, std::size_t>;
        std::priority_queue<Entry, std::vector<Entry>,
                            std::greater<Entry>>
            heap;
        heap.push({0, source});

        while (!heap.empty()) {
            const auto [dist, vertex] = heap.top();
            heap.pop();
            if (dist != result.distance[vertex]) {
                continue;  // stale entry, a shorter path won already
            }
            if (early_target.has_value() && vertex == *early_target) {
                break;  // settled: no shorter path can appear
            }
            for (const Edge& edge : adjacency_[vertex]) {
                // Guard the addition so a huge weight cannot wrap
                // around into a negative "shorter" distance.
                if (edge.weight > kInfinity - dist) {
                    continue;
                }
                const long long candidate = dist + edge.weight;
                if (candidate < result.distance[edge.to]) {
                    result.distance[edge.to] = candidate;
                    result.previous[edge.to] =
                        static_cast<int>(vertex);
                    heap.push({candidate, edge.to});
                }
            }
        }
        return result;
    }

    std::vector<std::vector<Edge>> adjacency_;
    std::size_t edge_count_ = 0;
};

#endif  // DIJKSTRA_HPP
