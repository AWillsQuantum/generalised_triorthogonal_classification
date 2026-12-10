#include "../baseline/tensor_graph.hpp"
#include <array>
#include <iostream>
#include <map>
#include <random>
#include <set>
#include <string>

using Rows=std::vector<utsp::Mask>;
using Key=std::vector<std::uint64_t>;
std::mt19937_64 rng(20261209);
std::uint64_t comparisons=0, transformations=0;

Rows from_signature(unsigned q, std::uint64_t signature) {
    std::set<unsigned> columns;
    unsigned term=0;
    for(unsigned degree=1;degree<=3;++degree) {
        for(unsigned support=1;support<(1U<<q);++support) {
            if(std::popcount(support)!=degree)continue;
            if((signature>>term++)&1) {
                for(unsigned v=support;v;v=(v-1)&support) {
                    if(columns.contains(v))columns.erase(v);else columns.insert(v);
                }
            }
        }
    }
    if(columns.size()>64)throw std::runtime_error("Mask overflow");
    Rows result(q);
    unsigned j=0;
    for(auto v:columns) {
        for(unsigned i=0;i<q;++i)result[i]|=utsp::Mask((v>>i)&1)<<j;
        ++j;
    }
    return result;
}

Key checked_graph(const Rows& labels) {
    auto answer=tensor_graph_canonical(labels);
    Rows basis(answer.new_basis_in_old_coordinates.begin(),answer.new_basis_in_old_coordinates.end());
    if(basis.size()!=labels.size()||utsp::gf2_rank(basis)!=labels.size())throw std::runtime_error("Returned basis singular");
    Rows changed;
    for(auto v:basis) {
        utsp::Mask row=0;
        for(unsigned i=0;i<labels.size();++i)if((v>>i)&1)row^=labels[i];
        changed.push_back(row);
    }
    std::vector<unsigned> bits;
    for(unsigned c=0;c<labels.size();++c) {
        bits.push_back(std::popcount(changed[c])%2);
        for(unsigned a=0;a<c;++a)bits.push_back(std::popcount(changed[a]&changed[c])%2);
        for(unsigned a=0;a<c;++a)for(unsigned b=a+1;b<c;++b)
            bits.push_back(std::popcount(changed[a]&changed[b]&changed[c])%2);
    }
    Key rebuilt((bits.size()+63)/64);
    for(unsigned i=0;i<bits.size();++i)rebuilt[i/64]|=std::uint64_t(bits[i])<<(i%64);
    if(rebuilt!=answer.canonical_key_words)throw std::runtime_error("Tensor key basis replay failed");
    ++comparisons;
    return rebuilt;
}

Rows change_basis(Rows labels) {
    for(unsigned t=0;t<30*labels.size();++t) {
        auto a=rng()%labels.size(),b=rng()%labels.size();
        if(a!=b)labels[a]^=labels[b];
    }
    return labels;
}

void check_transform(const Rows& labels, unsigned count) {
    auto canonical=checked_graph(labels);
    for(unsigned i=0;i<count;++i) {
        auto changed=change_basis(labels);
        if(checked_graph(changed)!=canonical)throw std::runtime_error("Graph key split under GL change");
        // Reversing all column positions preserves the tensor independently.
        for(auto& row:changed) {
            utsp::Mask reversed=0;
            for(unsigned b=0;b<64;++b)reversed|=((row>>b)&1)<<(63-b);
            row=reversed;
        }
        if(checked_graph(changed)!=canonical)throw std::runtime_error("Column-permutation dependence");
        transformations+=2;
    }
}

