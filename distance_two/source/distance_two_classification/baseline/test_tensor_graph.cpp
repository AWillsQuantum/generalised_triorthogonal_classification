#include "tensor_graph.hpp"
#include <iostream>
#include <map>
#include <random>
#include <vector>

std::vector<utsp::Mask> labels_from_signature(unsigned q, unsigned signature) {
    std::vector<utsp::Mask> labels(q);
    unsigned bit = 0, column = 0;
    auto append = [&](std::vector<unsigned> indices) {
        if (!((signature >> bit++) & 1)) return;
        for (unsigned mask = 1; mask < (1U << indices.size()); ++mask) {
            for (unsigned i = 0; i < indices.size(); ++i)
                if ((mask >> i) & 1) labels[indices[i]] |= utsp::Mask(1) << column;
            ++column;
        }
    };
    for (unsigned i = 0; i < q; ++i) append({i});
    for (unsigned i = 0; i < q; ++i)
        for (unsigned j = i + 1; j < q; ++j) append({i,j});
    for (unsigned i = 0; i < q; ++i)
        for (unsigned j = i + 1; j < q; ++j)
            for (unsigned k = j + 1; k < q; ++k) append({i,j,k});
    if (column > 63) throw std::runtime_error("Test exceeds mask width");
    return labels;
}

int main() {
    std::mt19937_64 random(5306);
    std::map<std::vector<utsp::Mask>,std::vector<utsp::Mask>> graph_to_lex, lex_to_graph;
    unsigned checks = 0;
    for (unsigned q = 1; q <= 3; ++q) {
        unsigned terms = q + q*(q-1)/2 + q*(q-1)*(q-2)/6;
        for (unsigned s = 0; s < (1U << terms); ++s) {
            const auto labels = labels_from_signature(q,s);
            auto graph = tensor_graph_canonical(labels).canonical_key_words;
            auto lex = utsp::canonicalize_cubic_tensor_from_labels(labels).canonical_key_words;
            graph.insert(graph.begin(),q);
            lex.insert(lex.begin(),q);
            if (graph_to_lex.contains(graph) && graph_to_lex[graph] != lex) throw std::runtime_error("Graph collision");
            if (lex_to_graph.contains(lex) && lex_to_graph[lex] != graph) throw std::runtime_error("Graph splitting");
            graph_to_lex[graph] = lex;
            lex_to_graph[lex] = graph;
            ++checks;
        }
    }
    for (unsigned q = 1; q <= 9; ++q) {
        unsigned repetitions = q < 7 ? 10 : 2;
        for (unsigned sample = 0; sample < repetitions; ++sample) {
            std::vector<utsp::Mask> labels(q);
            for (auto& row : labels) row = random();
            const auto original = tensor_graph_canonical(labels).canonical_key_words;
            auto changed = labels;
            for (unsigned step = 0; step < 20*q; ++step) {
                unsigned i = random()%q, j = random()%q;
                if (i != j) changed[i] ^= changed[j];
            }
            if (tensor_graph_canonical(changed).canonical_key_words != original) throw std::runtime_error("Basis invariance failed");
            ++checks;
        }
    }
    std::cout << checks << " exact small-class and random-basis checks passed\n";
}
