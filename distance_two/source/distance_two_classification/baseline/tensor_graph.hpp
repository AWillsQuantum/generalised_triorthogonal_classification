#pragma once
#include "utsp/native_core.hpp"
#include "utsp/tensor_canonical.hpp"
#include <bliss/graph.hh>
#include <bliss/stats.hh>
#include <algorithm>
#include <bit>
#include <numeric>
#include <stdexcept>
#include <vector>

// The bipartite nonzero primal/dual pairing graph fixes GL(q,2) and its
// contragredient action. A coloured gadget for each unordered pair records
// its contraction T(x,y,*) in the dual space, including the zero form.
// Thus graph isomorphisms are exactly linear tensor isomorphisms.
inline utsp::DirectTensorCanonicalForm tensor_graph_canonical(
        std::span<const utsp::Mask> labels) {
    const unsigned q = labels.size();
    if (!q || q > 10) throw std::runtime_error("Tensor graph supports 1..10 logical rows");
    const unsigned size = 1U << q;
    std::vector<utsp::Mask> words(size);
    for (unsigned v = 1; v < size; ++v)
        words[v] = words[v & (v - 1)] ^ labels[std::countr_zero(v)];
    bliss::Graph graph;
    std::vector<unsigned> primal(size), dual(size);
    for (unsigned v = 1; v < size; ++v) primal[v] = graph.add_vertex(0);
    dual[0] = graph.add_vertex(2);
    for (unsigned f = 1; f < size; ++f) dual[f] = graph.add_vertex(1);
    for (unsigned v = 1; v < size; ++v)
        for (unsigned f = 1; f < size; ++f)
            if (std::popcount(v & f) % 2) graph.add_edge(primal[v], dual[f]);
    for (unsigned a = 1; a < size; ++a) {
        for (unsigned b = a; b < size; ++b) {
            unsigned contraction = 0;
            for (unsigned i = 0; i < q; ++i)
                contraction |= (std::popcount(words[a] & words[b] & labels[i]) % 2) << i;
            const auto product = graph.add_vertex(a == b ? 3 : 4);
            graph.add_edge(product, primal[a]);
            if (a != b) graph.add_edge(product, primal[b]);
            graph.add_edge(product, dual[contraction]);
        }
    }
    graph.set_splitting_heuristic(bliss::Graph::shs_fsm);
    bliss::Stats stats;
    const auto* canonical = graph.canonical_form(stats, nullptr, nullptr);
    std::vector<unsigned> ordered(size - 1);
    std::iota(ordered.begin(), ordered.end(), 1);
    std::sort(ordered.begin(), ordered.end(), [&](unsigned a, unsigned b) {
        return canonical[primal[a]] < canonical[primal[b]];
    });
    std::vector<utsp::Mask> independent;
    std::vector<std::uint32_t> basis;
    for (auto vector : ordered) {
        auto enlarged = independent;
        enlarged.push_back(vector);
        if (utsp::gf2_rank(enlarged) > independent.size()) {
            independent = std::move(enlarged);
            basis.push_back(vector);
        }
        if (basis.size() == q) break;
    }
    utsp::DirectTensorCanonicalForm result;
    result.logical_qubits = q;
    result.new_basis_in_old_coordinates = basis;
    result.canonical_key_words = utsp::interleaved_tensor_words_from_labels(labels, basis);
    result.canonical_key = result.canonical_key_words.front();
    return result;
}
