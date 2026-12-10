#include "cubic.hpp"
#include <algorithm>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
using cubic::Word;
using Bits=std::array<Word,16>;
using Moments=std::array<Word,3>;

struct Lookup {
    std::array<std::array<Bits,256>,121> eval{};
    std::array<Moments,1024> moments{};
    void add_eval(unsigned offset,unsigned index,unsigned monomial) {
        auto& result=eval[offset+index/8][1U<<(index%8)];
        for(unsigned p=0;p<1024;++p) if((p&monomial)==monomial) result[p/64]|=Word(1)<<(p%64);
    }
    void add_moment(unsigned index,unsigned monomial) {
        for(unsigned p=0;p<1024;++p) if((p&monomial)==monomial) moments[p][index/64]|=Word(1)<<(index%64);
    }
    static void choose(std::vector<unsigned>& order,unsigned degree,unsigned start,unsigned mask) {
        if(!degree) {order.push_back(mask);return;}
        for(unsigned j=start;j+degree<=10;++j) choose(order,degree-1,j+1,mask|(1U<<j));
    }
    Lookup() {
        std::vector<unsigned> correction,triples;
        for(unsigned i=0;i<=6;++i) choose(correction,i,0,0);
        choose(triples,3,0,0);
        if(correction.size()!=848 || triples.size()!=120) throw std::runtime_error("ANF order");
        for(unsigned i=0;i<848;++i) add_eval(0,i,correction[i]);
        for(unsigned i=0;i<120;++i) add_eval(106,i,1023^triples[i]);
        for(unsigned i=0;i<176;++i) add_moment(i,correction[i]);
        for(auto& bytes:eval) for(unsigned b=1;b<256;++b) if(!std::has_single_bit(b)) {
            auto first=1U<<std::countr_zero(b);
            for(unsigned j=0;j<16;++j) bytes[b][j]=bytes[first][j]^bytes[b^first][j];
        }
    }
    unsigned check(cubic::Coeff coeffs,const std::array<Word,14>& correction) const {
        if(coeffs[1]>>56 || correction[13]>>16) throw std::runtime_error("nonzero padding");
        Bits value{};
        auto add=[&](unsigned pos,unsigned b) {const auto& t=eval[pos][b];for(unsigned j=0;j<16;++j)value[j]^=t[j];};
        for(unsigned i=0;i<106;++i) add(i,correction[i/8]>>(8*(i%8))&255U);
        for(unsigned i=0;i<15;++i) add(106+i,coeffs[i/8]>>(8*(i%8))&255U);
        unsigned n=0;Moments observed{};
        for(unsigned block=0;block<16;++block) for(Word x=value[block];x;x&=x-1) {
            ++n;auto& pt=moments[64*block+std::countr_zero(x)];
            for(unsigned w=0;w<3;++w) observed[w]^=pt[w];
        }
        // Constant/linear/quadratic moments occupy the low 56 bit positions.
        Moments expected{coeffs[0]<<56,(coeffs[0]>>8)|(coeffs[1]<<56),coeffs[1]>>8};
        if(observed!=expected || n>32 || n%2 || n<8) throw std::runtime_error("support moment or weight");
        return n;
    }
};

struct Reader {
    std::ifstream file;
    Reader(const char* path,std::uint64_t header,std::uint64_t start,unsigned bytes):file(path,std::ios::binary) {
        file.seekg(header+start*bytes);if(!file) throw std::runtime_error("input not readable");
    }
    template<class T> void get(T& x) {file.read(reinterpret_cast<char*>(&x),sizeof(T));if(!file) throw std::runtime_error("short input");}
};

int main(int argc,char** argv) {
    try {
        if(argc!=13 || std::endian::native!=std::endian::little) throw std::runtime_error("expected four file/header pairs, start, count, output, hash-check");
        auto start=std::stoull(argv[9]),count=std::stoull(argv[10]);
        Reader forms(argv[1],std::stoull(argv[2]),start,16), corrections(argv[3],std::stoull(argv[4]),start,112);
        Reader dims(argv[5],std::stoull(argv[6]),start,1),hashes(argv[7],std::stoull(argv[8]),start,8);
        std::ofstream out(argv[11],std::ios::binary);if(!out) throw std::runtime_error("output");
        bool check_hash=std::stoi(argv[12])!=0;
        static const Lookup lookup;
        for(std::uint64_t i=0;i<count;++i) {
            cubic::Coeff coeffs; std::array<Word,14> correction; unsigned char dim; Word hash;
            forms.get(coeffs);corrections.get(correction);dims.get(dim);hashes.get(hash);
            unsigned n=lookup.check(coeffs,correction);
            if(cubic::dimension(coeffs)!=dim) throw std::runtime_error("intrinsic dimension");
            if(check_hash && bcf10::inv::hash(coeffs[0],coeffs[1])!=hash) throw std::runtime_error("catalog invariant");
            out.put(static_cast<char>(n));
        }
        out.close();if(!out) throw std::runtime_error("failed output");
    } catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
