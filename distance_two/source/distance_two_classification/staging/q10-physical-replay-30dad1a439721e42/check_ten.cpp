// Independent replay from stored row masks. Compute cubic moments in lexicographic order.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include "invariant.h"

template<class T> T read(std::istream& stream) {
    T value{};
    stream.read(reinterpret_cast<char*>(&value),sizeof(value));
    if(!stream) throw std::runtime_error("Short read");
    return value;
}

int main(int argc,char** argv) {
    try {
        if (argc!=5 || std::endian::native!=std::endian::little)
            throw std::runtime_error("Specify witness file, row offset, count, catalog size");
        using U32=std::uint32_t;
        using U64=std::uint64_t;
        std::ifstream stream(argv[1],std::ios::binary);
        unsigned long long count=std::stoull(argv[3]);
        stream.seekg(52ULL*std::stoull(argv[2]));
        U32 prev=0, catalog_size=std::stoul(argv[4]);
        for (unsigned long long j=0;j<count;++j) {
            U32 idx=read<U32>(stream);U64 key=read<U64>(stream);
            auto rows=read<std::array<U32,10>>(stream);
            if(idx>=catalog_size || (j && idx<=prev)) throw std::runtime_error("Bad key order");
            prev=idx;
            std::array<unsigned,30> columns{};
            for(unsigned pos=0;pos<30;++pos) for(unsigned k=0;k<10;++k)
                columns[pos]|=((rows[k]>>pos)&1U)<<k;
            std::sort(columns.begin(), columns.end());
            if(std::adjacent_find(columns.begin(),columns.end())!=columns.end())
                throw std::runtime_error("Repeated full column");
            // Build all pair evaluations from the point set, independently of physical row operations.
            std::array<U32,10> evaluation{};
            for (unsigned pos=0;pos<30;++pos) {
                for (auto x=columns[pos];x;x&=x-1)
                    evaluation[std::countr_zero(x)] |= U32(1)<<pos;
            }
            std::array<U32,30> pivots{};
            auto insert=[&](U32 x) {
                while (x) {
                    unsigned bit=std::bit_width(x)-1;
                    if(!pivots[bit]) {pivots[bit]=x;return true;}
                    x^=pivots[bit];
                }
                return false;
            };
            for(auto row:rows)
                if ((row>>30) || !insert(row&((1U<<29)-1))) throw std::runtime_error("Row rank or mask");
            if (!insert((1U<<29)-1)) throw std::runtime_error("Last-cut rank");
            std::array<U64,2> words{};
            unsigned t=0;
            for(unsigned a=0;a<10;++a) for(unsigned b=a;b<10;++b) {
                auto pair=evaluation[a]&evaluation[b];
                if(std::popcount(pair)&1U) throw std::runtime_error("Check moment");
                if(a==b) continue;
                for(unsigned c=b+1;c<10;++c,++t)
                    words[t/64]|=U64(std::popcount(pair&evaluation[c])&1U)<<(t%64);
            }
            if(t!=120 || bcf10::inv::hash(words[0],words[1])!=key)
                throw std::runtime_error("Physical output invariant mismatch");
        }
        std::cout<<count<<'\n';
    } catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
