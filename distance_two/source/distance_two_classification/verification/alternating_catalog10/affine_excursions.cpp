#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <random>
#include <set>
#include <stdexcept>
#include <vector>

using Point = unsigned;
using Word = std::uint64_t;
using Flat = std::array<Point,16>;
using Support = std::vector<Point>;

Support initial_support(const std::array<Word,16>& word) {
    std::array<unsigned char,1024> truth{};
    unsigned offset = 0;
    auto append = [&](unsigned degree, bool complement) {
        auto choose = [&](auto&& self, unsigned start, unsigned left, unsigned mask) -> void {
            if (!left) {
                truth[complement ? 1023^mask : mask] = (word[offset/64] >> (offset%64)) & 1;
                ++offset;
                return;
            }
            for (unsigned j=start; j+left<=10; ++j) self(self,j+1,left-1,mask^(1U<<j));
        };
        choose(choose,0,degree,0);
    };
    append(3,true);
    offset=128;
    for (unsigned degree=0; degree<=6; ++degree) append(degree,false);
    for (unsigned b=1; b<1024; b*=2)
        for (unsigned x=0; x<1024; ++x) if (x&b) truth[x]^=truth[x^b];
    Support s;
    for (unsigned x=0; x<truth.size(); ++x) if (truth[x]) s.push_back(x);
    if (s.size()!=32) throw std::runtime_error("catalog support length");
    return s;
}

// Seven points of a four-flat contain a full affine two-plane: the 21 pair
// differences take only 15 nonzero values. In the quotient by that two-plane
// the four-flat is the union of its base coset and three cosets A,B,A+B.
template<class Visitor>
bool visit_flats(const Support& points, unsigned size, Visitor&& visit) {
    std::array<unsigned char,1024> has{};
    for (auto x:points) has[x]=1;
    for (unsigned i=0; i<points.size(); ++i) for (unsigned j=i+1; j<points.size(); ++j)
        for (unsigned k=j+1; k<points.size(); ++k) {
            unsigned x=points[i], u=x^points[j], v=x^points[k], fourth=x^u^v;
            if (fourth<=points[k] || !has[fourth]) continue;
            auto quotient = [u,v](unsigned y){return std::min({y,y^u,y^v,y^u^v});};
            std::array<unsigned char,1024> count{};
            std::vector<unsigned> occ;
            for (auto p:points) {
                unsigned z=quotient(p^x);
                if (!count[z]++ && z) occ.push_back(z);
            }
            auto emit = [&](unsigned a,unsigned b,unsigned weight) {
                if (weight<7) return false;
                Flat f{};
                unsigned n=0;
                for (auto shift:{0U,a,b,a^b}) for (auto base:{0U,u,v,u^v}) f[n++]=x^shift^base;
                std::sort(f.begin(),f.end());
                return visit(f,weight);
            };
            for (unsigned a:occ) {
                for (unsigned b:occ) {
                    if (a>=b) continue;
                    unsigned c=a^b;
                    if (count[c] && c<b) continue;
                    if (emit(a,b,4+count[a]+count[b]+count[c])) return true;
                }
                if (count[a]<3) continue;
                for (unsigned b=1; b<size; ++b) {
                    if (b!=quotient(b) || b>=(a^b) || count[b] || count[a^b]) continue;
                    if (emit(a,b,4+count[a])) return true;
                }
            }
        }
    return false;
}

Support flip(const Support& s, const Flat& f) {
    Support next;
    std::set_symmetric_difference(s.begin(),s.end(),f.begin(),f.end(),std::back_inserter(next));
    return next;
}

