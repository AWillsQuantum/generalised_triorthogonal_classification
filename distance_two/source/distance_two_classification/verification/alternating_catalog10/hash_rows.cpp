#include "cubic.hpp"
#include <fstream>
#include <iostream>
#include <string>

int main(int argc,char** argv) {
    if (argc!=5 || std::endian::native!=std::endian::little) return 2;
    std::ifstream rows(argv[1],std::ios::binary);
    std::ofstream hashes(argv[2],std::ios::binary);
    const auto start=std::stoull(argv[3]), count=std::stoull(argv[4]);
    rows.seekg(40*start);
    for (std::uint64_t i=0;i<count;++i) {
        std::array<std::uint32_t,10> packed;
        rows.read(reinterpret_cast<char*>(packed.data()),sizeof(packed));
        if (!rows) return 3;
        std::array<cubic::Word,10> physical;
        std::copy(packed.begin(),packed.end(),physical.begin());
        auto coeffs=cubic::from_rows(physical);
        auto hash=bcf10::inv::hash(coeffs[0],coeffs[1]);
        hashes.write(reinterpret_cast<const char*>(&hash),sizeof(hash));
    }
    hashes.close();
    return hashes ? 0 : 4;
}
