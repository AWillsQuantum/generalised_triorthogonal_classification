#include "utsp/native_core.hpp"
#include "utsp/tensor_canonical.hpp"
#include "../tensor_graph_prefix.hpp"
#include "../tensor_line_graph_prefix.hpp"
#include <iostream>
#include <stdexcept>
#include <vector>

int main(int argc, char** argv) {
    try {
        if (argc < 3) throw std::runtime_error("Usage: tensor-worker-q13 k logical_rows...");
        const unsigned q=std::stoul(argv[1]);
        if (q<1 || q>13 || argc!=static_cast<int>(q)+2)
            throw std::runtime_error("Tensor worker requires 1..13 independent logical rows");
        std::vector<utsp::Mask> labels;
        for (int i=2;i<argc;++i) labels.push_back(std::stoull(argv[i]));
        if (utsp::gf2_rank(labels)!=q) throw std::runtime_error("Dependent logical rows");
        auto complement=utsp::tensor_radical_basis(labels);
        std::vector<utsp::Mask> intrinsic;
        for (unsigned i=0;i<q;++i) {
            auto extended=complement;
            extended.push_back(utsp::Mask(1)<<i);
            if (utsp::gf2_rank(complement)==utsp::gf2_rank(extended)) continue;
            complement=extended;
            intrinsic.push_back(labels[i]);
        }
        if (intrinsic.empty()) throw std::runtime_error("Clifford-trivial tensor is not a candidate");
        const auto canonical=tensor_line_graph_canonical(intrinsic);
        const char* scheme="line-product-graph-v2-lookup";
        std::cout<<"{\"intrinsic_k\":"<<intrinsic.size()
                 <<",\"canonicalization\":\""<<scheme<<"\",\"output_words\":[";
        for (unsigned i=0;i<canonical.canonical_key_words.size();++i)
            std::cout<<(i?",":"")<<canonical.canonical_key_words[i];
        std::cout<<"],\"canonical_basis_labels\":[";
        for (unsigned i=0;i<canonical.new_basis_in_old_coordinates.size();++i)
            std::cout<<(i?",":"")<<utsp::linear_combination(canonical.new_basis_in_old_coordinates[i],intrinsic);
        std::cout<<"]}\n";
    } catch (const std::exception& error) {
        std::cerr<<error.what()<<'\n';return 1;
    }
}
