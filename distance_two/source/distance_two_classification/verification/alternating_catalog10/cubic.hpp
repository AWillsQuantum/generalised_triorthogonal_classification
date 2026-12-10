#pragma once
#include <array>
#include <bit>
#include <cstdint>
#include <stdexcept>
#include "invariant.h"

namespace cubic {
using Word=std::uint64_t;
using Coeff=std::array<Word,2>;

inline Coeff from_rows(const std::array<Word,10>& rows) {
    Coeff result{};
    unsigned index=0;
    for(unsigned i=0;i<10;++i) {
        for(unsigned j=i;j<10;++j) {
            if(std::popcount(rows[i]&rows[j])%2) throw std::invalid_argument("nonalternating physical tensor");
            if(i==j) continue;
            for(unsigned k=j+1;k<10;++k,++index)
                result[index/64]|=Word(std::popcount(rows[i]&rows[j]&rows[k])%2)<<(index%64);
        }
    }
    return result;
}

inline unsigned dimension(Coeff coeffs) {
    std::array<Word,10> slices{};
    unsigned pair[10][10]{};
    unsigned p=0;
    for(unsigned i=0;i<10;++i) for(unsigned j=i+1;j<10;++j) pair[i][j]=p++;
    unsigned term=0;
    for(unsigned i=0;i<10;++i) for(unsigned j=i+1;j<10;++j) for(unsigned k=j+1;k<10;++k,++term) {
        if(!(coeffs[term/64]>>(term%64)&1U)) continue;
        slices[i]|=Word(1)<<pair[j][k];slices[j]|=Word(1)<<pair[i][k];slices[k]|=Word(1)<<pair[i][j];
    }
    Word pivots[45]{};unsigned rank=0;
    for(Word x:slices) while(x) {
        auto j=std::countr_zero(x);
        if(pivots[j]) x^=pivots[j];
        else {pivots[j]=x;++rank;break;}
    }
    return rank;
}
}
