// Emit local equivalence classes for comparison with literal coordinate permutations.
#include "parent_normal_orbits.hpp"
#include <iostream>

int main() {
    unsigned length;
    std::array<std::uint32_t,11> rows;
    while (std::cin >> length) {
        for (auto& v: rows) if (!(std::cin >> v)) return 1;
        ParentNormalOrbits orbits(rows,length);
        for (unsigned a=0; a<2048; ++a)
            std::cout << (a ? " " : "") << orbits.representative(a);
        std::cout << '\n';
    }
    return std::cin.eof() ? 0 : 1;
}
