// Author: Mashhood Ali
// Day 33 - Consistent hashing demo: load balance across nodes,
// minimal remapping when a node joins or leaves, and replica
// placement on distinct nodes.
//
// Compile and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o hash_ring_demo
//   ./hash_ring_demo

#include <cassert>
#include <iostream>
#include <map>
#include <string>
#include <unordered_map>
#include <vector>

#include "consistent_hash.hpp"

namespace {

void check(bool condition, const char* label) {
    assert(condition);
    std::cout << label << " check passed.\n";
}

std::vector<std::string> make_keys(std::size_t count) {
    std::vector<std::string> keys;
    keys.reserve(count);
    for (std::size_t i = 0; i < count; ++i) {
        keys.push_back("session:" + std::to_string(i));
    }
    return keys;
}

std::unordered_map<std::string, std::string> route_all(
    const ConsistentHashRing& ring, const std::vector<std::string>& keys) {
    std::unordered_map<std::string, std::string> owners;
    owners.reserve(keys.size());
    for (const std::string& key : keys) {
        owners.emplace(key, ring.get_node(key).value());
    }
    return owners;
}

}  // namespace

int main() {
    ConsistentHashRing ring;  // 150 vnodes per node

    // An empty ring owns nothing.
    check(!ring.get_node("session:0").has_value(), "empty ring");
    check(ring.get_nodes("session:0", 3).empty(), "empty ring replicas");

    ring.add_node("node-a");
    ring.add_node("node-b");
    ring.add_node("node-c");
    check(ring.node_count() == 3, "three nodes added");
    check(ring.ring_size() == 450, "150 vnodes per node");
    check(!ring.add_node("node-a"), "duplicate add rejected");
    check(!ring.remove_node("node-zzz"), "missing remove rejected");

    // Routing is deterministic: same key, same node, every time.
    check(ring.get_node("session:42") == ring.get_node("session:42"),
          "deterministic routing");

    const std::vector<std::string> keys = make_keys(30000);
    const auto before = route_all(ring, keys);

    // Load balance: with 150 vnodes each node should hold close
    // to a third of the keys, nowhere near half or a tenth.
    std::map<std::string, std::size_t> load;
    for (const auto& entry : before) {
        ++load[entry.second];
    }
    for (const auto& entry : load) {
        const double share =
            100.0 * static_cast<double>(entry.second) / keys.size();
        std::cout << entry.first << " holds " << share << "% of keys\n";
        check(share > 25.0 && share < 42.0, "balanced load");
    }

    // Replica placement: 3 replicas land on 3 distinct nodes,
    // and the first replica is the key's primary owner.
    const std::vector<std::string> replicas =
        ring.get_nodes("session:42", 3);
    check(replicas.size() == 3, "three replicas returned");
    check(replicas[0] != replicas[1] && replicas[1] != replicas[2] &&
              replicas[0] != replicas[2],
          "replicas on distinct nodes");
    check(replicas[0] == ring.get_node("session:42").value(),
          "first replica is the owner");

    // A fourth node joins. Only about 1/4 of keys should move,
    // and every moved key must land on the new node: nothing
    // shuffles between the old nodes. (hash % N would remap
    // roughly 3/4 of all keys here.)
    ring.add_node("node-d");
    const auto after_join = route_all(ring, keys);
    std::size_t moved = 0;
    for (const std::string& key : keys) {
        if (after_join.at(key) != before.at(key)) {
            ++moved;
            assert(after_join.at(key) == "node-d");
        }
    }
    const double moved_pct = 100.0 * static_cast<double>(moved) / keys.size();
    std::cout << "node-d joined: " << moved_pct << "% of keys remapped\n";
    check(moved_pct > 15.0 && moved_pct < 35.0, "minimal remap on join");
    check(true, "moved keys all landed on the new node");

    // node-b leaves. Only node-b's keys move; keys owned by the
    // survivors stay exactly where they were.
    ring.remove_node("node-b");
    const auto after_leave = route_all(ring, keys);
    std::size_t orphaned = 0;
    for (const std::string& key : keys) {
        if (after_join.at(key) == "node-b") {
            ++orphaned;
            assert(after_leave.at(key) != "node-b");
        } else {
            assert(after_leave.at(key) == after_join.at(key));
        }
    }
    std::cout << "node-b left: its " << orphaned
              << " keys moved, all others stayed\n";
    check(orphaned > 0, "departed node had keys to hand over");
    check(true, "survivors kept their keys on leave");
    check(!ring.contains("node-b") && ring.node_count() == 3,
          "node-b fully removed");

    // Weighted nodes: a weight-2 node takes roughly twice the
    // share of a weight-1 node.
    ConsistentHashRing weighted;
    weighted.add_node("small", 1);
    weighted.add_node("big", 2);
    std::size_t big_keys = 0;
    for (const std::string& key : keys) {
        if (weighted.get_node(key).value() == "big") {
            ++big_keys;
        }
    }
    const double big_share =
        100.0 * static_cast<double>(big_keys) / keys.size();
    std::cout << "weight-2 node holds " << big_share << "% of keys\n";
    check(big_share > 55.0 && big_share < 78.0, "weighted share");

    std::cout << "All consistent hashing checks passed.\n";
    return 0;
}
