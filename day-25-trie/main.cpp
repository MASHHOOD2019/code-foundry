// Author: Mashhood Ali
// Day 25 - Trie demo: insert / search / prefix / autocomplete / erase.
//
// Compile and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o trie_demo
//   ./trie_demo

#include <cassert>
#include <iostream>
#include <string>
#include <vector>

#include "trie.hpp"

namespace {

void check(bool condition, const char* label) {
    assert(condition);
    std::cout << label << " check passed.\n";
}

void print_suggestions(const Trie& trie, const std::string& prefix,
                       std::size_t limit = 0) {
    const std::vector<std::string> words = trie.autocomplete(prefix, limit);
    std::cout << "  \"" << prefix << "\" ->";
    for (const std::string& word : words) std::cout << ' ' << word;
    std::cout << '\n';
}

}  // namespace

int main() {
    Trie trie;

    // ---- insert / search / size -------------------------------------
    const std::vector<std::string> words = {
        "car", "card", "care", "careful", "cart", "cat", "catch",
        "dog", "door", "dorm", "apple", "application", "apply",
    };
    for (const std::string& word : words) {
        check(trie.insert(word), ("insert " + word).c_str());
    }
    check(trie.size() == words.size(), "Size");
    check(!trie.insert("car"), "Duplicate insert rejected");
    check(trie.size() == words.size(), "Size unchanged after duplicate");
    check(trie.search("car") && trie.search("careful") &&
              trie.search("application"),
          "Search finds stored words");
    check(!trie.search("careless") && !trie.search("ca") &&
              !trie.search("apples"),
          "Search rejects absent words and prefixes");
    check(!trie.insert("") && !trie.insert("hello-world") &&
              !trie.insert("c++"),
          "Invalid words rejected");
    // Case-insensitive: "Cat" normalizes to "cat", already stored.
    check(!trie.insert("Cat"), "Case-insensitive duplicate rejected");
    check(trie.search("DOG"), "Case-insensitive search");

    // ---- prefix checks ----------------------------------------------
    check(trie.starts_with("ca") && trie.starts_with("car") &&
              trie.starts_with("app") && trie.starts_with(""),
          "Prefix checks");
    check(!trie.starts_with("cab") && !trie.starts_with("z"),
          "Absent prefixes rejected");

    // ---- autocomplete ------------------------------------------------
    std::cout << "Autocomplete results:\n";
    print_suggestions(trie, "car");
    print_suggestions(trie, "ca");
    print_suggestions(trie, "app");
    print_suggestions(trie, "z");
    check(trie.autocomplete("car") ==
              std::vector<std::string>({"car", "card", "care", "careful",
                                        "cart"}),
          "Autocomplete 'car'");
    check(trie.autocomplete("ca") ==
              std::vector<std::string>({"car", "card", "care", "careful",
                                        "cart", "cat", "catch"}),
          "Autocomplete 'ca' is lexicographic");
    check(trie.autocomplete("app", 2) ==
              std::vector<std::string>({"apple", "application"}),
          "Autocomplete limit");
    check(trie.autocomplete("z").empty(), "Autocomplete absent prefix");

    // ---- erase --------------------------------------------------------
    check(trie.erase("careful"), "Erase 'careful'");
    check(!trie.search("careful") && trie.search("care"),
          "Erased word gone, its prefix word kept");
    check(trie.autocomplete("car") ==
              std::vector<std::string>({"car", "card", "care", "cart"}),
          "Autocomplete after erase");
    check(!trie.erase("careful") && !trie.erase("careless"),
          "Erasing an absent word fails");
    check(trie.erase("car"), "Erase 'car' (a prefix of other words)");
    check(!trie.search("car") && trie.search("card") && trie.search("care"),
          "Other words sharing the prefix survive");
    check(trie.size() == words.size() - 2, "Size after erases");
    check(trie.erase("apple") && trie.erase("application") &&
              trie.erase("apply"),
          "Erase whole 'app' branch");
    check(!trie.starts_with("app") && trie.starts_with("c"),
          "Pruned branch gone, other branches intact");

    std::cout << "All trie checks passed (" << trie.size()
              << " words left in the trie).\n";
    return 0;
}
