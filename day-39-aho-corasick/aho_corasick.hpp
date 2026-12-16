// Author: Mashhood Ali
// Aho-Corasick multi-pattern string matching.
//
// Searching a text for k patterns one at a time costs O(k * n).
// Aho-Corasick builds one automaton from all patterns and scans
// the text once: O(total pattern length) to build, then
// O(n + z) to search, where n is the text length and z is the
// number of matches reported. That is why log scanners, spam
// filters and intrusion-detection systems use it: adding another
// pattern does not make the scan slower.
//
// How it works:
//   1. Insert every pattern into a trie.
//   2. Give each node a failure link to the node for the longest
//      proper suffix of its string that is also a trie prefix.
//      On a mismatch the scan follows failure links instead of
//      restarting, so no text character is ever re-read.
//   3. Each node also gets an output link to the nearest failure
//      ancestor that ends a pattern, so patterns that are
//      suffixes of other patterns are reported too ("he" inside
//      "she") without walking the whole failure chain.
//
// Patterns are byte strings: any char values work, including
// embedded '\0', because lengths come from std::string.

#pragma once

#include <cstddef>
#include <queue>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

class AhoCorasick {
public:
    struct Match {
        std::size_t pattern_id;  // index in the order patterns were added
        std::size_t start;       // first index of the match in the text
        std::size_t end;         // one past the last index (start + length)
    };

    // Adds a pattern and returns its id (0, 1, 2, ... in add order).
    // The same string may be added twice; both ids are reported.
    // Must be called before build(). Empty patterns are rejected:
    // they would match at every position, which is never intended.
    std::size_t add_pattern(const std::string& pattern) {
        if (built_) {
            throw std::logic_error("add_pattern called after build()");
        }
        if (pattern.empty()) {
            throw std::invalid_argument("pattern must not be empty");
        }
        std::size_t node = 0;
        for (char c : pattern) {
            auto it = nodes_[node].next.find(c);
            if (it == nodes_[node].next.end()) {
                std::size_t fresh = nodes_.size();
                nodes_[node].next.emplace(c, fresh);
                nodes_.emplace_back();
                node = fresh;
            } else {
                node = it->second;
            }
        }
        std::size_t id = lengths_.size();
        nodes_[node].pattern_ids.push_back(id);
        lengths_.push_back(pattern.size());
        return id;
    }

    // Computes failure and output links breadth-first, so a node's
    // failure target is always shallower and already processed.
    void build() {
        if (built_) {
            return;
        }
        std::queue<std::size_t> queue;
        // Depth-1 nodes fail back to the root.
        for (const auto& [c, child] : nodes_[0].next) {
            (void)c;
            nodes_[child].fail = 0;
            nodes_[child].output_link = kNone;
            queue.push(child);
        }
        while (!queue.empty()) {
            std::size_t node = queue.front();
            queue.pop();
            for (const auto& [c, child] : nodes_[node].next) {
                // Follow failure links from the parent until a node
                // can consume c, or we reach the root.
                std::size_t f = nodes_[node].fail;
                while (f != 0 && nodes_[f].next.count(c) == 0) {
                    f = nodes_[f].fail;
                }
                auto it = nodes_[f].next.find(c);
                nodes_[child].fail = (it != nodes_[f].next.end()) ? it->second : 0;

                std::size_t target = nodes_[child].fail;
                nodes_[child].output_link =
                    !nodes_[target].pattern_ids.empty()
                        ? target
                        : nodes_[target].output_link;
                queue.push(child);
            }
        }
        built_ = true;
    }

    // Reports every occurrence of every pattern, including
    // overlapping ones, in order of increasing end position.
    // Matches ending at the same position are reported longest
    // pattern first. Builds the automaton first if needed.
    std::vector<Match> search(const std::string& text) {
        build();
        std::vector<Match> matches;
        std::size_t node = 0;
        for (std::size_t i = 0; i < text.size(); ++i) {
            char c = text[i];
            while (node != 0 && nodes_[node].next.count(c) == 0) {
                node = nodes_[node].fail;
            }
            auto it = nodes_[node].next.find(c);
            node = (it != nodes_[node].next.end()) ? it->second : 0;

            // The current node, then each output link: every
            // pattern that is a suffix ending here.
            for (std::size_t at = node; at != kNone;
                 at = nodes_[at].output_link) {
                for (std::size_t id : nodes_[at].pattern_ids) {
                    matches.push_back(
                        Match{id, i + 1 - lengths_[id], i + 1});
                }
                if (at == 0) {
                    break;  // root ends no pattern (empty is rejected)
                }
            }
        }
        return matches;
    }

    std::size_t pattern_count() const { return lengths_.size(); }
    std::size_t node_count() const { return nodes_.size(); }

private:
    static constexpr std::size_t kNone = static_cast<std::size_t>(-1);

    struct Node {
        std::unordered_map<char, std::size_t> next;
        std::size_t fail = 0;
        std::size_t output_link = kNone;
        std::vector<std::size_t> pattern_ids;  // patterns ending here
    };

    std::vector<Node> nodes_{Node{}};  // node 0 is the root
    std::vector<std::size_t> lengths_;
    bool built_ = false;
};
