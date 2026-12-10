// Compute contraction spectra with explicit symplectic pivot removal.
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <stdexcept>

using Matrix=std::array<unsigned,9>;
unsigned symplectic_rank(Matrix a) {
    unsigned available=511, dimension=0;
    while (available) {
        unsigned i=std::countr_zero(available);
        available &= ~(1U<<i);
        unsigned row=a[i]&available;
        if (!row) continue;
        unsigned j=std::countr_zero(row);
        available &= ~(1U<<j);
        for (unsigned left=available;left;left&=left-1) {
            unsigned k=std::countr_zero(left);
            unsigned v=a[k];
            if (v & (1U<<i)) a[k]^=a[j];
            if (v & (1U<<j)) a[k]^=a[i];
        }
        dimension+=2;
    }
    return dimension;
}

int main() {
    try {
        std::array<std::array<unsigned,5>,3> target{};
        for (auto &s:target) for(auto &v:s) if(!(std::cin>>v)) throw std::runtime_error("target");
        std::uint64_t count=0, id=0;
        while (std::cin>>id) {
            if (id!=count++) throw std::runtime_error("index");
            std::array<unsigned,9> physical{};
            for (auto &v:physical) if (!(std::cin>>v)) throw std::runtime_error("row");
            std::array<Matrix,9> contractions{};
            for(unsigned a=0;a<9;++a) for(unsigned b=0;b<9;++b) for(unsigned c=0;c<9;++c)
                contractions[a][b]|=(std::popcount(physical[a]&physical[b]&physical[c])%2U)<<c;
            std::array<Matrix,10> partial{};
            std::array<unsigned,5> seen{};
            unsigned mask=7;
            // Ordinary binary order; prefix blocks reuse the value at their least set bit.
            for (unsigned word=1;word<512 && mask;++word) {
                unsigned level=std::countr_zero(word);
                const unsigned rest=word&(word-1);
                const Matrix &lower=partial[rest ? std::countr_zero(rest) : 9U];
                Matrix &m=partial[level];
                for(unsigned j=0;j<9;++j) m[j]=lower[j]^contractions[level][j];
                const unsigned r=symplectic_rank(m)/2;
                ++seen[r];
                for(unsigned t=0;t<3;++t) if(seen[r]>target[t][r]) mask &= ~(1U<<t);
            }
            if(mask) std::cout<<id<<' '<<mask<<'\n';
        }
        if(!std::cin.eof()) throw std::runtime_error("input");
        std::cout<<"complete "<<count<<'\n';
    } catch(const std::exception &e) { std::cerr<<e.what()<<'\n'; return 1; }
}
