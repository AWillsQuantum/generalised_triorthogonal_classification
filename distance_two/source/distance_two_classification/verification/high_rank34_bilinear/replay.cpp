// Independently check the certificate on the full nullspace, built from
// dependencies of syndrome-pair columns in coordinate order.
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <set>
#include <stdexcept>
#include <vector>

using Word = std::uint64_t;
constexpr unsigned n = 34;
constexpr Word unit = (Word(1) << n) - 1;

bool vanishes(const std::vector<Word>& v, Word difference) {
    for (unsigned i = 0; i < v.size(); ++i) {
        Word restricted = difference & v[i];
        for (unsigned j = 0; j <= i; ++j)
            if (std::popcount(restricted & v[j]) & 1) return false;
    }
    return true;
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("Use rank physical-input certificates");
        unsigned r = std::stoul(argv[1]);
        if (r < 2 || r > 10) throw std::runtime_error("Unsupported replay rank");
        std::ifstream physical(argv[2], std::ios::binary), evidence(argv[3], std::ios::binary);
        if (!physical || !evidence) throw std::runtime_error("Cannot read input");
        std::vector<Word> lift(1U << r);
        for (unsigned s = 0; s < lift.size(); ++s) {
            unsigned idx = 0;
            for (unsigned i = 0; i < r; ++i)
                for (unsigned j = i; j < r; ++j, ++idx)
                    lift[s] |= Word((s >> i) & (s >> j) & 1) << idx;
        }
        std::array<unsigned char, 80> buffer{};
        std::uint64_t classes = 0, eligible = 0, passed = 0, missing = 0;
        while (physical.read(reinterpret_cast<char*>(buffer.data()), r*8)) {
            int hi = evidence.get(), lo = evidence.get();
            if (hi < 0 || lo < 0) throw std::runtime_error("Incomplete coefficients");
            unsigned c = unsigned(hi*256 + lo);
            std::array<unsigned, n> syndromes{};
            Word difference = unit;
            for (unsigned i = 0; i < r; ++i) {
                Word x = 0;
                for (unsigned b = 0; b < 8; ++b) x = x*256 + buffer[i*8+b];
                if (!x || x > unit) throw std::runtime_error("Invalid check row");
                if ((c >> i) & 1) difference ^= x;
                while (x) {
                    syndromes[std::countr_zero(x)] |= 1U << i;
                    x &= x - 1;
                }
            }
            ++classes;
            std::array<bool, 1024> seen{};
            unsigned unique = 0;
            for (unsigned s : syndromes) {
                unique += !seen[s];
                seen[s] = true;
            }
            if (seen[0] || unique == n) {
                if (c != 65535) throw std::runtime_error("Wrong eligibility status");
                continue;
            }
            ++eligible;
            if (c >= lift.size() && c != 65534) throw std::runtime_error("Invalid check combination");
            if (c != 65534 && difference == 0) { ++passed; continue; }
            std::array<Word, 64> pivots{}, histories{};
            std::vector<Word> kernel;
            for (unsigned j = 0; j < n; ++j) {
                Word y = lift[syndromes[j]], v = Word(1) << j;
                while (y) {
                    unsigned b = std::bit_width(y)-1;
                    if (!pivots[b]) { pivots[b] = y; histories[b] = v; break; }
                    y ^= pivots[b];
                    v ^= histories[b];
                }
                if (!y) kernel.push_back(v);
            }
            if (c != 65534) {
                if (!vanishes(kernel, difference)) throw std::runtime_error("Failed bilinear identity");
                ++passed;
            } else {
                // Negative answers are uncommon. Check every possible h directly.
                for (unsigned test = 0; test < lift.size(); ++test) {
                    Word residual = 0;
                    for (unsigned j = 0; j < n; ++j)
                        if (!(std::popcount(test & syndromes[j]) & 1)) residual |= Word(1) << j;
                    if (vanishes(kernel, residual)) throw std::runtime_error("Missed check combination");
                }
                ++missing;
            }
        }
        if (!physical.eof() || physical.gcount() || evidence.get() != -1 || evidence.bad())
            throw std::runtime_error("Trailing or truncated input");
        std::cout << "{\"classes\":" << classes << ",\"eligible\":" << eligible
                  << ",\"bilinear_certified\":" << passed << ",\"outside_test\":" << missing << "}\n";
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n'; return 1;
    }
}
