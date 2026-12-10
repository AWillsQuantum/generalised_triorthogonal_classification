#include "utsp/native_core.hpp"
#include "utsp/tensor_canonical.hpp"
#include "tensor_graph_legacy.hpp"
#include "tensor_line_graph.hpp"
#include "tensor_spanning_graph.hpp"
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

extern "C" unsigned long long d2_bliss_max_certificate_words();
static_assert(sizeof(unsigned)==4 && sizeof(std::size_t)==8 && sizeof(utsp::Mask)==8);

// Separate direct replay: parity products in the returned physical basis,
// rather than calling the serializer that created the canonical key.
std::vector<utsp::Mask> replay(std::span<const utsp::Mask> physical) {
    const auto q=physical.size();
    const auto bits=q+q*(q-1)/2+q*(q-1)*(q-2)/6;
    std::vector<utsp::Mask> words((bits+63)/64);unsigned position=0;
    auto append=[&](utsp::Mask row) {words[position/64]|=utsp::Mask(std::popcount(row)&1U)<<(position%64);++position;};
    for(unsigned c=0;c<q;++c) {
        append(physical[c]);
        for(unsigned a=0;a<c;++a) append(physical[a]&physical[c]);
        for(unsigned a=0;a<c;++a) for(unsigned b=a+1;b<c;++b) append(physical[a]&physical[b]&physical[c]);
    }
    if(position!=bits) throw std::logic_error("Replay coefficient count mismatch");
    return words;
}

int main(int argc,char** argv) {
    try {
        bool witness=argc>1 && std::string(argv[1])=="--witness";
        const int first=witness?2:1;
        if(argc<first+2) throw std::runtime_error("Usage: tensor-worker-length31 [--witness] k logical_rows...");
        const unsigned q=std::stoul(argv[first]);
        if(q<1 || q>14 || argc!=static_cast<int>(q)+first+1)
            throw std::runtime_error("Tensor worker requires 1..14 independent logical rows");
        std::vector<utsp::Mask> labels;
        for(int i=first+1;i<argc;++i) labels.push_back(std::stoull(argv[i]));
        if(utsp::gf2_rank(labels)!=q) throw std::runtime_error("Dependent logical rows");
        auto span=utsp::tensor_radical_basis(labels);
        std::vector<utsp::Mask> intrinsic;
        std::vector<unsigned> original_indices;
        for(unsigned i=0;i<q;++i) {
            auto extended=span;extended.push_back(utsp::Mask(1)<<i);
            if(utsp::gf2_rank(span)==utsp::gf2_rank(extended)) continue;
            span=std::move(extended);intrinsic.push_back(labels[i]);original_indices.push_back(i);
        }
        if(intrinsic.empty()) throw std::runtime_error("Clifford-trivial tensor is not a candidate");
        utsp::DirectTensorCanonicalForm canonical;
        const unsigned k=intrinsic.size();
        const char* scheme;
        const char* branch;
        SpanningGraphMetrics metrics;
        if(k<=6) {canonical=utsp::canonicalize_cubic_tensor_from_labels(intrinsic);scheme="lexicographic";branch="legacy-lexicographic";}
        else if(k<=11) {canonical=tensor_graph_canonical(intrinsic);scheme="pairing-product-graph-v1";branch="legacy-pairing";}
        else if(k<=13) {canonical=tensor_line_graph_canonical(intrinsic);scheme="line-product-graph-v2";branch="legacy-line";}
        else {
            scheme="invariant-spanning-or-line-graph-v1";
            const auto small=d2_spanning_v1::canonical(intrinsic,&metrics);
            if(small) {canonical=*small;branch="invariant-spanning";}
            else {canonical=tensor_line_graph_canonical(intrinsic);branch="checked-line-fallback";}
        }
        const auto& basis=canonical.new_basis_in_old_coordinates;
        if(basis.size()!=k) throw std::logic_error("Canonicalizer did not return a full quotient basis");
        std::vector<utsp::Mask> physical,logical_basis;
        for(auto b:basis) {
            if(b>>k) throw std::logic_error("Returned basis exceeds intrinsic coordinates");
            physical.push_back(utsp::linear_combination(b,intrinsic));
            utsp::Mask lifted=0;
            for(unsigned j=0;j<k;++j) if((b>>j)&1U) lifted|=utsp::Mask(1)<<original_indices[j];
            logical_basis.push_back(lifted);
        }
        if(utsp::gf2_rank(physical)!=k || replay(physical)!=canonical.canonical_key_words)
            throw std::logic_error("Canonical tensor failed explicit physical-basis replay");
        // Referencing this symbol requires the guarded library at link time.
        const auto checked_peak=d2_bliss_max_certificate_words();
        std::cout<<"{\"intrinsic_k\":"<<k<<",\"canonicalization\":\""<<scheme<<"\",\"output_words\":[";
        for(unsigned i=0;i<canonical.canonical_key_words.size();++i)
            std::cout<<(i?",":"")<<canonical.canonical_key_words[i];
        std::cout<<"]";
        if(witness) {
            std::cout<<",\"witness\":{\"branch\":\""<<branch<<"\",\"basis_in_logical_rows\":[";
            for(unsigned i=0;i<logical_basis.size();++i) std::cout<<(i?",":"")<<logical_basis[i];
            std::cout<<"],\"primal_vertices\":"<<metrics.primal<<",\"graph_vertices\":"<<metrics.vertices
                     <<",\"replay_verified\":true,\"checked_bliss_max_certificate_words\":"<<checked_peak<<"}";
        }
        std::cout<<"}\n";
    }catch(const std::exception& error) {std::cerr<<error.what()<<'\n';return 1;}
}
