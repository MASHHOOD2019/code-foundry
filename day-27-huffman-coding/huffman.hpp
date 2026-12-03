// Author: Mashhood Ali
// Day 27 - Huffman coding: optimal prefix-free lossless compression.
//
// A Huffman tree assigns the shortest bit codes to the most frequent
// bytes, so skewed text compresses well. Building the tree is
// O(n + k log k) for n input bytes and k distinct symbols (k <= 256):
// counting is one pass, then a min-heap merges the two rarest nodes
// until one root is left. Encoding and decoding are both O(n) in the
// number of bytes processed. The code is prefix-free by construction,
// so a decoder never needs a separator or a lookahead, and the average
// code length is provably minimal among all prefix codes for the same
// frequencies (within 1 bit of the Shannon entropy).

#pragma once

#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <map>
#include <memory>
#include <queue>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

class HuffmanCodec {
public:
    // Packed bits, most significant bit first. bit_count is the number
    // of meaningful bits; the last byte is zero-padded.
    struct EncodedData {
        std::vector<std::uint8_t> bytes;
        std::size_t bit_count = 0;
    };

    // Build the tree and code table from the frequencies in text.
    // Building from an empty string leaves the codec empty.
    void build(const std::string& text) {
        std::array<std::size_t, 256> freq{};
        freq.fill(0);
        for (const unsigned char ch : text) ++freq[ch];

        std::vector<Node*> leaves;
        for (std::size_t i = 0; i < freq.size(); ++i) {
            if (freq[i] > 0) {
                leaves.push_back(
                    new Node{static_cast<unsigned char>(i), freq[i]});
            }
        }
        if (leaves.empty()) {
            root_.reset();
            codes_.clear();
            return;
        }

        // Min-heap by frequency (rarest first); ties break on the byte
        // value so the tree is identical on every run.
        auto rarer = [](const Node* a, const Node* b) {
            if (a->freq != b->freq) return a->freq > b->freq;
            return a->byte > b->byte;
        };
        std::priority_queue<Node*, std::vector<Node*>, decltype(rarer)>
            heap(rarer);
        for (Node* leaf : leaves) heap.push(leaf);

        while (heap.size() > 1) {
            Node* left = heap.top();
            heap.pop();
            Node* right = heap.top();
            heap.pop();
            heap.push(new Node{left, right});
        }
        root_.reset(heap.top());

        codes_.clear();
        if (root_->is_leaf()) {
            // One distinct byte: a single bit is the whole code.
            codes_[root_->byte] = "0";
        } else {
            collect_codes(root_.get(), "", codes_);
        }
    }

    const std::map<unsigned char, std::string>& codes() const {
        return codes_;
    }

    bool empty() const { return root_ == nullptr; }
    std::size_t alphabet_size() const { return codes_.size(); }

    // Encode text into packed bits. Throws std::invalid_argument if a
    // byte has no code (the codec was built from different text).
    EncodedData encode(const std::string& text) const {
        if (root_ == nullptr) {
            if (text.empty()) return EncodedData{};
            throw std::invalid_argument(
                "cannot encode: codec was built from empty text");
        }
        EncodedData out;
        std::uint8_t current = 0;
        int filled = 0;
        for (const unsigned char ch : text) {
            const auto it = codes_.find(ch);
            if (it == codes_.end()) {
                throw std::invalid_argument(
                    "cannot encode: byte not in the code table");
            }
            for (const char bit : it->second) {
                current = static_cast<std::uint8_t>((current << 1) |
                                                    (bit == '1' ? 1 : 0));
                ++filled;
                ++out.bit_count;
                if (filled == 8) {
                    out.bytes.push_back(current);
                    current = 0;
                    filled = 0;
                }
            }
        }
        if (filled > 0) {
            out.bytes.push_back(
                static_cast<std::uint8_t>(current << (8 - filled)));
        }
        return out;
    }

    // Decode packed bits back to the original text. Throws
    // std::runtime_error on bits that do not match the tree.
    std::string decode(const EncodedData& data) const {
        if (root_ == nullptr) {
            if (data.bit_count == 0) return "";
            throw std::runtime_error(
                "cannot decode: codec was built from empty text");
        }
        if (root_->is_leaf()) {
            // Every bit stands for the one symbol.
            return std::string(data.bit_count, static_cast<char>(root_->byte));
        }
        std::string out;
        const Node* node = root_.get();
        for (std::size_t i = 0; i < data.bit_count; ++i) {
            const std::uint8_t byte = data.bytes[i / 8];
            const int bit = (byte >> (7 - (i % 8))) & 1;
            node = bit == 0 ? node->left.get() : node->right.get();
            if (node == nullptr) {
                throw std::runtime_error("invalid bit stream for this tree");
            }
            if (node->is_leaf()) {
                out.push_back(static_cast<char>(node->byte));
                node = root_.get();
            }
        }
        if (node != root_.get()) {
            throw std::runtime_error("bit stream ends mid-symbol");
        }
        return out;
    }

    // Average bits per symbol for text under this code table.
    double average_code_length(const std::string& text) const {
        if (text.empty() || codes_.empty()) return 0.0;
        double total = 0.0;
        for (const unsigned char ch : text) {
            total += static_cast<double>(codes_.at(ch).size());
        }
        return total / static_cast<double>(text.size());
    }

    // Shannon entropy of text, in bits per symbol: the theoretical
    // floor no prefix code can beat. A Huffman code lands within
    // 1 bit of it.
    static double entropy(const std::string& text) {
        if (text.empty()) return 0.0;
        std::array<std::size_t, 256> freq{};
        freq.fill(0);
        for (const unsigned char ch : text) ++freq[ch];
        double entropy = 0.0;
        const double total = static_cast<double>(text.size());
        for (const std::size_t count : freq) {
            if (count == 0) continue;
            const double p = static_cast<double>(count) / total;
            entropy -= p * (std::log(p) / std::log(2.0));
        }
        return entropy;
    }

private:
    struct Node {
        unsigned char byte = 0;
        std::size_t freq = 0;
        std::unique_ptr<Node> left;
        std::unique_ptr<Node> right;

        Node(unsigned char byte_in, std::size_t freq_in)
            : byte(byte_in), freq(freq_in) {}
        Node(Node* left_in, Node* right_in)
            : freq(left_in->freq + right_in->freq) {
            left.reset(left_in);
            right.reset(right_in);
        }
        bool is_leaf() const { return left == nullptr && right == nullptr; }
    };

    static void collect_codes(const Node* node, const std::string& prefix,
                              std::map<unsigned char, std::string>& codes) {
        if (node->is_leaf()) {
            codes[node->byte] = prefix;
            return;
        }
        collect_codes(node->left.get(), prefix + "0", codes);
        collect_codes(node->right.get(), prefix + "1", codes);
    }

    std::unique_ptr<Node> root_;
    std::map<unsigned char, std::string> codes_;
};
