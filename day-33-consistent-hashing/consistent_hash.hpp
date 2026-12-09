// Author: Mashhood Ali
// Day 33 - Consistent hash ring with virtual nodes.
//
// The routing scheme behind Dynamo, Cassandra, and memcached
// client libraries: nodes and keys are hashed onto the same
// 64-bit ring, and a key belongs to the first node clockwise
// from its hash. Adding or removing one node out of N only
// remaps about 1/N of the keys, instead of nearly all of them
// the way hash(key) % N does. Each physical node owns many
// virtual nodes (vnodes) scattered around the ring, which
// smooths the load distribution and lets a bigger machine take
// a proportionally bigger share through its weight.
//
// Complexity (V = total vnodes on the ring):
//   add_node / remove_node   O(vnodes * log V)
//   get_node                 O(log V)
//   get_nodes (r replicas)   O(log V + r * vnodes) worst case
//   space                    O(V)

#ifndef CONSISTENT_HASH_HPP
#define CONSISTENT_HASH_HPP

#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

class ConsistentHashRing {
public:
    // vnodes_per_node trades memory for balance: 100-200 is the
    // usual production range. Fewer vnodes means lumpier load.
    explicit ConsistentHashRing(std::size_t vnodes_per_node = 150)
        : vnodes_per_node_(vnodes_per_node) {
        if (vnodes_per_node == 0) {
            throw std::invalid_argument("vnodes_per_node must be > 0");
        }
    }

    // Add a node. weight scales its share of the ring, so a
    // machine with twice the capacity gets weight 2. Returns
    // false if the node is already on the ring.
    bool add_node(const std::string& node, std::size_t weight = 1) {
        if (weight == 0) {
            throw std::invalid_argument("weight must be > 0");
        }
        if (nodes_.count(node) != 0) {
            return false;
        }
        const std::size_t vnodes = vnodes_per_node_ * weight;
        for (std::size_t i = 0; i < vnodes; ++i) {
            ring_.emplace(hash(vnode_name(node, i)), node);
        }
        nodes_.emplace(node, vnodes);
        return true;
    }

    // Remove a node and all of its vnodes. Only the keys it
    // owned move; every other key keeps its node. Returns
    // false if the node was not on the ring.
    bool remove_node(const std::string& node) {
        const auto it = nodes_.find(node);
        if (it == nodes_.end()) {
            return false;
        }
        for (std::size_t i = 0; i < it->second; ++i) {
            const std::uint64_t h = hash(vnode_name(node, i));
            const auto range = ring_.equal_range(h);
            for (auto pos = range.first; pos != range.second; ++pos) {
                if (pos->second == node) {
                    ring_.erase(pos);
                    break;
                }
            }
        }
        nodes_.erase(it);
        return true;
    }

    // The node that owns key: the first vnode at or after the
    // key's hash, wrapping around the end of the ring.
    // std::nullopt when the ring is empty.
    std::optional<std::string> get_node(const std::string& key) const {
        if (ring_.empty()) {
            return std::nullopt;
        }
        auto it = ring_.lower_bound(hash(key));
        if (it == ring_.end()) {
            it = ring_.begin();  // wrap around the ring
        }
        return it->second;
    }

    // The first `replicas` distinct physical nodes clockwise
    // from the key, for replicated storage: write to all of
    // them, read from any. Fewer than `replicas` come back
    // when the ring holds fewer nodes than that.
    std::vector<std::string> get_nodes(const std::string& key,
                                       std::size_t replicas) const {
        std::vector<std::string> result;
        if (ring_.empty() || replicas == 0) {
            return result;
        }
        std::unordered_set<std::string> seen;
        auto it = ring_.lower_bound(hash(key));
        // Walk at most one full lap of the ring.
        for (std::size_t steps = 0; steps < ring_.size(); ++steps) {
            if (it == ring_.end()) {
                it = ring_.begin();
            }
            if (seen.insert(it->second).second) {
                result.push_back(it->second);
                if (result.size() == replicas) {
                    break;
                }
            }
            ++it;
        }
        return result;
    }

    std::size_t node_count() const { return nodes_.size(); }
    std::size_t ring_size() const { return ring_.size(); }
    bool contains(const std::string& node) const {
        return nodes_.count(node) != 0;
    }

private:
    static std::string vnode_name(const std::string& node, std::size_t i) {
        return node + "#" + std::to_string(i);
    }

    // FNV-1a over the bytes, finished with the splitmix64
    // finalizer so similar names ("node-a#0", "node-a#1", ...)
    // scatter evenly instead of clustering on the ring.
    static std::uint64_t hash(const std::string& text) {
        std::uint64_t h = 1469598103934665603ULL;  // FNV offset basis
        for (const unsigned char c : text) {
            h ^= c;
            h *= 1099511628211ULL;  // FNV prime
        }
        h += 0x9e3779b97f4a7c15ULL;
        h = (h ^ (h >> 30)) * 0xbf58476d1ce4e5b9ULL;
        h = (h ^ (h >> 27)) * 0x94d049bb133111ebULL;
        return h ^ (h >> 31);
    }

    std::size_t vnodes_per_node_;
    std::multimap<std::uint64_t, std::string> ring_;  // hash -> node
    std::unordered_map<std::string, std::size_t> nodes_;  // node -> vnodes
};

#endif  // CONSISTENT_HASH_HPP
