// Replay physical cubic coefficients; no search or orbit enumeration.
#include "invariant.h"
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
int main() {
    using U = std::uint64_t;
    std::array<U,10> rows{};
    while (std::cin >> rows[0]) {
        for (unsigned i=1;i<10;++i) if (!(std::cin >> rows[i])) return 2;
        std::array<U,2> words{};
        unsigned t=0;
        for (unsigned i=0;i<10;++i) for (unsigned j=i+1;j<10;++j)
            for (unsigned k=j+1;k<10;++k,++t)
                words[t/64] |= U(std::popcount(rows[i]&rows[j]&rows[k])&1) << (t%64);
        if (t!=120) return 3;
        std::cout << bcf10::inv::hash(words[0],words[1]) << '\n';
    }
    return std::cin.eof() ? 0 : 4;
}
