#include "tensor_graph_wide.hpp"
#include <chrono>
#include <iostream>
#include <random>
#include <sys/resource.h>
#include <vector>
int main(int argc,char** argv) {
 try {
    unsigned q=argc>1?std::stoul(argv[1]):11;
    std::vector<utsp::Mask> labels(q);
    unsigned column=0;
    auto gate=[&](std::vector<unsigned> indices) {
        for(unsigned mask=1;mask<(1U<<indices.size());++mask) {
            for(unsigned j=0;j<indices.size();++j)
                if((mask>>j)&1)labels[indices[j]]|=utsp::Mask(1)<<column;
            ++column;
        }
    };
    for(unsigned i=0;i+3<=q;i+=3)gate({i,i+1,i+2});
    if(q%3==1)gate({q-1});
    if(q%3==2)gate({q-2,q-1});
    if(!utsp::tensor_radical_basis(labels).empty())throw std::runtime_error("Test tensor degenerate");
    const auto start=std::chrono::steady_clock::now();
    auto key=tensor_graph_canonical(labels).canonical_key_words;
    auto first=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
    struct rusage usage{};getrusage(RUSAGE_SELF,&usage);
    std::cerr<<"q="<<q<<" first_seconds="<<first<<" maxrss="<<usage.ru_maxrss<<'\n';
    std::mt19937_64 rng(5306);
    for(unsigned j=0;j<40*q;++j) {
        auto a=rng()%q,b=rng()%q;if(a!=b)labels[a]^=labels[b];
    }
    auto altered=tensor_graph_canonical(labels).canonical_key_words;
    auto elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
    getrusage(RUSAGE_SELF,&usage);
    if(key!=altered)throw std::runtime_error("GL invariance failed");
    std::cout<<"{\"status\":\"PASS\",\"q\":"<<q<<",\"tensor_columns\":"<<column<<",\"first_seconds\":"<<first
             <<",\"total_seconds\":"<<elapsed<<",\"maxrss_bytes_macos\":"<<usage.ru_maxrss<<",\"key\":[";
    for(unsigned i=0;i<key.size();++i)std::cout<<(i?",":"")<<key[i];
    std::cout<<"]}\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
