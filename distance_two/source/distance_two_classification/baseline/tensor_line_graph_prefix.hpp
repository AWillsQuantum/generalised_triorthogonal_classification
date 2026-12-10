#pragma once
#include "utsp/native_core.hpp"
#include "utsp/tensor_canonical.hpp"
#include <bliss/graph.hh>
#include <bliss/stats.hh>
#include <algorithm>
#include <bit>
#include <chrono>
#include <numeric>
#include <stdexcept>
#include <vector>

struct LineGraphMetrics {
    unsigned vertices=0;
    std::uint64_t edges=0;
    double build_seconds=0,canonical_seconds=0;
};

// D(a)=T(a,a,-) is linear. On {a,b,c=a+b}, the quantity
// K=T(a,b,-)+D(a)+D(b) is independent of which pair defines the line.
// One line gadget records K and three primal neighbors. Diagonal gadgets
// record D. The primal-dual pairing graph still forces contragredient GL.
inline utsp::DirectTensorCanonicalForm tensor_line_graph_canonical(
        std::span<const utsp::Mask> labels, LineGraphMetrics* metrics=nullptr) {
    const unsigned q=labels.size();
    if (!q || q>16) throw std::runtime_error("Line graph supports dimensions1..16");
    const auto start=std::chrono::steady_clock::now();
    const unsigned size=1U<<q;
    std::vector<utsp::Mask> words(size);
    for (unsigned v=1;v<size;++v)
        words[v]=words[v&(v-1)]^labels[std::countr_zero(v)];
    bliss::Graph graph;
    std::uint64_t edge_count=0;
    auto edge=[&](unsigned a,unsigned b){graph.add_edge(a,b);++edge_count;};
    std::vector<unsigned> primal(size),dual(size);
    for(unsigned v=1;v<size;++v) primal[v]=graph.add_vertex(0);
    dual[0]=graph.add_vertex(2);
    for(unsigned f=1;f<size;++f) dual[f]=graph.add_vertex(1);
    for(unsigned v=1;v<size;++v)
        for(unsigned f=1;f<size;++f)
            if(std::popcount(v&f)%2)edge(primal[v],dual[f]);
    for(unsigned a=1;a<size;++a) {
        unsigned diagonal=0;
        for(unsigned i=0;i<q;++i)
            diagonal|=(std::popcount(words[a]&labels[i])%2)<<i;
        auto product=graph.add_vertex(3);
        edge(product,primal[a]);edge(product,dual[diagonal]);
    }
    for(unsigned a=1;a<size;++a)for(unsigned b=a+1;b<size;++b) {
        const unsigned c=a^b;
        if(b>=c)continue;
        unsigned contraction=0;
        // (x&y)^x^y equals x|y for binary coordinate-cube tensors.
        for(unsigned i=0;i<q;++i)
            contraction|=(std::popcount((words[a]|words[b])&labels[i])%2)<<i;
        auto line=graph.add_vertex(4);
        edge(line,primal[a]);edge(line,primal[b]);edge(line,primal[c]);
        edge(line,dual[contraction]);
    }
    const auto built=std::chrono::steady_clock::now();
    graph.set_splitting_heuristic(bliss::Graph::shs_fsm);
    bliss::Stats statistics;
    const auto* canonical=graph.canonical_form(statistics,nullptr,nullptr);
    if(!canonical)throw std::runtime_error("No canonical labeling");
    const auto finished=std::chrono::steady_clock::now();
    if(metrics) {
        metrics->vertices=graph.get_nof_vertices();metrics->edges=edge_count;
        metrics->build_seconds=std::chrono::duration<double>(built-start).count();
        metrics->canonical_seconds=std::chrono::duration<double>(finished-built).count();
    }
    std::vector<unsigned> ordered(size-1);
    std::iota(ordered.begin(),ordered.end(),1);
    std::sort(ordered.begin(),ordered.end(),[&](unsigned a,unsigned b){return canonical[primal[a]]<canonical[primal[b]];});
    std::vector<utsp::Mask> independent;
    std::vector<std::uint32_t> basis;
    for(auto v:ordered) {
        auto enlarged=independent;enlarged.push_back(v);
        if(utsp::gf2_rank(enlarged)>independent.size()) {
            independent=std::move(enlarged);basis.push_back(v);
        }
        if(basis.size()==q)break;
    }
    utsp::DirectTensorCanonicalForm result;
    result.logical_qubits=q;result.new_basis_in_old_coordinates=basis;
    result.canonical_key_words=utsp::interleaved_tensor_words_from_labels(labels,basis);
    result.canonical_key=result.canonical_key_words.front();
    return result;
}
