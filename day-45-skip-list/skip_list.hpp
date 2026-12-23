// Author: Mashhood Ali
// Day 45 - Skip list ordered map.
//
// A skip list is an ordered map built from layered linked lists:
// the bottom layer holds every key in order, and each higher
// layer holds a random subset acting as an express lane. Search
// drops down a layer whenever the next key overshoots, so it
// skips most nodes instead of walking them. It is the structure
// behind Redis sorted sets and LevelDB's memtable, chosen there
// because it needs no rebalancing rotations and is far simpler
// to make concurrent than a balanced tree.
//
// Expected costs (n keys, promotion probability p = 1/4):
//   find / insert / erase   O(log n) expected, O(n) worst case
//   lower_bound             O(log n) expected
//   ordered iteration       O(n), plain bottom-layer walk
//   memory                  O(n / (1 - p)) nodes on average,
//                           about 1.33 pointers per key here
//
// Each node is promoted one extra level with probability p,
// independently, capped at kMaxLevel. Heights come from a
// caller-seeded PRNG so tests are reproducible; production code
// would seed from std::random_device. Keys must support
// operator<. Not thread-safe: one owner thread, like std::map.
#pragma once

#include <cstddef>
#include <cstdint>
#include <utility>
#include <vector>

template <typename Key, typename Value>
class SkipList {
public:
    explicit SkipList(std::uint64_t seed = 0x9E3779B97F4A7C15ull)
        : rng_state_(seed ? seed : 0x9E3779B97F4A7C15ull),
          head_(make_node(kMaxLevel)) {}

    ~SkipList() {
        Node* node = head_->next[0];
        while (node != nullptr) {
            Node* next = node->next[0];
            delete node;
            node = next;
        }
        delete head_;
    }

    SkipList(const SkipList&) = delete;
    SkipList& operator=(const SkipList&) = delete;

    // Insert or overwrite. Returns true when a new key was added.
    bool insert(const Key& key, const Value& value) {
        Node* update[kMaxLevel];
        Node* found = find_path(key, update);
        if (found != nullptr) {
            found->value = value;
            return false;
        }
        const int height = random_height();
        Node* node = make_node(height);
        node->key = key;
        node->value = value;
        for (int level = 0; level < height; ++level) {
            node->next[level] = update[level]->next[level];
            update[level]->next[level] = node;
        }
        ++size_;
        return true;
    }

    const Value* find(const Key& key) const {
        Node* node = lower_bound_node(key);
        if (node != nullptr && !(key < node->key)) return &node->value;
        return nullptr;
    }

    bool erase(const Key& key) {
        Node* update[kMaxLevel];
        Node* found = find_path(key, update);
        if (found == nullptr) return false;
        for (int level = 0; level < found->height; ++level) {
            update[level]->next[level] = found->next[level];
        }
        delete found;
        --size_;
        return true;
    }

    // First key >= `key`, or nullptr when none exists.
    const Key* lower_bound(const Key& key) const {
        Node* node = lower_bound_node(key);
        return node != nullptr ? &node->key : nullptr;
    }

    std::size_t size() const { return size_; }
    bool empty() const { return size_ == 0; }

    // Visit every (key, value) pair in ascending key order.
    template <typename Fn>
    void for_each(Fn&& fn) const {
        for (Node* node = head_->next[0]; node != nullptr;
             node = node->next[0]) {
            fn(node->key, node->value);
        }
    }

    // Nodes present at each level; level 0 always equals size().
    std::vector<std::size_t> level_counts() const {
        std::vector<std::size_t> counts(kMaxLevel, 0);
        for (Node* node = head_->next[0]; node != nullptr;
             node = node->next[0]) {
            for (int level = 0; level < node->height; ++level) {
                ++counts[static_cast<std::size_t>(level)];
            }
        }
        while (!counts.empty() && counts.back() == 0) counts.pop_back();
        return counts;
    }

private:
    static constexpr int kMaxLevel = 24;  // enough for ~16M keys at p=1/4

    struct Node {
        Key key{};
        Value value{};
        int height;
        Node* next[kMaxLevel]{};
        explicit Node(int h) : height(h) {}
    };

    static Node* make_node(int height) { return new Node(height); }

    // xorshift64*: tiny, fast, good enough for level heights.
    std::uint64_t next_random() {
        std::uint64_t x = rng_state_;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        rng_state_ = x;
        return x * 0x2545F4914F6CDD1Dull;
    }

    int random_height() {
        int height = 1;
        while (height < kMaxLevel && (next_random() & 3u) == 0) ++height;
        return height;
    }

    // Walk the express lanes, recording in update[level] the last
    // node at that level whose key is < `key`. Returns the node
    // holding `key`, or nullptr.
    Node* find_path(const Key& key, Node** update) const {
        Node* node = head_;
        for (int level = kMaxLevel - 1; level >= 0; --level) {
            while (node->next[level] != nullptr &&
                   node->next[level]->key < key) {
                node = node->next[level];
            }
            update[level] = node;
        }
        Node* candidate = node->next[0];
        if (candidate != nullptr && !(key < candidate->key)) {
            return candidate;
        }
        return nullptr;
    }

    Node* lower_bound_node(const Key& key) const {
        Node* node = head_;
        for (int level = kMaxLevel - 1; level >= 0; --level) {
            while (node->next[level] != nullptr &&
                   node->next[level]->key < key) {
                node = node->next[level];
            }
        }
        return node->next[0];
    }

    std::uint64_t rng_state_;
    Node* head_;
    std::size_t size_ = 0;
};
