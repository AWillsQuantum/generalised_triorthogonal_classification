// Emit one physical matrix for every catalog row whose minimum is already proved 30.
#define main catalog_support_verification_cli
#include "../alternating_catalog10/verify_support.cpp"
#undef main

using U32 = std::uint32_t;
using U16 = std::uint16_t;
using Points = std::array<U16,30>;
using Rows = std::array<U32,10>;

Points catalog_points(const Lookup& lookup, const cubic::Coeff& form, const std::array<Word,14>& correction) {
    Bits bits{};
    auto accumulate = [&](unsigned pos, Word byte) {
        const auto& term=lookup.eval[pos][byte&255];
        for (unsigned j=0; j<16; ++j) bits[j]^=term[j];
    };
    for (unsigned i=0; i<106; ++i) accumulate(i,correction[i/8]>>(8*(i%8)));
    for (unsigned i=0; i<15; ++i) accumulate(106+i,form[i/8]>>(8*(i%8)));
    Points result{};
    unsigned count=0;
    for (unsigned block=0; block<16; ++block)
        for (auto x=bits[block]; x; x&=x-1) {
            if (count==30) throw std::runtime_error("Catalog support exceeds thirty");
            result[count++]=64*block+std::countr_zero(x);
        }
    if (count!=30) throw std::runtime_error("Catalog support below thirty");
    return result;
}

Rows matrix(const Points& points) {
    Rows rows{};
    for(unsigned j=0; j<30; ++j) {
        if (points[j]>=1024 || (j && points[j]<=points[j-1])) throw std::runtime_error("Invalid point list");
        for(unsigned i=0; i<10; ++i) rows[i] |= U32((points[j]>>i)&1)<<j;
    }
    // Verify rank eleven before the final input. Full rank then follows as well.
    std::array<U32,29> pivots{};
    auto insert = [&](U32 v) {
        v &= (U32(1)<<29)-1;
        while (v) {
            unsigned bit=std::countr_zero(v);
            if (!pivots[bit]) { pivots[bit]=v; return true; }
            v^=pivots[bit];
        }
        return false;
    };
    for (auto x:rows) if (!insert(x)) throw std::runtime_error("Dependent logical rows");
    if (!insert((U32(1)<<30)-1)) throw std::runtime_error("Unit check dependent");
    return rows;
}

template<typename T> void write_binary(std::ofstream& stream, const T& value) {
    stream.write(reinterpret_cast<const char*>(&value), sizeof(value));
    if (!stream) throw std::runtime_error("Failed output write");
}

int main(int argc,char** argv) {
    try {
        if(argc!=14 || std::endian::native!=std::endian::little)
            throw std::runtime_error("Expected four file/header pairs, bounds, overrides, count, output.");
        Reader forms(argv[1],std::stoull(argv[2]),0,16), corrections(argv[3],std::stoull(argv[4]),0,112);
        Reader dims(argv[5],std::stoull(argv[6]),0,1), hashes(argv[7],std::stoull(argv[8]),0,8);
        Reader low(argv[9],0,0,1), high(argv[10],0,0,1);
        std::ifstream overrides(argv[11],std::ios::binary);
        std::ofstream out(argv[13],std::ios::binary);
        if(!overrides || !out) throw std::runtime_error("Cannot open outputs or overrides");
        U32 next=0,prev=0;
        bool seen=false;
        auto advance=[&]() {
            overrides.read(reinterpret_cast<char*>(&next),sizeof(next));
            if (!overrides) {
                if (!overrides.eof() || overrides.gcount()) throw std::runtime_error("Truncated override index");
                return false;
            }
            if (seen && next<=prev) throw std::runtime_error("Unsorted override index");
            prev=next; seen=true;
            return true;
        };
        bool have=advance();
        static const Lookup lookup;
        unsigned direct=0,changed=0;
        unsigned count=std::stoul(argv[12]);
        for (U32 i=0; i<count; ++i) {
            cubic::Coeff form; std::array<Word,14> correction; Word hash;
            unsigned char q,lo,hi;
            forms.get(form); corrections.get(correction); dims.get(q); hashes.get(hash); low.get(lo); high.get(hi);
            if (!(q==10 && lo==30 && hi==30)) {
                if (have && next==i) throw std::runtime_error("Unexpected override on a nonselected row");
                continue;
            }
            bool supplied=have && next==i;
            Points points;
            if (supplied) {
                overrides.read(reinterpret_cast<char*>(points.data()),sizeof(points));
                if (!overrides) throw std::runtime_error("Truncated override points");
                have=advance();
            } else points=catalog_points(lookup,form,correction);
            auto rows=matrix(points);
            std::array<Word,10> logical{};
            std::copy(rows.begin(),rows.end(),logical.begin());
            auto actual=cubic::from_rows(logical);
            if (actual!=form && (!supplied || bcf10::inv::hash(actual[0],actual[1])!=hash))
                throw std::runtime_error("Wrong physical output class");
            if (cubic::dimension(actual)!=10) throw std::runtime_error("Tensor has a nonzero radical");
            write_binary(out,i); write_binary(out,hash); write_binary(out,rows);
            supplied ? ++changed : ++direct;
        }
        if (have) throw std::runtime_error("Trailing override");
        out.close();
        if (!out) throw std::runtime_error("Final write failed");
        std::cout << direct << ' ' << changed << '\n';
    } catch (const std::exception& error) { std::cerr<<error.what()<<'\n'; return 1; }
}
