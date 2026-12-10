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
            require(n>=8 && n<=32 && r>=1 && k>=1 && k<=14 && k+r<=n/2,"domain");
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
            unsigned width;
            require(bool(std::cin>>width) && width>=k+1 && width<=k+r,"width range");
            std::vector<unsigned> order(n), live(n);
            std::vector<Word> arranged(k+r),execution(k+r);
            Word prefix=0,suffix=(Word(1)<<n)-1;
            for (unsigned j=0;j<n;++j) {
                unsigned col;
                require(bool(std::cin>>col) && col>=1 && col<=n,"column order");
                --col; order[j]=col;Word bit=Word(1)<<col;
                require(!(prefix&bit),"duplicate ordered column");prefix|=bit;
                std::vector<Word> a,b;
                for(unsigned i=0;i<k+r;++i){
                    a.push_back(rows[i]&prefix);
                    arranged[i]|=((rows[i]>>col)&1)<<j;
                    if(i>=k) b.push_back(rows[i]&suffix);
                }
                live[j]=rank(a,n)+rank(b,n)-r;
                suffix^=bit;
            }
            require(*std::max_element(live.begin(),live.end())==width,"achieved width");
            for(unsigned j=0;j<n;++j) {
                unsigned v;require(bool(std::cin>>v) && v==live[j],"rank schedule");
            }
            for(auto& x:execution) require(bool(std::cin>>x) && x && !(x>>n),"execution mask");
            require(rank(execution,n)==k+r,"execution rank");
            std::vector<Word> flag=arranged;
            flag.insert(flag.end(),execution.begin(),execution.end());
            require(rank(flag,n)==k+r,"changed full space");
            std::vector<Word> sub(arranged.begin()+k,arranged.end());
            sub.insert(sub.end(),execution.begin()+k,execution.end());
            require(rank(sub,n)==r,"changed check space");
            for(unsigned j=0;j<n;++j) {
                unsigned count=0;
                for(unsigned i=0;i<k+r;++i) {
                    auto v=execution[i];
                    count+=(std::countr_zero(v)<=j && (i<k || j<std::bit_width(v)));
                }
                require(count==live[j],"literal execution peak");
            }
            ++records;
        }
        require(std::cin.eof(),"unexpected input");
        std::cout<<records<<"\n";
    } catch (const std::exception& e) {
        std::cerr<<e.what()<<"\n"; return 1;
    }
}
