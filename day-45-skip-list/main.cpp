// Author: Mashhood Ali
// Day 45 demo: skip list ordered map, checked against std::map.
// Build: g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o skip_list_demo
#include "skip_list.hpp"

#include <cassert>
#include <cstdio>
#include <map>
#include <random>
#include <string>
#include <vector>

int main() {
    // Basic behaviour: insert, overwrite, find, erase, ordering.
    SkipList<std::string, int> scores(42);
    assert(scores.empty());
    assert(scores.insert("bilal", 71));
    assert(scores.insert("ayesha", 88));
    assert(scores.insert("chen", 64));
    assert(!scores.insert("bilal", 75));  // overwrite, not new
    assert(scores.size() == 3);
    assert(*scores.find("bilal") == 75);
    assert(scores.find("dana") == nullptr);
    assert(*scores.lower_bound("b") == "bilal");
    assert(*scores.lower_bound("bilal") == "bilal");
    assert(scores.lower_bound("z") == nullptr);
    std::vector<std::string> order;
    scores.for_each([&](const std::string& k, int) { order.push_back(k); });
    assert((order == std::vector<std::string>{"ayesha", "bilal", "chen"}));
    assert(scores.erase("bilal"));
    assert(!scores.erase("bilal"));
    assert(scores.size() == 2);
    std::printf("basic checks passed\n");

    // Randomised check: 50,000 mixed operations against std::map.
    SkipList<int, int> list(12345);
    std::map<int, int> reference;
    std::mt19937 rng(20261223);
    for (int i = 0; i < 50000; ++i) {
        const int key = static_cast<int>(rng() % 5000);
        switch (rng() % 3) {
            case 0: {
                const int value = static_cast<int>(rng());
                assert(list.insert(key, value) ==
                       reference.insert_or_assign(key, value).second);
                break;
            }
            case 1:
                assert(list.erase(key) == (reference.erase(key) > 0));
                break;
            default: {
                const int* got = list.find(key);
                auto it = reference.find(key);
                assert((got == nullptr) == (it == reference.end()));
                if (got != nullptr) assert(*got == it->second);
                const int* lb = list.lower_bound(key);
                auto ref_lb = reference.lower_bound(key);
                assert((lb == nullptr) == (ref_lb == reference.end()));
                if (lb != nullptr) assert(*lb == ref_lb->first);
                break;
            }
        }
        assert(list.size() == reference.size());
    }
    auto it = reference.begin();
    list.for_each([&](int k, int v) {
        assert(it != reference.end());
        assert(k == it->first && v == it->second);
        ++it;
    });
    assert(it == reference.end());
    std::printf("randomised check passed: 50000 operations vs std::map, "
                "%zu keys live\n", list.size());

    const auto counts = list.level_counts();
    std::printf("level populations:");
    for (std::size_t c : counts) std::printf(" %zu", c);
    std::printf("\nAll skip list checks passed\n");
    return 0;
}
