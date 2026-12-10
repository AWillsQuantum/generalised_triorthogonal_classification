#pragma once
#include "utsp/native_core.hpp"
#include "utsp/tensor_canonical.hpp"
#include <bliss/graph.hh>
#include <bliss/stats.hh>
#include <algorithm>
#include <array>
#include <bit>
#include <map>
#include <numeric>
#include <optional>
#include <stdexcept>
#include <vector>

// Versioned scientific constants: changing either requires a new key scheme.
inline constexpr unsigned spanning_primal_cap_v1=128;
inline constexpr unsigned spanning_seed_cap_v1=128;
struct SpanningGraphMetrics { unsigned primal=0,vertices=0; };

namespace d2_spanning_v1 {
using Basis=std::array<unsigned,15>;
inline bool insert(Basis& pivots,unsigned word) {
    while(word) {
        const unsigned p=std::bit_width(word)-1;
        if(!pivots[p]) {pivots[p]=word;return true;}
        word^=pivots[p];
    }
    return false;
}
inline unsigned contraction(utsp::Mask pair,std::span<const utsp::Mask> labels) {
    unsigned f=0;
    for(unsigned i=0;i<labels.size();++i) f|=(std::popcount(pair&labels[i])&1U)<<i;
    return f;
}

// The optional result is absent only when a WHOLE invariant signature class
// would exceed the cap. The production caller always uses the fixed v1 cap.
inline std::optional<utsp::DirectTensorCanonicalForm> canonical(
        std::span<const utsp::Mask> labels,SpanningGraphMetrics* metrics=nullptr,
        unsigned cap=spanning_primal_cap_v1) {
    const unsigned q=labels.size();
    if(!q || q>14 || !cap || cap>256 || utsp::gf2_rank(labels)!=q
            || !utsp::tensor_radical_basis(labels).empty())
        throw std::runtime_error("Spanning graph needs 1..14 independent radical-free labels");
    const unsigned size=1U<<q;
    std::vector<utsp::Mask> words(size);
    std::vector<unsigned> ranks(size);
    std::map<unsigned,std::vector<unsigned>> by_rank;
    for(unsigned v=1;v<size;++v) {
        words[v]=words[v&(v-1)]^labels[std::countr_zero(v)];
        Basis pivots{};
        for(auto row:labels) ranks[v]+=insert(pivots,contraction(words[v]&row,labels));
        by_rank[ranks[v]].push_back(v);
    }
    std::vector<std::pair<unsigned,unsigned>> seeds;
    for(const auto& [rank,points]:by_rank) seeds.emplace_back(points.size(),rank);
    std::sort(seeds.begin(),seeds.end());
    using Signature=std::vector<unsigned>;
    std::map<Signature,std::vector<unsigned>> classes;
    for(unsigned v=1;v<size;++v) {
        Signature signature{ranks[v]};unsigned seed_count=0;
        for(const auto& [count,rank]:seeds) {
            if(seed_count+count>spanning_seed_cap_v1) break;
            const auto offset=signature.size();signature.resize(offset+q+1);
            for(unsigned s:by_rank.at(rank)) ++signature[offset+ranks[v^s]];
            seed_count+=count;
        }
        classes[std::move(signature)].push_back(v);
    }
    std::vector<std::pair<unsigned,Signature>> order;
    for(const auto& [signature,points]:classes) order.emplace_back(points.size(),signature);
    std::sort(order.begin(),order.end());
    Basis span{};unsigned dimension=0;
    std::vector<unsigned> points,colors;
    for(unsigned i=0;i<order.size() && dimension<q;++i) {
        const auto& part=classes.at(order[i].second);
        Basis trial=span;unsigned added=0;
        for(unsigned x:part) added+=insert(trial,x);
        if(!added) continue;
        if(points.size()+part.size()>cap) return std::nullopt;
        span=trial;dimension+=added;
        for(unsigned x:part) {points.push_back(x);colors.push_back(4+i);}
    }
    if(dimension!=q) throw std::logic_error("Invariant primal set does not span");
    bliss::Graph graph;
    std::vector<unsigned> primal;
    for(auto color:colors) primal.push_back(graph.add_vertex(color));
    std::map<unsigned,unsigned> dual;
    for(unsigned i=0;i<points.size();++i) for(unsigned j=i;j<points.size();++j) {
        const unsigned f=contraction(words[points[i]]&words[points[j]],labels);
        if(!dual.contains(f)) dual.emplace(f,graph.add_vertex(0));
        const unsigned vertex=graph.add_vertex(i==j?1:2);
        graph.add_edge(vertex,primal[i]);
        if(j!=i) graph.add_edge(vertex,primal[j]);
        graph.add_edge(vertex,dual.at(f));
    }
    Basis dual_span{};unsigned dual_dimension=0;
    for(const auto& [f,vertex]:dual) {
        dual_dimension+=insert(dual_span,f);
        for(unsigned i=0;i<points.size();++i)
            if(std::popcount(f&points[i])&1U) graph.add_edge(vertex,primal[i]);
    }
    if(dual_dimension!=q) throw std::logic_error("Contractions do not span dual");
    graph.set_splitting_heuristic(bliss::Graph::shs_fsm);
    bliss::Stats statistics;
    const auto* labeling=graph.canonical_form(statistics,nullptr,nullptr);
    if(!labeling) throw std::runtime_error("No canonical spanning-graph labeling");
    std::vector<unsigned> indices(points.size());std::iota(indices.begin(),indices.end(),0U);
    std::sort(indices.begin(),indices.end(),[&](unsigned a,unsigned b){return labeling[primal[a]]<labeling[primal[b]];});
    Basis pivots{};std::vector<std::uint32_t> basis;
    for(unsigned i:indices) if(insert(pivots,points[i])) basis.push_back(points[i]);
    if(basis.size()!=q) throw std::logic_error("Canonical primal basis incomplete");
    utsp::DirectTensorCanonicalForm result;
    result.logical_qubits=q;result.new_basis_in_old_coordinates=basis;
    result.canonical_key_words=utsp::interleaved_tensor_words_from_labels(labels,basis);
    result.canonical_key=result.canonical_key_words.front();
    if(metrics) {metrics->primal=points.size();metrics->vertices=graph.get_nof_vertices();}
    return result;
}
}
