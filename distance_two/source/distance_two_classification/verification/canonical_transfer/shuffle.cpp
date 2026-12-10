#include <cstddef>
#include <cstdint>
#include <limits>
namespace {
std::uint64_t transpose(std::uint64_t x) {
    std::uint64_t t=(x^(x>>7))&UINT64_C(0x00aa00aa00aa00aa); x^=t^(t<<7);
    t=(x^(x>>14))&UINT64_C(0x0000cccc0000cccc); x^=t^(t<<14);
    t=(x^(x>>28))&UINT64_C(0x00000000f0f0f0f0); x^=t^(t<<28);
    return x;
}
}
extern "C" int shuffle72(const unsigned char* in, unsigned char* out,
                         std::size_t n, int bits, int inverse) {
    if (!in || !out || n>std::numeric_limits<std::size_t>::max()/576 ||
        (bits!=0 && bits!=1) || (inverse!=0 && inverse!=1)) return 1;
    if (!bits) {
        for(std::size_t b=0;b<72;++b)
            for(std::size_t i=0;i<n;++i)
                if(inverse) out[72*i+b]=in[b*n+i]; else out[b*n+i]=in[72*i+b];
        return 0;
    }
    const std::size_t groups=(n+7)/8;
    for(std::size_t b=0;b<72;++b) for(std::size_t g=0;g<groups;++g) {
        std::uint64_t x=0;
        for(unsigned j=0;j<8;++j) {
            if(inverse) x|=std::uint64_t(in[(8*b+j)*groups+g])<<(8*j);
            else if(8*g+j<n) x|=std::uint64_t(in[72*(8*g+j)+b])<<(8*j);
        }
        x=transpose(x);
        for(unsigned j=0;j<8;++j) {
            const unsigned char value=static_cast<unsigned char>(x>>(8*j));
            if(!inverse) out[(8*b+j)*groups+g]=value;
            else if(8*g+j<n) out[72*(8*g+j)+b]=value;
            else if(value) return 2; // Exact canonical zero padding.
        }
    }
    return 0;
}
