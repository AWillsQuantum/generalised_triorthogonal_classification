#pragma once
// Invariant partitions for the alternating intrinsic-14 output sector.
#define main original_normalizer_main
#include "../intrinsic_normalization/normalize.cpp"
#undef main
#include "../unit30_output/kernel_colors.hpp"

void write_partition(const Classes& classes) {
    bool comma = false;
    std::cout << '[';
    for (const auto& [signature, points] : classes) {
        if (comma) std::cout << ',';
        std::cout << '[';
        array_json(signature);
        std::cout << ',' << points.size() << ']';
        comma = true;
    }
    std::cout << ']';
}

Classes kernel_partition(const Tensor& t, bool describe) {
    auto classes = rank_colors(t);
    if (describe) write_partition(classes);
    auto points = spanning(t.q, classes);
    if (points.needed > 256) {
        for (unsigned round = 0; round < 3; ++round) {
            auto next = refine(t, classes);
            if (next.size() == classes.size()) break;
            classes = std::move(next);
            if (describe) { std::cout << ','; write_partition(classes); }
            if (spanning(t.q, classes).needed <= 256) break;
        }
    }
    classes = refine(t, classes);
    if (describe) { std::cout << ','; write_partition(classes); }
    for (unsigned round = 0; round < 4; ++round) {
        auto next = kernel_refine(t, classes);
        bool stable = next.size() == classes.size();
        classes = std::move(next);
        if (describe) { std::cout << ','; write_partition(classes); }
        if (stable) break;
    }
    return classes;
}

Tensor read_tensor(const std::string& line) {
    std::istringstream input(line);
    unsigned q = 0;
    if (!(input >> q) || q != 14) throw std::runtime_error("Expected intrinsic dimension 14");
    std::vector<Word> words;
    Word word;
    while (input >> word) words.push_back(word);
    if (!input.eof() || words.size() != 8) throw std::runtime_error("Malformed tensor");
    Tensor t(q, words);
    Form products{};
    unsigned rank = 0;
    for (unsigned i=0; i<q; ++i) {
        if (t.product(1U<<i, 1U<<i)) throw std::runtime_error("Tensor must be alternating");
        for (unsigned j=0; j<i; ++j) rank += insert(products, t.product(1U<<j, 1U<<i));
    }
    if (rank != q) throw std::runtime_error("Tensor has a radical");
    return t;
}