int main() {
    try {
        std::uint64_t exhaustive=0;
        for(unsigned q=1;q<=4;++q) {
            std::map<Key,Key> graph_to_lex,lex_to_graph;
            unsigned terms=q+q*(q-1)/2+q*(q-1)*(q-2)/6;
            for(unsigned s=0;s<(1U<<terms);++s) {
                auto labels=from_signature(q,s);
                auto g=checked_graph(labels);
                auto l=utsp::canonicalize_cubic_tensor_from_labels(labels).canonical_key_words;
                if(graph_to_lex.contains(g)&&graph_to_lex[g]!=l)throw std::runtime_error("Collision with old exact class");
                if(lex_to_graph.contains(l)&&lex_to_graph[l]!=g)throw std::runtime_error("Split of old exact class");
                graph_to_lex[g]=l;lex_to_graph[l]=g;
                ++exhaustive;
            }
            std::cerr<<"Exhaustive q="<<q<<" classes="<<graph_to_lex.size()<<'\n';
        }
        for(unsigned q=5;q<=6;++q) {
            for(unsigned i=0;i<80;++i) {
                Rows labels(q);
                for(auto& row:labels)row=rng();
                if(i%4==0)labels[q-1]=0;
                if(i%4==1)labels[q-1]=labels[0];
                auto graph=checked_graph(labels);
                auto lex=utsp::canonicalize_cubic_tensor_from_labels(labels).canonical_key_words;
                auto altered=change_basis(labels);
                if(checked_graph(altered)!=graph)throw std::runtime_error("Higher-dimensional graph split");
                if(utsp::canonicalize_cubic_tensor_from_labels(altered).canonical_key_words!=lex)throw std::runtime_error("Exact old method disagrees");
                auto canonical=tensor_graph_canonical(labels);
                Rows in_graph_basis;
                for(auto v:canonical.new_basis_in_old_coordinates) {
                    utsp::Mask row=0;
                    for(unsigned j=0;j<q;++j)if((v>>j)&1)row^=labels[j];
                    in_graph_basis.push_back(row);
                }
                if(utsp::canonicalize_cubic_tensor_from_labels(in_graph_basis).canonical_key_words!=lex)
                    throw std::runtime_error("Graph basis changed exact class");
                check_transform(labels,2);
            }
            std::cerr<<"Random/degenerate exact q="<<q<<" complete\n";
        }
        for(unsigned q=7;q<=9;++q) {
            for(unsigned i=0;i<3;++i) {
                Rows rows(q);
                for(auto& row:rows)row=rng();
                if(i==0)rows[q-1]=0;
                check_transform(rows,2);
            }
            std::cerr<<"Multiword/degenerate q="<<q<<" complete\n";
        }
        unsigned quotient_checks=0;
        for(unsigned q=7;q<=9;++q)for(unsigned active=2;active<=6;++active) {
            Rows base(active);
            bool nondegenerate=false;
            while(!nondegenerate) {
                for(auto& row:base)row=rng()&0xffffffffULL;
                nondegenerate=true;
                for(unsigned v=1;v<(1U<<active);++v) {
                    utsp::Mask word=0;
                    for(unsigned j=0;j<active;++j)if((v>>j)&1)word^=base[j];
                    bool detected=false;
                    for(auto x:base)for(auto y:base)detected|=std::popcount(word&x&y)%2;
                    nondegenerate &= detected;
                }
            }
            auto expected=utsp::canonicalize_cubic_tensor_from_labels(base).canonical_key_words;
            Rows enlarged=base;
            for(unsigned i=active;i<q;++i)enlarged.push_back(utsp::Mask(3)<<(32+2*(i-active)));
            if(utsp::gf2_rank(enlarged)!=q)throw std::runtime_error("Degenerate embedding lacks full row rank");
            for(unsigned trial=0;trial<3;++trial) {
                auto changed=change_basis(enlarged);
                auto radical=utsp::tensor_radical_basis(changed);
                if(radical.size()!=q-active)throw std::runtime_error("Wrong tensor radical dimension");
                Rows intrinsic;
                for(unsigned i=0;i<q;++i) {
                    auto extended=radical;extended.push_back(utsp::Mask(1)<<i);
                    if(utsp::gf2_rank(extended)==utsp::gf2_rank(radical))continue;
                    radical=extended;intrinsic.push_back(changed[i]);
                }
                if(utsp::canonicalize_cubic_tensor_from_labels(intrinsic).canonical_key_words!=expected)
                    throw std::runtime_error("Intrinsic quotient extraction changed output");
                ++quotient_checks;
            }
        }
        std::cerr<<"Intrinsic quotient checks="<<quotient_checks<<'\n';
        // Same alternating cubic part but distinct repeated-index data.
        std::set<Key> adversarial;
        for(auto sig:std::array<unsigned,4>{0,1,8,64})adversarial.insert(checked_graph(from_signature(3,sig)));
        if(adversarial.size()!=4)throw std::runtime_error("Repeated-index terms were conflated");
        std::cout<<"{\"status\":\"PASS\",\"exhaustive_q1_to4_signatures\":"<<exhaustive
                 <<",\"checked_graph_keys\":"<<comparisons<<",\"basis_and_column_transformations\":"<<transformations
                 <<",\"intrinsic_quotient_checks\":"<<quotient_checks<<",\"q5_q6_random_and_degenerate_pairs\":160,\"q7_q8_q9_random_and_degenerate_pairs\":9}\n";
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