bool search(const Support& initial, unsigned rounds, std::mt19937_64& rng, std::vector<Flat>& path) {
    Support cur=initial;
    for (unsigned step=0; step<rounds; ++step) {
        Flat win{}, level{}, jump{};
        unsigned nlevel=0,njump=0;
        bool found=visit_flats(cur,1024,[&](const Flat& f,unsigned overlap) {
            unsigned weight=cur.size()+16-2*overlap;
            if (weight<30) throw std::runtime_error("contradicts certified lower bound");
            if (weight==30) {win=f;return true;}
            if (weight>34 || (!path.empty() && f==path.back())) return false;
            if (weight==32) {
                if (rng()%++nlevel==0) level=f;
            } else if (weight==34 && rng()%++njump==0) jump=f;
            return false;
        });
        if (found) {path.push_back(win);return true;}
        if (!nlevel && !njump) return false;
        bool excursion=njump && (!nlevel || (cur.size()==32 && rng()%3==0));
        path.push_back(excursion?jump:level);
        cur=flip(cur,path.back());
    }
    return false;
}

void control() {
    std::mt19937_64 rng(267);
    for (unsigned dim:{5,6}) {
        unsigned size=1U<<dim;
        std::set<Flat> all;
        for (unsigned a=1;a<size;++a) for (unsigned b=a+1;b<size;++b)
        for (unsigned c=b+1;c<size;++c) for (unsigned d=c+1;d<size;++d) {
            Flat linear{};
            for (unsigned mask=0;mask<16;++mask)
                linear[mask]=((mask&1)?a:0)^((mask&2)?b:0)^((mask&4)?c:0)^((mask&8)?d:0);
            std::sort(linear.begin(),linear.end());
            if (std::adjacent_find(linear.begin(),linear.end())!=linear.end()) continue;
            if (all.count(linear)) continue;
            for (unsigned x=0;x<size;++x) {
                Flat f=linear;
                for(auto& y:f)y^=x;
                std::sort(f.begin(),f.end());all.insert(f);
            }
        }
        for(unsigned trial=0;trial<16;++trial) {
            Support s;
            for(unsigned x=0;x<size;++x) if(rng()%9<(2+trial%6)) s.push_back(x);
            std::set<Flat> expected,actual;
            for(const auto& f:all) {
                unsigned hits=0;
                for(auto x:f)hits+=std::binary_search(s.begin(),s.end(),x);
                if(hits>=7)expected.insert(f);
            }
            visit_flats(s,size,[&](const Flat& f,unsigned hits) {
                unsigned check=0;
                for(auto x:f)check+=std::binary_search(s.begin(),s.end(),x);
                if(check!=hits)throw std::runtime_error("incorrect overlap");
                actual.insert(f);return false;
            });
            if(actual!=expected)throw std::runtime_error("inexact affine enumeration");
        }
        std::cout<<dim<<' '<<all.size()<<'\n';
    }
}

int main(int argc,char**argv) {
    if(argc==2 && std::string(argv[1])=="--control") {control();return 0;}
    bool supports=argc==6 && std::string(argv[5])=="--supports";
    if((argc!=5 && !supports) || std::endian::native!=std::endian::little) return 2;
    std::ifstream src(argv[1],std::ios::binary);
    std::ofstream out(argv[2]);
    unsigned rounds=std::stoul(argv[3]);Word salt=std::stoull(argv[4]),index;
    while(src.read(reinterpret_cast<char*>(&index),sizeof(index))) {
        std::array<Word,16> packed{};
        if(!src.read(reinterpret_cast<char*>(packed.data()),sizeof(packed)))return 3;
        auto s=initial_support(packed);
        std::mt19937_64 rng(salt^(index*0x9e3779b97f4a7c15ULL));
        std::vector<Flat> path;
        if(!search(s,rounds,rng,path))continue;
        out<<index;
        if(supports) {
            for(const auto& f:path)s=flip(s,f);
            if(s.size()!=30)return 6;
            for(auto x:s)out<<' '<<x;
        } else {
            out<<' '<<path.size();
            for(const auto& f:path)for(auto x:f)out<<' '<<x;
        }
        out<<'\n';
    }
    out.close();return src.eof() && !src.gcount() && out ? 0 : 4;
}
