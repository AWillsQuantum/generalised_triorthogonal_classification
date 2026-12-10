#include "cubic.hpp"
#include <array>
#include <bit>
#include <fstream>
#include <iostream>
#include <random>
#include <stdexcept>
#include <unordered_map>

using U32=std::uint32_t;
using U64=std::uint64_t;
constexpr U32 unit=(U32(1)<<30)-1;

// Draw in the orthogonal complement of the unit check and previously selected
// rows, uniformly over its free coordinates. Reject vectors already in their span.
std::array<cubic::Word,10> sample_rows(std::mt19937_64& rng) {
    std::array<U32,11> pivots{unit};
    std::array<unsigned,11> axes{29};
    U32 fixed=1U<<29;
    std::array<cubic::Word,10> rows{};
    for(unsigned k=0;k<10;++k) {
        U32 candidate,extra;
        do {
            candidate=static_cast<U32>(rng()) & unit & ~fixed;
            for(unsigned j=0;j<=k;++j)
                candidate|=U32(std::popcount(candidate&pivots[j])&1)<<axes[j];
            extra=candidate;
            for(unsigned j=0;j<=k;++j) if(extra>>axes[j]&1)extra^=pivots[j];
        } while(!extra);
        unsigned axis=std::bit_width(extra)-1;
        for(unsigned j=0;j<=k;++j) if(pivots[j]>>axis&1)pivots[j]^=extra;
        axes[k+1]=axis;pivots[k+1]=extra;fixed|=1U<<axis;rows[k]=candidate;
    }
    return rows;
}

bool projective(const std::array<cubic::Word,10>& rows) {
    std::array<bool,1024> seen{};
    for(unsigned j=0;j<30;++j) {
        unsigned x=0;
        for(unsigned k=0;k<10;++k)x|=((rows[k]>>j)&1)<<k;
        if(seen[x])return false;
        seen[x]=true;
    }
    return true;
}

int main(int argc,char**argv) {
    if(argc!=5 || std::endian::native!=std::endian::little) return 2;
    std::ifstream targets(argv[1],std::ios::binary);
    std::ofstream output(argv[2]);
    std::unordered_map<U64,U32> missing;
    U64 key;
    while(targets.read(reinterpret_cast<char*>(&key),8)) {
        U32 idx;
        if(!targets.read(reinterpret_cast<char*>(&idx),4) || !missing.emplace(key,idx).second)return 3;
    }
    if(!targets.eof() || targets.gcount() || missing.empty())return 4;
    std::mt19937_64 rng(std::stoull(argv[3]));
    unsigned long long count=std::stoull(argv[4]), projected=0, radical_free=0, hits=0;
    for(unsigned long long t=0;t<count;++t) {
        auto rows=sample_rows(rng);
        if(!projective(rows)) continue;
        ++projected;
        auto coeffs=cubic::from_rows(rows);
        if(cubic::dimension(coeffs)!=10)continue;
        ++radical_free;
        auto hash=bcf10::inv::hash(coeffs[0],coeffs[1]);
        auto it=missing.find(hash);
        if(it==missing.end())continue;
        output<<it->second<<' '<<hash;
        for(auto v:rows)output<<' '<<v;
        output<<'\n';
        missing.erase(it);++hits;
    }
    output.close();
    if(!output)return 5;
    std::cout<<count<<' '<<projected<<' '<<radical_free<<' '<<hits<<'\n';
}
