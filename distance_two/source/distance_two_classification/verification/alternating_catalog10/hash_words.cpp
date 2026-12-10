#include "cubic.hpp"
#include <fstream>
#include <iostream>

int main(int argc,char** argv) {
    if (argc!=3 || std::endian::native!=std::endian::little) return 2;
    std::ifstream in(argv[1],std::ios::binary);
    std::ofstream out(argv[2],std::ios::binary);
    std::array<cubic::Word,3> words;
    unsigned triple[10][10][10]{},t=0;
    for(unsigned i=0;i<10;++i) for(unsigned j=i+1;j<10;++j) for(unsigned k=j+1;k<10;++k) triple[i][j][k]=t++;
    while(in.read(reinterpret_cast<char*>(words.data()),sizeof(words))) {
        unsigned bit=0;
        auto next=[&]() {auto p=bit++;return words[p/64]>>(p%64)&1;};
        bool alternating=true;
        cubic::Coeff coefficients{};
        for(unsigned k=0;k<10;++k) {
            if (next()) alternating=false;
            for(unsigned i=0;i<k;++i) if(next()) alternating=false;
            for(unsigned i=0;i<k;++i) for(unsigned j=i+1;j<k;++j) {
                auto p=triple[i][j][k];coefficients[p/64]|=next()<<(p%64);
            }
        }
        if(bit!=175 || (words[2]>>47)) return 3;
        if(alternating && cubic::dimension(coefficients)!=10) return 4;
        const std::array<cubic::Word,2> h{alternating,alternating ? bcf10::inv::hash(coefficients[0],coefficients[1]) : 0};
        out.write(reinterpret_cast<const char*>(h.data()),sizeof(h));
    }
    if(!in.eof() || in.gcount()) return 5;
    out.close();return out ? 0 : 6;
}
