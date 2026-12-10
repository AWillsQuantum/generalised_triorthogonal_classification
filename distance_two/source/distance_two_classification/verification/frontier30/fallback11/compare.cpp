// Search for a change of basis between two radical-free alternating 11-tensors.
#define main original_bounded_normalizer_main
#include "../../unit_native_output/normalize_pinned.cpp"
#undef main
#include <chrono>
#include "../../unit30_output/kernel_colors.hpp"
#include "solver.inc"

int main(int argc, char** argv) {
    try {
        if (argc != 2) throw std::runtime_error("Expected a positive search time in milliseconds");
        const long milliseconds = std::stol(argv[1]);
        if (milliseconds < 1) throw std::runtime_error("Invalid time limit");
        std::string line;
        while (std::getline(std::cin, line)) {
            std::istringstream input(line);
            std::vector<Word> source_words(4), target_words(4);
            for (auto& w : source_words) if (!(input >> w)) throw std::runtime_error("Invalid source words");
            for (auto& w : target_words) if (!(input >> w)) throw std::runtime_error("Invalid target words");
            std::string extra;
            if (input >> extra) throw std::runtime_error("Unexpected input field");
            Tensor a(11, source_words), b(11, target_words);
            for (unsigned i = 0; i < 11; ++i) {
                if (a.product(1U << i, 1U << i) || b.product(1U << i, 1U << i))
                    throw std::runtime_error("Expected alternating tensors");
            }
            try {
                Search search(a, b);
                search.deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(milliseconds);
                if (search.visit(0)) {
                    const auto basis = inverse_images(search.source, search.target);
                    if (a.coefficients(basis) != target_words) throw std::logic_error("Invalid tensor witness");
                    std::cout << "{\"status\":\"matched\",\"basis\":";
                    array_json(basis);
                    std::cout << ",\"nodes\":" << search.nodes << "}\n";
                } else {
                    std::cout << "{\"status\":\"unresolved\",\"nodes\":" << search.nodes << "}\n";
                }
            } catch (const std::runtime_error& err) {
                const std::string reason = err.what();
                if (reason != "Different invariant colors" && reason != "Different invariant class" &&
                    reason != "Different dual invariant") throw;
                std::cout << "{\"status\":\"different_invariant\"}\n";
            }
        }
    } catch (const std::exception& err) {
        std::cerr << err.what() << '\n';
        return 1;
    }
}
