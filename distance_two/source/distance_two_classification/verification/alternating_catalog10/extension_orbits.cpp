// Enumerate a linear group action on a small binary quotient space.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

using U32 = std::uint32_t;
using U64 = std::uint64_t;
using Tables = std::array<std::array<U32, 512>, 3>;

int main(int argc, char** argv) {
    try {
        if (argc != 3) throw std::runtime_error("usage: action.txt orbits.txt");
        std::ifstream in(argv[1]);
        std::ofstream out(argv[2]);
        unsigned d, generators;
        if (!(in >> d >> generators) || d == 0 || d > 27 || generators == 0 || generators > 128 || !out)
            throw std::runtime_error("unsupported action");
        const U32 size = U32(1) << d;
        std::vector<Tables> action(generators);
        for (auto& table: action) {
            std::array<U32, 27> columns{}, pivots{};
            for (unsigned i = 0; i < d; ++i) {
                if (!(in >> columns[i]) || columns[i] >= size) throw std::runtime_error("bad image");
                U32 x = columns[i];
                while (x) {
                    const auto j = std::countr_zero(x);
                    if (!pivots[j]) { pivots[j] = x; break; }
                    x ^= pivots[j];
                }
                if (!x) throw std::runtime_error("singular generator");
            }
            for (unsigned b = 0; b < 3; ++b) {
                table[b][0] = 0;
                for (unsigned i = 1; i < 512; ++i)
                    table[b][i] = table[b][i & (i-1)] ^ columns[9*b + std::countr_zero(i)];
            }
        }
        std::string tail;
        if (in >> tail) throw std::runtime_error("trailing action data");
        std::vector<U64> seen((U64(size)+63)/64);
        std::vector<U32> orbit;
        U64 covered = 0, classes = 0;
        for (U32 first = 0; first < size; ++first) {
            const U64 bit = U64(1) << (first&63);
            if (seen[first>>6] & bit) continue;
            seen[first>>6] |= bit;
            orbit.clear();
            orbit.push_back(first);
            for (std::size_t p = 0; p < orbit.size(); ++p) {
                const U32 x = orbit[p];
                for (const auto& t: action) {
                    const U32 y = t[0][x&511] ^ t[1][(x>>9)&511] ^ t[2][x>>18];
                    const U64 mark = U64(1) << (y&63);
                    U64& word = seen[y>>6];
                    if (!(word & mark)) { word |= mark; orbit.push_back(y); }
                }
            }
            ++classes;
            covered += orbit.size();
            out << first << ' ' << orbit.size() << '\n';
        }
        out.close();
        if (!out || covered != size) throw std::runtime_error("incomplete orbit enumeration");
        std::cout << classes << ' ' << covered << '\n';
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
    return 0;
}
