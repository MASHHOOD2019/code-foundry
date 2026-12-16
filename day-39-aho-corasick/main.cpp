// Author: Mashhood Ali
// Day 39 - Aho-Corasick demo: the classic he/she/his/hers example,
// overlapping matches, patterns that are suffixes of other
// patterns, duplicate patterns, rejected empty patterns, and a
// randomized differential test against naive per-pattern search.
//
// Compile and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o aho_corasick_demo
//   ./aho_corasick_demo

#include <algorithm>
#include <cassert>
#include <cstddef>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

#include "aho_corasick.hpp"

namespace {

void check(bool condition, const char* label) {
    assert(condition);
    std::cout << label << " check passed.\n";
}

using Key = std::tuple<std::size_t, std::size_t, std::size_t>;  // id, start, end

std::vector<Key> keys_of(const std::vector<AhoCorasick::Match>& matches) {
    std::vector<Key> keys;
    for (const auto& m : matches) {
        keys.emplace_back(m.pattern_id, m.start, m.end);
    }
    std::sort(keys.begin(), keys.end());
    return keys;
}

// Reference: search each pattern separately with find() in a loop,
// stepping one character at a time so overlaps are kept. Correct,
// but O(k * n) -- exactly what Aho-Corasick avoids.
std::vector<Key> naive_search(const std::vector<std::string>& patterns,
                              const std::string& text) {
    std::vector<Key> keys;
    for (std::size_t id = 0; id < patterns.size(); ++id) {
        for (std::size_t pos = text.find(patterns[id]); pos != std::string::npos;
             pos = text.find(patterns[id], pos + 1)) {
            keys.emplace_back(id, pos, pos + patterns[id].size());
        }
    }
    std::sort(keys.begin(), keys.end());
    return keys;
}

}  // namespace

int main() {
    // The textbook example: "ushers" contains she, he and hers.
    {
        AhoCorasick ac;
        ac.add_pattern("he");    // 0
        ac.add_pattern("she");   // 1
        ac.add_pattern("his");   // 2
        ac.add_pattern("hers");  // 3
        auto matches = ac.search("ushers");
        std::vector<Key> expected = {{0, 2, 4}, {1, 1, 4}, {3, 2, 6}};
        check(keys_of(matches) == expected, "ushers (he/she/hers)");
        std::cout << "  \"ushers\": " << matches.size()
                  << " matches from " << ac.pattern_count()
                  << " patterns, " << ac.node_count() << " automaton nodes\n";
    }

    // Overlapping occurrences of the same pattern all count.
    {
        AhoCorasick ac;
        ac.add_pattern("aa");
        auto matches = ac.search("aaaa");
        check(matches.size() == 3, "overlapping \"aa\" in \"aaaa\"");
    }

    // A pattern that is a suffix of another is reported through
    // the output link, longest first at the same end position.
    {
        AhoCorasick ac;
        ac.add_pattern("abcd");  // 0
        ac.add_pattern("bcd");   // 1
        ac.add_pattern("cd");    // 2
        ac.add_pattern("d");     // 3
        auto matches = ac.search("xabcd");
        check(matches.size() == 4 && matches[0].pattern_id == 0 &&
                  matches[3].pattern_id == 3,
              "suffix chain abcd/bcd/cd/d");
    }

    // No match, empty text, and a pattern longer than the text.
    {
        AhoCorasick ac;
        ac.add_pattern("needle");
        check(ac.search("haystack").empty(), "no match");
        check(ac.search("").empty(), "empty text");
        check(ac.search("nee").empty(), "pattern longer than text");
    }

    // Duplicate patterns keep separate ids; both are reported.
    {
        AhoCorasick ac;
        ac.add_pattern("ab");  // 0
        ac.add_pattern("ab");  // 1
        auto matches = ac.search("zabz");
        check(matches.size() == 2, "duplicate patterns both reported");
    }

    // Empty patterns and adding after build() are rejected.
    {
        AhoCorasick ac;
        bool threw = false;
        try {
            ac.add_pattern("");
        } catch (const std::invalid_argument&) {
            threw = true;
        }
        check(threw, "empty pattern rejected");

        ac.add_pattern("x");
        ac.build();
        threw = false;
        try {
            ac.add_pattern("y");
        } catch (const std::logic_error&) {
            threw = true;
        }
        check(threw, "add after build rejected");
    }

    // Randomized differential test: small alphabet (a-c) so matches
    // and overlaps are dense, 300 rounds against the naive oracle.
    {
        std::mt19937 rng(39);
        for (int round = 0; round < 300; ++round) {
            std::vector<std::string> patterns;
            AhoCorasick ac;
            std::size_t k = 1 + rng() % 8;
            for (std::size_t i = 0; i < k; ++i) {
                std::string p;
                std::size_t len = 1 + rng() % 5;
                for (std::size_t j = 0; j < len; ++j) {
                    p += static_cast<char>('a' + rng() % 3);
                }
                patterns.push_back(p);
                ac.add_pattern(p);
            }
            std::string text;
            std::size_t n = rng() % 200;
            for (std::size_t i = 0; i < n; ++i) {
                text += static_cast<char>('a' + rng() % 3);
            }
            assert(keys_of(ac.search(text)) == naive_search(patterns, text));
        }
        std::cout << "randomized differential test (300 rounds) check passed.\n";
    }

    std::cout << "All Aho-Corasick checks passed.\n";
    return 0;
}
