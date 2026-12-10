#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <set>
#include <stdexcept>
#include <vector>

using Word = std::uint64_t;
using Long = unsigned __int128;

template<class T> unsigned rank(const std::vector<T>& rows, unsigned width) {
    std::array<T,128> pivots{};
    unsigned count=0;
    for (T x:rows) {
        for (unsigned i=0;x && i<width;++i) {
            if (!(x&(T(1)<<i))) continue;
            if (pivots[i]) x^=pivots[i];
            else { pivots[i]=x; ++count; break; }
        }
    }
    return count;
}

void require(bool condition,const char* reason) {
    if (!condition) throw std::runtime_error(reason);
}

int main() {
    try {
        unsigned n,k,r,d,coefficient,q;
        std::uint64_t records=0;
        while (std::cin>>n>>k>>r>>d>>coefficient>>q) {
            require(n>=32 && n<=33 && r>=2 && k>=1 && k<=14 && k+r<=n/2,"domain");
            std::vector<Word> rows(k+r);
            for (auto& x:rows) require(bool(std::cin>>x) && x && !(x>>n),"physical mask");
            require(rank(rows,n)==k+r,"rank");
            for (unsigned h=k;h<rows.size();++h)
                for (unsigned i=0;i<rows.size();++i)
                    for (unsigned j=0;j<=i;++j)
                        require(!(std::popcount(rows[h]&rows[i]&rows[j])%2),"mixed moment");
            std::set<unsigned> full;
            std::vector<unsigned> syndromes;
            for (unsigned j=0;j<n;++j) {
                unsigned x=0;
                for (unsigned i=0;i<rows.size();++i) x|=unsigned(rows[i]>>j&1)<<i;
                require(full.insert(x).second && (x>>k),"projectivity or zero syndrome");
                syndromes.push_back(x>>k);
            }
            unsigned pairs=0;
            for (unsigned i=0;i<n;++i)
                for (unsigned j=0;j<i;++j) pairs+=syndromes[i]==syndromes[j];
            require(d==2 && pairs && pairs==coefficient,"distance or coefficient");
            std::vector<Long> contractions(k);
            unsigned bit=0;
            for (unsigned i=0;i<k;++i) for (unsigned j=0;j<=i;++j,++bit)
                for (unsigned l=0;l<k;++l)
                    contractions[l]|=Long(std::popcount(rows[i]&rows[j]&rows[l])%2)<<bit;
            require(q && rank(contractions,bit)==q,"intrinsic tensor dimension");
            ++records;
        }
        require(std::cin.eof(),"unexpected input");
        std::cout<<records<<"\n";
    } catch (const std::exception& e) {
        std::cerr<<e.what()<<"\n"; return 1;
    }
}
