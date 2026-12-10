#include "cubic.hpp"
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using U32 = std::uint32_t;
using U64 = std::uint64_t;
using Parent = std::array<U32, 11>;
using Child = std::array<cubic::Word, 10>;
constexpr unsigned normals = 1U << 11;

Parent read_parent(std::istream& stream) {
    std::array<unsigned char, 44> bytes;
    if (!stream.read(reinterpret_cast<char*>(bytes.data()), bytes.size()))
        throw std::runtime_error("truncated parent");
    Parent parent{};
    for (unsigned i = 0; i < parent.size(); ++i)
        for (unsigned j = 0; j < 4; ++j) parent[i] = (parent[i] << 8) | bytes[4*i+j];
    return parent;
}

std::array<bool, normals> collisions(const Parent& rows, unsigned n) {
    const U32 unit = static_cast<U32>((U64(1) << n) - 1);
    std::array<U32,32> pivots{};
    std::array<U32,12> full{};
    std::copy(rows.begin(),rows.end(),full.begin());
    full.back() = unit;
    for (auto x : full) {
        if (!x || (x & ~unit)) throw std::runtime_error("row outside domain");
        for (auto y : full)
            if (std::popcount(x & y) % 2) throw std::runtime_error("non-orthogonal parent");
        while (x) {
            unsigned i = std::countr_zero(x);
            if (!pivots[i]) { pivots[i] = x; break; }
            x ^= pivots[i];
        }
        if (!x) throw std::runtime_error("dependent parent rows");
    }
    std::array<bool,normals> forbidden{};
    std::array<unsigned,32> columns{};
    for (unsigned j=0; j<n; ++j) {
        unsigned v=0;
        for (unsigned i=0;i<11;++i) v |= ((rows[i]>>j)&1) << i;
        columns[j]=v;
        for (unsigned k=0;k<j;++k) forbidden[v ^ columns[k]]=true;
    }
    if (forbidden[0]) throw std::runtime_error("repeated parent column");
    return forbidden;
}

Child restrict_rows(const Parent& rows, unsigned normal) {
    Child child{};
    const unsigned pivot=std::countr_zero(normal);
    unsigned j=0;
    for (unsigned i=0;i<11;++i)
        if (i!=pivot) child[j++]=rows[i] ^ ((normal>>i & 1) ? rows[pivot] : 0);
    return child;
}

int main(int argc,char** argv) {
    try {
        if (argc!=8 || std::endian::native!=std::endian::little)
            throw std::runtime_error("usage: n parents-u32be start count targets-u64le-u32le hits optional-all-hashes");
        const unsigned n=std::stoul(argv[1]);
        const U64 start=std::stoull(argv[3]), count=std::stoull(argv[4]);
        if (n<24 || n>32 || n%2 || !count) throw std::runtime_error("invalid length or count");
        std::ifstream source(argv[2],std::ios::binary),targets(argv[5],std::ios::binary);
        std::ofstream hits(argv[6]);
        if (!source || !targets || !hits || !source.seekg(44*start))
            throw std::runtime_error("input or output unavailable");
        std::unordered_map<U64,U32> wanted;
        U64 key;U32 index;
        while (targets.read(reinterpret_cast<char*>(&key),8)) {
            if (!targets.read(reinterpret_cast<char*>(&index),4) || !wanted.emplace(key,index).second)
                throw std::runtime_error("malformed target");
        }
        if (!targets.eof() || targets.gcount() || wanted.empty()) throw std::runtime_error("incomplete targets");
        const bool audit=std::string(argv[7])!="-";
        std::unordered_set<U64> observed;
        U64 projective=0, full_dimension=0, resolved=0;
        for (U64 parent_id=start;parent_id<start+count;++parent_id) {
            const Parent rows=read_parent(source);
            const auto forbidden=collisions(rows,n);
            for (unsigned normal=1;normal<normals;++normal) {
                if (forbidden[normal]) continue;
                ++projective;
                const Child child=restrict_rows(rows,normal);
                const auto form=cubic::from_rows(child);
                if (cubic::dimension(form)!=10) continue;
                ++full_dimension;
                const U64 hash=bcf10::inv::hash(form[0],form[1]);
                if (audit) observed.insert(hash);
                const auto found=wanted.find(hash);
                if (found==wanted.end()) continue;
                hits<<found->second<<' '<<hash;
                for (auto r:child) hits<<' '<<r;
                hits<<'\n';
                wanted.erase(found);
                ++resolved;
            }
        }
        if (audit) {
            std::vector<U64> sorted(observed.begin(),observed.end());
            std::sort(sorted.begin(),sorted.end());
            std::ofstream file(argv[7],std::ios::binary);
            file.write(reinterpret_cast<const char*>(sorted.data()),sorted.size()*sizeof(U64));
            file.close();if (!file) throw std::runtime_error("hash output failure");
        }
        hits.close();if (!hits) throw std::runtime_error("witness output failure");
        std::cout<<count<<' '<<count*(normals-1)<<' '<<projective<<' '<<full_dimension<<' '<<resolved<<'\n';
    } catch (const std::exception& e) {
        std::cerr<<e.what()<<'\n';return 1;
    }
}
