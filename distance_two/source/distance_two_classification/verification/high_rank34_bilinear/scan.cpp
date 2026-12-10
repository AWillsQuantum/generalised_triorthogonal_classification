// Construct a check combination whose mixed constraints force an alternating output.
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using Word = std::uint64_t;
constexpr unsigned n = 34;
constexpr Word unit = (Word(1) << n) - 1;
constexpr unsigned ineligible = 65535, unresolved = 65534;
using Basis = std::array<Word, n>;

bool insert(Basis& pivots, Word x) {
    while (x) {
        const auto b = std::countr_zero(x);
        if (!pivots[b]) {
            pivots[b] = x;
            return true;
        }
        x ^= pivots[b];
    }
    return false;
}

std::vector<Word> kernel(const Basis& equations) {
    std::vector<Word> vectors;
    for (unsigned free = 0; free < n; ++free) {
        if (equations[free]) continue;
        Word x = Word(1) << free;
        for (int j = n - 1; j >= 0; --j) {
            if (std::popcount(equations[j] & x) & 1) x ^= Word(1) << j;
        }
        vectors.push_back(x);
    }
    return vectors;
}

unsigned certificate(const std::vector<Word>& h) {
    unsigned r = h.size();
    Word support = 0;
    for (auto row : h) support |= row;
    if (support != unit) return ineligible;
    std::array<bool, 2048> labels{};
    bool repeated = false;
    for (unsigned j = 0; j < n && !repeated; ++j) {
        unsigned label = 0;
        for (unsigned i = 0; i < r; ++i) label |= ((h[i] >> j) & 1) << i;
        repeated = labels[label];
        labels[label] = true;
    }
    if (!repeated) return ineligible;

    // The enumerator stores descending high-pivot RREF. An all-ones member
    // uses every row because every pivot column has exactly one set bit.
    Word sum = 0;
    for (auto row : h) sum ^= row;
    if (sum == unit) return (1U << r) - 1;

    Basis products{}, span{};
    for (unsigned i = 0; i < r; ++i) {
        insert(span, h[i]);
        for (unsigned j = 0; j <= i; ++j) insert(products, h[i] & h[j]);
    }
    std::vector<Word> quotient;
    for (Word v : kernel(products)) if (insert(span, v)) quotient.push_back(v);

    // On H times V, both B_1 and every B_h vanish by V=(H*H)^perp.
    // It suffices to solve the form identity on the chosen quotient basis.
    Basis equations{};
    for (unsigned i = 0; i < quotient.size(); ++i) {
        for (unsigned j = 0; j <= i; ++j) {
            Word z = quotient[i] & quotient[j];
            Word eq = Word(std::popcount(z) & 1) << r;
            for (unsigned b = 0; b < r; ++b) eq |= Word(std::popcount(z & h[b]) & 1) << b;
            insert(equations, eq);
            if (equations[r]) return unresolved;
        }
    }
    Word solution = Word(1) << r;
    for (int b = int(r) - 1; b >= 0; --b) {
        if (std::popcount(equations[b] & solution) & 1) solution ^= Word(1) << b;
    }
    return solution ^ (Word(1) << r);
}

int main(int argc, char** argv) {
    try {
        if (argc != 6) throw std::runtime_error("Use rank input first count output");
        unsigned r = std::stoul(argv[1]);
        if (r < 2 || r > 11) throw std::runtime_error("Invalid check rank");
        const auto first = std::stoull(argv[3]), count = std::stoull(argv[4]);
        std::ifstream input(argv[2], std::ios::binary);
        std::ofstream output(argv[5], std::ios::binary);
        if (!input || !output) throw std::runtime_error("Cannot open input or output");
        input.seekg(first * 8 * r);
        std::vector<Word> rows(r);
        std::array<unsigned char, 88> bytes{};
        std::uint64_t eligible_count = 0, certified = 0;
        for (std::uint64_t i = 0; i < count; ++i) {
            input.read(reinterpret_cast<char*>(bytes.data()), r*8);
            if (!input) throw std::runtime_error("Truncated input");
            for (unsigned k = 0; k < r; ++k) {
                Word x = 0;
                for (unsigned b = 0; b < 8; ++b) x = (x << 8) | bytes[k*8+b];
                if (!x || x > unit) throw std::runtime_error("Invalid physical mask");
                rows[k] = x;
            }
            unsigned c = certificate(rows);
            eligible_count += c != ineligible;
            certified += c < unresolved;
            output.put(char(c >> 8));
            output.put(char(c & 255));
        }
        output.close();
        if (!output) throw std::runtime_error("Write failed");
        std::cout << first << ' ' << count << ' ' << eligible_count << ' ' << certified << '\n';
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n'; return 1;
    }
}
