// Author: Mashhood Ali
// Day 31 - Bloom filter: a space-efficient probabilistic set.
// Membership is O(k) time and O(m) bits, with no false negatives
// and a tunable false-positive rate. Used in databases (SSTable
// lookups), caches, and web crawlers to skip expensive disk or
// network work for keys that are definitely absent.
//
// The filter is sized from the expected element count n and the
// target false-positive rate p:
//   m = ceil(-(n * ln p) / (ln 2)^2)   bits
//   k = round((m / n) * ln 2)          hash functions
// Both hash positions come from two independent 64-bit hashes
// combined with the Kirsch-Mitzenmacher double-hashing scheme,
// so k positions cost only two hash evaluations.

#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

class BloomFilter {
public:
    // expected_items: how many distinct keys will be added.
    // false_positive_rate: target probability (0, 1), e.g. 0.01.
    BloomFilter(std::size_t expected_items, double false_positive_rate)
        : expected_items_(expected_items) {
        if (expected_items == 0) {
            throw std::invalid_argument("expected_items must be > 0");
        }
        if (!(false_positive_rate > 0.0 && false_positive_rate < 1.0)) {
            throw std::invalid_argument(
                "false_positive_rate must be between 0 and 1");
        }
        const double ln2 = std::log(2.0);
        const double bits = -static_cast<double>(expected_items) *
                            std::log(false_positive_rate) / (ln2 * ln2);
        bit_count_ = static_cast<std::size_t>(std::ceil(bits));
        hash_count_ = static_cast<std::size_t>(std::llround(
            (static_cast<double>(bit_count_) /
             static_cast<double>(expected_items)) *
            ln2));
        if (hash_count_ == 0) {
            hash_count_ = 1;
        }
        bits_.assign((bit_count_ + 63) / 64, 0);
    }

    void add(std::string_view key) {
        for (std::size_t position : positions(key)) {
            bits_[position / 64] |= (std::uint64_t{1} << (position % 64));
        }
        ++inserted_;
    }

    // True means "maybe present"; false means "definitely absent".
    bool possibly_contains(std::string_view key) const {
        for (std::size_t position : positions(key)) {
            if ((bits_[position / 64] >> (position % 64)) & 1U) {
                continue;
            }
            return false;
        }
        return true;
    }

    std::size_t bit_count() const { return bit_count_; }
    std::size_t hash_count() const { return hash_count_; }
    std::size_t inserted() const { return inserted_; }

    // Fraction of bits currently set.
    double fill_ratio() const {
        std::size_t set = 0;
        for (std::uint64_t word : bits_) {
            set += static_cast<std::size_t>(__builtin_popcountll(word));
        }
        return static_cast<double>(set) / static_cast<double>(bit_count_);
    }

    // Theoretical false-positive rate at the current fill level:
    // (1 - e^(-k * n / m))^k
    double expected_false_positive_rate() const {
        const double m = static_cast<double>(bit_count_);
        const double k = static_cast<double>(hash_count_);
        const double n = static_cast<double>(inserted_);
        const double base = 1.0 - std::exp(-k * n / m);
        return std::pow(base, k);
    }

    // Estimated element count from the number of set bits:
    // n ~= -(m / k) * ln(1 - X / m)
    double estimated_count() const {
        const double m = static_cast<double>(bit_count_);
        const double k = static_cast<double>(hash_count_);
        const double ratio = fill_ratio();
        if (ratio >= 1.0) {
            return 0.0;  // saturated: estimate is meaningless
        }
        return -(m / k) * std::log(1.0 - ratio);
    }

private:
    // Two independent 64-bit hashes of the key. Both are fixed
    // algorithms (FNV-1a and splitmix64 of the FNV result), so the
    // filter behaves identically on every run and platform.
    static std::uint64_t hash_a(std::string_view key) {
        std::uint64_t hash = 14695981039346656037ULL;
        for (unsigned char byte : key) {
            hash ^= byte;
            hash *= 1099511628211ULL;
        }
        return hash;
    }

    static std::uint64_t hash_b(std::uint64_t hash) {
        // splitmix64 finalizer, independent of the FNV mixing above.
        hash += 0x9e3779b97f4a7c15ULL;
        hash = (hash ^ (hash >> 30)) * 0xbf58476d1ce4e5b9ULL;
        hash = (hash ^ (hash >> 27)) * 0x94d049bb133111ebULL;
        return hash ^ (hash >> 31);
    }

    // k bit positions from double hashing: h(i) = (a + i*b) mod m.
    std::vector<std::size_t> positions(std::string_view key) const {
        const std::uint64_t a = hash_a(key);
        const std::uint64_t b = hash_b(a) | 1ULL;  // odd step: covers all bits
        std::vector<std::size_t> out;
        out.reserve(hash_count_);
        for (std::size_t i = 0; i < hash_count_; ++i) {
            out.push_back(static_cast<std::size_t>(
                (a + i * b) % static_cast<std::uint64_t>(bit_count_)));
        }
        return out;
    }

    std::size_t expected_items_;
    std::size_t bit_count_ = 0;
    std::size_t hash_count_ = 0;
    std::size_t inserted_ = 0;
    std::vector<std::uint64_t> bits_;
};
