#include <utsp/tensor_canonical.hpp>
#include <cstdint>
#include <iostream>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

// Independent coefficient -> parity-column realization, only q<=6.  A term
// supported on S is the XOR of all nonempty subsets of S as physical columns.
// Its positive degree <=3 moments are one exactly on S.
int main() {
    try {
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream in(line); unsigned q; std::uint64_t bits, extra;
            if(!(in>>q>>bits) || q<1 || q>6 || (in>>extra)) throw std::invalid_argument("q<=6 and one word required");
            std::set<unsigned> columns; unsigned index=0;
            auto term=[&](unsigned support) {
                if((bits>>index++)&1) for(unsigned v=support;v;v=(v-1)&support) {
                    if(columns.contains(v)) columns.erase(v); else columns.insert(v);
                }
            };
            for(unsigned c=0;c<q;++c) {
                term(1U<<c);
                for(unsigned a=0;a<c;++a) term((1U<<a)|(1U<<c));
                for(unsigned a=0;a<c;++a) for(unsigned b=a+1;b<c;++b) term((1U<<a)|(1U<<b)|(1U<<c));
            }
            if(bits>>index || columns.size()>63) throw std::invalid_argument("Invalid coefficient word");
            std::vector<std::uint64_t> rows(q); unsigned column=0;
            for(auto value:columns) { for(unsigned j=0;j<q;++j) if(value>>j&1) rows[j]|=std::uint64_t(1)<<column; ++column; }
            auto answer=utsp::canonicalize_cubic_tensor_from_labels(rows);
            std::cout<<'[';
            for(unsigned j=0;j<answer.canonical_key_words.size();++j) std::cout<<(j?",":"")<<answer.canonical_key_words[j];
            std::cout<<"]\n";
        }
    } catch(const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
}
