// Author: Mashhood Ali
// Day 25 - Trie (Prefix Tree) with Autocomplete
//
// A prefix tree: each edge is one character, each node marks whether a
// word ends there. insert/search/prefix checks walk one edge per
// character, so they all run in O(m) time for a word of length m,
// independent of how many words are stored. Autocomplete walks to the
// prefix node in O(m) and then does a depth-first collect of the words
// below it, visiting only the matching subtree, so it never scans the
// whole dictionary. erase() prunes nodes that are no longer needed,
// but never removes a node that is still a word ending or a prefix of
// another word.
//
// Words are stored lowercase a-z only; insert/search normalize input
// (uppercase and non-letters are rejected). Children are kept in a
// fixed std::array<std::unique_ptr<Node>, 26> so a lookup is a single
// index operation and memory is owned by the tree (no manual delete).

#pragma once

#include <array>
#include <cstddef>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

class Trie {
public:
    Trie() = default;
    Trie(const Trie&) = delete;
    Trie& operator=(const Trie&) = delete;
    Trie(Trie&&) = default;
    Trie& operator=(Trie&&) = default;

    // Stores a word. Returns false (and stores nothing) for an empty
    // word or one containing a character outside a-z / A-Z.
    bool insert(std::string_view word);

    // True when the exact word was inserted.
    bool search(std::string_view word) const;

    // True when at least one stored word starts with this prefix.
    bool starts_with(std::string_view prefix) const;

    // Removes a word. Returns false when the word is not present.
    // Nodes left empty by the removal are freed.
    bool erase(std::string_view word);

    // Up to `limit` stored words starting with `prefix`, in
    // lexicographic order. An empty prefix returns the first `limit`
    // words in the whole trie. limit 0 means "all of them".
    std::vector<std::string> autocomplete(std::string_view prefix,
                                          std::size_t limit = 0) const;

    // Number of words currently stored.
    std::size_t size() const { return word_count_; }

    bool empty() const { return word_count_ == 0; }

private:
    struct Node {
        std::array<std::unique_ptr<Node>, 26> children{};
        bool is_word_end = false;
    };

    static bool valid_word(std::string_view word);
    static std::size_t index_of(char c);

    // Finds the node for `prefix`, or nullptr when the prefix is absent.
    const Node* find_node(std::string_view prefix) const;

    // Depth-first collect of every word below `node`, appending each
    // full word (built from `current`) to `out` until `limit` is hit.
    void collect(const Node* node, std::string& current,
                 std::vector<std::string>& out, std::size_t limit) const;

    // Recursive erase; returns true when `node` itself can be deleted
    // (it holds no word and has no children left).
    bool erase_recursive(Node* node, std::string_view word, std::size_t depth);

    std::unique_ptr<Node> root_ = std::make_unique<Node>();
    std::size_t word_count_ = 0;
};

inline std::size_t Trie::index_of(char c) {
    // Caller guarantees c is a lowercase letter.
    return static_cast<std::size_t>(c - 'a');
}

inline bool Trie::valid_word(std::string_view word) {
    if (word.empty()) return false;
    for (char c : word) {
        const bool lower = c >= 'a' && c <= 'z';
        const bool upper = c >= 'A' && c <= 'Z';
        if (!lower && !upper) return false;
    }
    return true;
}

inline bool Trie::insert(std::string_view word) {
    if (!valid_word(word)) return false;

    Node* node = root_.get();
    for (char c : word) {
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
        const std::size_t idx = index_of(c);
        if (!node->children[idx]) {
            node->children[idx] = std::make_unique<Node>();
        }
        node = node->children[idx].get();
    }
    if (node->is_word_end) return false;  // already present
    node->is_word_end = true;
    ++word_count_;
    return true;
}

inline const Trie::Node* Trie::find_node(std::string_view prefix) const {
    const Node* node = root_.get();
    for (char c : prefix) {
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
        if (c < 'a' || c > 'z') return nullptr;
        node = node->children[index_of(c)].get();
        if (!node) return nullptr;
    }
    return node;
}

inline bool Trie::search(std::string_view word) const {
    if (!valid_word(word)) return false;
    const Node* node = find_node(word);
    return node != nullptr && node->is_word_end;
}

inline bool Trie::starts_with(std::string_view prefix) const {
    if (prefix.empty()) return word_count_ > 0;
    return find_node(prefix) != nullptr;
}

inline void Trie::collect(const Node* node, std::string& current,
                          std::vector<std::string>& out,
                          std::size_t limit) const {
    if (limit != 0 && out.size() >= limit) return;
    if (node->is_word_end) {
        out.push_back(current);
        if (limit != 0 && out.size() >= limit) return;
    }
    for (std::size_t i = 0; i < node->children.size(); ++i) {
        if (node->children[i]) {
            current.push_back(static_cast<char>('a' + i));
            collect(node->children[i].get(), current, out, limit);
            current.pop_back();
            if (limit != 0 && out.size() >= limit) return;
        }
    }
}

inline std::vector<std::string> Trie::autocomplete(std::string_view prefix,
                                                    std::size_t limit) const {
    std::vector<std::string> out;
    const Node* node = find_node(prefix);
    if (!node) return out;
    std::string current;
    for (char c : prefix) {
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
        current.push_back(c);
    }
    collect(node, current, out, limit);
    return out;
}

inline bool Trie::erase_recursive(Node* node, std::string_view word,
                                  std::size_t depth) {
    if (depth == word.size()) {
        if (!node->is_word_end) return false;  // word not present
        node->is_word_end = false;
        --word_count_;
    } else {
        char c = word[depth];
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
        const std::size_t idx = index_of(c);
        if (!node->children[idx]) return false;  // word not present
        if (!erase_recursive(node->children[idx].get(), word, depth + 1)) {
            return false;
        }
        // Free the child only when it became useless.
        const Node* child = node->children[idx].get();
        bool child_has_children = false;
        for (const auto& grandchild : child->children) {
            if (grandchild) { child_has_children = true; break; }
        }
        if (!child->is_word_end && !child_has_children) {
            node->children[idx].reset();
        }
    }
    // This node itself is deletable when it holds no word and no children.
    for (const auto& child : node->children) {
        if (child) return false;
    }
    return !node->is_word_end;
}

inline bool Trie::erase(std::string_view word) {
    if (!valid_word(word)) return false;
    const std::size_t before = word_count_;
    erase_recursive(root_.get(), word, 0);
    return word_count_ < before;
}
