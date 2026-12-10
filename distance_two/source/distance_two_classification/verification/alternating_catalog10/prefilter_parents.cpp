// Remove entire parents for which the weight-four rule rejects every child.
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>

using Word = std::uint32_t;
using Rows = std::array<Word, 11>;

bool has_weight_four(const Rows& rows, unsigned length) {
    Word sum = 0;
    for (unsigned i = 1; i < (1U << rows.size()); ++i) {
        sum ^= rows[std::countr_zero(i)]; // Successive Gray codewords differ in this row.
        const unsigned weight = std::popcount(sum);
        if (weight == 4 || weight == length - 4) return true;
    }
    return false;
}

bool dual_has_weight_four(const Rows& rows, unsigned length) {
    std::array<unsigned, 32> labels{};
    for (unsigned j = 0; j < length; ++j)
        for (unsigned i = 0; i < rows.size(); ++i)
            labels[j] |= ((rows[i] >> j) & 1U) << i;
    // Projectivity of the source implies that two pairs with the same sum
    // are disjoint. Their union is a weight-four word of the dual.
    std::array<bool, 2048> seen{};
    for (unsigned j = 0; j < length; ++j)
        for (unsigned k = 0; k < j; ++k) {
            const unsigned sum = labels[j] ^ labels[k];
            if (sum == 0) throw std::runtime_error("nonprojective source");
            if (seen[sum]) return true;
            seen[sum] = true;
        }
    return false;
}

int main(int argc, char** argv) {
    try {
        if (argc != 5) throw std::runtime_error("usage: n parent-u32be kept-u32be decisions-u8");
        const unsigned length = std::stoul(argv[1]);
        if (length < 24 || length > 32 || length % 2) throw std::runtime_error("invalid length");
        std::ifstream input(argv[2], std::ios::binary);
        std::ofstream kept(argv[3], std::ios::binary), reasons(argv[4], std::ios::binary);
        if (!input || !kept || !reasons) throw std::runtime_error("cannot open a stream");
        std::array<char, 44> bytes;
        std::array<std::uint64_t, 3> counts{};
        while (input.read(bytes.data(), bytes.size())) {
            Rows rows{};
            for (unsigned i = 0; i < rows.size(); ++i)
                for (unsigned j = 0; j < 4; ++j)
                    rows[i] = (rows[i] << 8) | static_cast<unsigned char>(bytes[4*i+j]);
            const int reason = has_weight_four(rows,length) ? 1 : (dual_has_weight_four(rows,length) ? 0 : 2);
            ++counts[reason];
            reasons.put(static_cast<char>(reason));
            if (reason) kept.write(bytes.data(),bytes.size());
        }
        if (!input.eof() || input.gcount()) throw std::runtime_error("truncated input");
        kept.close();
        reasons.close();
        if (!kept || !reasons) throw std::runtime_error("incomplete output");
        std::cout << counts[0] << ' ' << counts[1] << ' ' << counts[2] << '\n';
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
    return 0;
}
