// Author: Mashhood Ali
// Day 27 - Huffman coding demo: round-trips, edge cases, prefix-free
// property, and compression on skewed text.
//
// Compile and run:
//   g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o huffman_demo
//   ./huffman_demo

#include <cassert>
#include <cmath>
#include <iostream>
#include <map>
#include <string>

#include "huffman.hpp"

namespace {

void check(bool condition, const char* label) {
    assert(condition);
    std::cout << label << " check passed.\n";
}

bool is_prefix_free(const std::map<unsigned char, std::string>& codes) {
    for (const auto& first : codes) {
        for (const auto& second : codes) {
            if (first.first == second.first) continue;
            if (second.second.rfind(first.second, 0) == 0) return false;
        }
    }
    return true;
}

void print_codes(const HuffmanCodec& codec) {
    for (const auto& entry : codec.codes()) {
        const unsigned char ch = entry.first;
        if (ch == ' ') {
            std::cout << "  ' '";
        } else if (ch < 32 || ch > 126) {
            std::cout << "  0x" << std::hex << static_cast<int>(ch)
                      << std::dec;
        } else {
            std::cout << "  '" << static_cast<char>(ch) << "'";
        }
        std::cout << ": " << entry.second << '\n';
    }
}

}  // namespace

int main() {
    // ---- round-trip on a real sentence -------------------------------
    const std::string text =
        "this is an example of huffman coding in c plus plus";
    HuffmanCodec codec;
    codec.build(text);
    const HuffmanCodec::EncodedData encoded = codec.encode(text);
    check(codec.decode(encoded) == text, "Round-trip");

    std::cout << "\nHuffman codes for \"" << text << "\":\n";
    print_codes(codec);
    const std::size_t original_bits = text.size() * 8;
    const double saved = 100.0 * (1.0 - static_cast<double>(encoded.bit_count) /
                                             static_cast<double>(original_bits));
    std::cout << "\nOriginal: " << original_bits << " bits, encoded: "
              << encoded.bit_count << " bits, saved: "
              << static_cast<int>(saved + 0.5) << "%\n";
    std::cout << "Average code length: " << codec.average_code_length(text)
              << " bits/symbol, entropy: " << HuffmanCodec::entropy(text)
              << " bits/symbol\n";
    check(encoded.bit_count < original_bits, "Compression beats raw bytes");
    check(codec.average_code_length(text) <
              HuffmanCodec::entropy(text) + 1.0,
          "Average length within 1 bit of entropy");

    // ---- prefix-free property -----------------------------------------
    check(is_prefix_free(codec.codes()), "Prefix-free codes");

    // ---- frequent symbols get short codes -----------------------------
    const std::map<unsigned char, std::string>& codes = codec.codes();
    check(codes.at(' ').size() <= codes.at('x').size() &&
              codes.at('i').size() <= codes.at('x').size(),
          "Frequent symbols get the shortest codes");

    // ---- skewed text compresses hard -----------------------------------
    const std::string skewed =
        "aaaaaaaaaabbbbbbbbcccccddddeeff";
    HuffmanCodec skewed_codec;
    skewed_codec.build(skewed);
    const HuffmanCodec::EncodedData skewed_encoded =
        skewed_codec.encode(skewed);
    check(skewed_codec.decode(skewed_encoded) == skewed,
          "Skewed round-trip");
    const double skewed_saved =
        100.0 * (1.0 - static_cast<double>(skewed_encoded.bit_count) /
                            static_cast<double>(skewed.size() * 8));
    std::cout << "Skewed text \"" << skewed << "\": " << skewed.size() * 8
              << " bits -> " << skewed_encoded.bit_count << " bits ("
              << static_cast<int>(skewed_saved + 0.5) << "% saved)\n";
    check(skewed_saved > 60.0, "Skewed text saves over 60%");

    // ---- single distinct byte ------------------------------------------
    HuffmanCodec single;
    single.build("zzzzzzz");
    const HuffmanCodec::EncodedData single_encoded = single.encode("zzzzzzz");
    check(single.decode(single_encoded) == "zzzzzzz",
          "Single-symbol round-trip");
    check(single.codes().at('z') == "0", "Single symbol gets code \"0\"");
    check(single_encoded.bit_count == 7, "Single-symbol uses 1 bit each");

    // ---- empty input ----------------------------------------------------
    HuffmanCodec empty_codec;
    empty_codec.build("");
    check(empty_codec.empty() && empty_codec.alphabet_size() == 0,
          "Empty build is empty");
    check(empty_codec.decode(empty_codec.encode("")) == "",
          "Empty round-trip");

    // ---- all 256 byte values --------------------------------------------
    std::string all_bytes;
    for (int i = 0; i < 256; ++i) {
        all_bytes.push_back(static_cast<char>(i));
    }
    HuffmanCodec full;
    full.build(all_bytes);
    check(full.decode(full.encode(all_bytes)) == all_bytes,
          "All 256 byte values round-trip");
    check(full.alphabet_size() == 256, "Full 256-symbol alphabet");

    // ---- unknown byte is rejected ----------------------------------------
    HuffmanCodec narrow;
    narrow.build("abc");
    bool rejected = false;
    try {
        narrow.encode("abcd");
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    check(rejected, "Unknown byte rejected");

    std::cout << "All Huffman coding checks passed.\n";
    return 0;
}
