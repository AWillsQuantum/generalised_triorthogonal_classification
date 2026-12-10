#include "fourword_selector.hpp"
#include <array>
#include <cstdint>
#include <iostream>

int main() {
    unsigned length;
    while (std::cin >> length) {
        std::array<std::uint32_t, 11> rows{};
        unsigned count;
        for (auto& row: rows) {
            if (!(std::cin >> row)) return 1;
        }
        if (!(std::cin >> count) || length > 32) return 1;
        FourWordSelector select(rows, length);
        for (unsigned i = 0; i < count; ++i) {
            unsigned normal;
            if (!(std::cin >> normal) || normal == 0 || normal >= 2048) return 1;
            std::cout << select.accept(normal) << ' ';
        }
        std::cout << '\n';
    }
    return std::cin.eof() ? 0 : 1;
}
