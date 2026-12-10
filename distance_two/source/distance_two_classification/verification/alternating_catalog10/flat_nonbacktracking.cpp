#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <random>
#include <stdexcept>
#include <vector>

using Point=std::uint16_t;
using Word=std::uint64_t;
using Support=std::array<Point,32>;
using Flat=std::array<Point,16>;

std::vector<unsigned> monomials(unsigned d) {
    std::vector<unsigned> result;
    auto choose=[&](auto&& self,unsigned start,unsigned count,unsigned mask)->void {
        if (!count) {result.push_back(mask);return;}
        for(unsigned i=start;i+count<=10;++i) self(self,i+1,count-1,mask^(1U<<i));
    };
    choose(choose,0,d,0);
    return result;
}

Support recover(const std::array<Word,16>& packed) {
    static const auto masks=[] {
        std::vector<unsigned> ret;
        for(auto mask:monomials(3))ret.push_back(1023^mask);
        for(unsigned d=0;d<=6;++d) for(auto mask:monomials(d)) ret.push_back(mask);
        return ret;
    }();
    std::array<unsigned char,1024> a{};
    for(unsigned i=0;i<masks.size();++i) {
        unsigned bit=(i<120)?i:i+8;
        a[masks[i]]=unsigned((packed[bit/64]>>(bit%64))&1U);
    }
    for(unsigned d=1;d<1024;d*=2)
        for(unsigned i=0;i<1024;i+=2*d) for(unsigned j=0;j<d;++j) a[i+d+j]^=a[i+j];
    Support s{};unsigned n=0;
    for(unsigned i=0;i<1024;++i) if(a[i]) {if(n==32)throw std::runtime_error("support too large");s[n++]=i;}
    if(n!=32)throw std::runtime_error("support size");
    return s;
}

struct Move {bool found=false;Flat flat{};};

// Any 4-flat containing nine points has a 3-dimensional affine half with at least five.
// Those five points span that half, which therefore has an affine basis among the input points.
Move find_move(const Support& s,bool neutral,std::mt19937_64& rng,const Flat* previous=nullptr) {
    std::array<unsigned char,1024> has{};
    for(auto x:s)has[x]=1;
    Move plateau;unsigned observed=0;
    for(unsigned a=0;a<29;++a) for(unsigned b=a+1;b<30;++b) for(unsigned c=b+1;c<31;++c) {
        unsigned p=s[a]^s[b]^s[c];
        for(unsigned d=c+1;d<32;++d) {
            if(s[d]==p)continue;
            unsigned t=s[d]^s[a];
            const std::array<unsigned,8> base{s[a],s[b],s[c],p,s[d],s[b]^t,s[c]^t,p^t};
            unsigned v=4+has[p]+has[base[5]]+has[base[6]]+has[base[7]];
            if(v<5)continue;
            for(auto x:s) {
                if(std::find(base.begin(),base.end(),x)!=base.end())continue;
                unsigned shift=x^s[a],total=v;
                for(auto u:base) total+=has[u^shift];
                if(total<8 || (total==8 && !neutral))continue;
                if(total>9)throw std::runtime_error("unexpected improvement below thirty");

                Flat f{};
                for(unsigned j=0;j<8;++j){f[j]=base[j];f[j+8]=base[j]^shift;}
                std::sort(f.begin(),f.end());
                if(total==9)return {true,f};
                if(previous && f==*previous)continue;
                if(++observed==0 || rng()%observed)continue;
                plateau={true,f};
            }
        }
    }
    return plateau;
}

std::vector<Point> flip(const Support& old,const Flat& f) {
    std::vector<Point> a(old.begin(),old.end()),next;
    std::sort(a.begin(),a.end());
    std::set_symmetric_difference(a.begin(),a.end(),f.begin(),f.end(),std::back_inserter(next));
    return next;
}

int main(int argc,char** argv) {
    if ((argc!=4 && argc!=5) || std::endian::native!=std::endian::little)return 2;
    std::ifstream in(argv[1],std::ios::binary);std::ofstream out(argv[2]);
    const unsigned steps=std::stoul(argv[3]);Word index;
    while(in.read(reinterpret_cast<char*>(&index),8)) {
        std::array<Word,16> packed{};in.read(reinterpret_cast<char*>(packed.data()),128);
        if(!in)return 3;
        Support s=recover(packed);std::mt19937_64 rng(index^0x96de4f02^(argc==5 ? std::stoull(argv[4]) : 0));
        std::vector<Flat> history;
        for(unsigned round=0;round<=steps;++round) {
            auto move=find_move(s,round<steps,rng,history.empty() ? nullptr : &history.back());
            if(!move.found)break;
            auto next=flip(s,move.flat);history.push_back(move.flat);
            if(next.size()==30){
                out<<index<<' '<<history.size();for(auto& f:history)for(auto x:f)out<<' '<<x;
                out<<'\n';break;
            }
            if(next.size()!=32) return 4;
            std::copy(next.begin(),next.end(),s.begin());
        }
    }
    if(!in.eof() || in.gcount())return 5;
    out.close();return out?0:6;
}
