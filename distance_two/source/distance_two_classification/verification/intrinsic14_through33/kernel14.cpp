#include "kernel14.hpp"

int main() {
    try {
        std::string line;
        while (std::getline(std::cin, line)) {
            auto t = read_tensor(line);
            std::cout << "{\"partitions\":[";
            auto classes = kernel_partition(t, true);
            std::cout << "],\"spanning_points\":" << spanning(t.q, classes).needed << "}\n";
        }
    } catch (const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }
}
