// Reject target tensors only when a GL(9,2)-invariant contraction-rank count disagrees.
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <stdexcept>

using Form = std::array<unsigned, 9>;
using Spectrum = std::array<unsigned, 5>;  // Ranks 0, 2, 4, 6, 8.

unsigned rank(Form rows) {
    unsigned used = 0;
    for (unsigned col = 1; col < 512 && used < 9; col <<= 1) {
        unsigned pivot = used;
        while (pivot < 9 && !(rows[pivot] & col)) ++pivot;
        if (pivot == 9) continue;
        std::swap(rows[pivot], rows[used]);
        for (unsigned j = used + 1; j < 9; ++j)
            if (rows[j] & col) rows[j] ^= rows[used];
        ++used;
    }
    return used;
}

unsigned matches(const std::array<std::uint64_t, 9>& rows, const std::array<Spectrum, 3>& targets) {
    std::array<Form, 9> unit{};
    for (unsigned i = 0; i < 9; ++i) {
        for (unsigned j = i; j < 9; ++j) {
            if (std::popcount(rows[i] & rows[j]) % 2) throw std::runtime_error("Gram tensor is nonzero");
            for (unsigned k = j + 1; i < j && k < 9; ++k) {
                if (std::popcount(rows[i] & rows[j] & rows[k]) % 2) {
                    unit[i][j] |= 1U << k; unit[i][k] |= 1U << j;
                    unit[j][i] |= 1U << k; unit[j][k] |= 1U << i;
                    unit[k][i] |= 1U << j; unit[k][j] |= 1U << i;
                }
            }
        }
    }
    Form current{};
    Spectrum counts{};
    unsigned possibles = 7;
    // Consecutive nonzero reflected Gray codes differ in bit countr_zero(i).
    for (unsigned i = 1; i < 512 && possibles; ++i) {
        const Form& change = unit[std::countr_zero(i)];
        for (unsigned j = 0; j < 9; ++j) current[j] ^= change[j];
        const unsigned r = rank(current);
        if (r % 2 || r > 8) throw std::runtime_error("Contraction is not alternating");
        const unsigned pos = r / 2;
        ++counts[pos];
        for (unsigned t = 0; t < targets.size(); ++t)
            if (counts[pos] > targets[t][pos]) possibles &= ~(1U << t);
    }
    return possibles;
}

int main() {
    try {
        std::array<Spectrum, 3> targets;
        for (Spectrum& s : targets) {
            unsigned total = 0;
            for (unsigned& x : s) {
                if (!(std::cin >> x)) throw std::runtime_error("Incomplete target counts");
                total += x;
            }
            if (total != 511 || s[0]) throw std::runtime_error("Invalid target spectrum");
        }
        std::uint64_t id, seen = 0;
        while (std::cin >> id) {
            if (id != seen) throw std::runtime_error("Missing row index");
            std::array<std::uint64_t, 9> rows;
            for (auto& v : rows)
                if (!(std::cin >> v) || !v || v >> 32) throw std::runtime_error("Invalid physical row");
            const unsigned targets_matched = matches(rows, targets);
            if (targets_matched) std::cout << seen << ' ' << targets_matched << '\n';
            ++seen;
        }
        if (!std::cin.eof()) throw std::runtime_error("Unexpected input");
        std::cout << "complete " << seen << '\n';
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
