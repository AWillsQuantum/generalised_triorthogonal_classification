#include "../../baseline/length30_31/tensor_spanning_graph.hpp"
#include "../../baseline/length30_31/tensor_line_graph.hpp"
#include <iostream>

// T = x_0 sum x_(2i+1)x_(2i+2), represented by seven-column CCZ blocks.
std::vector<utsp::Mask> star(unsigned blocks,bool isolated_T=false) {
    std::vector<utsp::Mask> rows(1+2*blocks+isolated_T);
    unsigned column=0;
    for(unsigned block=0;block<blocks;++block)
        for(unsigned mask=1;mask<8;++mask,++column) {
            if(mask&1) rows[0]|=utsp::Mask(1)<<column;
            if(mask&2) rows[2*block+1]|=utsp::Mask(1)<<column;
            if(mask&4) rows[2*block+2]|=utsp::Mask(1)<<column;
        }
    if(isolated_T) rows.back()=utsp::Mask(1)<<column;
    return rows;
}

int main() {
    try {
        auto large=star(6,true); // q14, 43 physical columns, nonalternating.
        if(utsp::gf2_rank(large)!=14 || !utsp::tensor_radical_basis(large).empty())
            throw std::runtime_error("Adversarial q14 fixture is degenerate");
        if(d2_spanning_v1::canonical(large)) throw std::runtime_error("Expected fixed-cap q14 fallback decision");
        auto changed=large;
        for(unsigned i=0;i<140;++i) changed[i%14]^=changed[(i+1)%14];
        if(d2_spanning_v1::canonical(changed)) throw std::runtime_error("Fallback decision changed under GL");
        auto small=star(3); // q7: an explicit small fallback exercises the line path.
        if(d2_spanning_v1::canonical(small,nullptr,64)) throw std::runtime_error("Expected small forced-cap fallback");
        const auto first=tensor_line_graph_canonical(small);
        for(unsigned i=0;i<70;++i) small[i%7]^=small[(i+1)%7];
        if(d2_spanning_v1::canonical(small,nullptr,64)) throw std::runtime_error("Small fallback decision changed");
        const auto second=tensor_line_graph_canonical(small);
        if(first.canonical_key_words!=second.canonical_key_words) throw std::runtime_error("Fallback line keys differ");
        std::cout<<"{\"status\":\"PASS\",\"q14_fixed_cap_failure_invariant\":true,\"q7_line_fallback_keys_equal\":true,\"q14_full_graph_constructed\":false}\n";
    }catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
