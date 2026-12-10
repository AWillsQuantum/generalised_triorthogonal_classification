// Independent upper-pivot physical/basis replay; no classification dependencies.
// Input: binary little-endian records of 30 uint64 values:
// raw index, 12 physical rows, 12 basis masks, 5 coefficient words.
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
using U=uint64_t;
using W=unsigned __int128;
void need(bool b,const char* message){if(!b)throw std::runtime_error(message);}
template<class T,size_t N> unsigned rank(std::array<T,N> a){
  std::array<T,128> pivots{};unsigned r=0;
  for(T x:a)while(x){unsigned b=0;for(T y=x;y>>1;y>>=1)++b;
    if(pivots[b])x^=pivots[b];else{pivots[b]=x;++r;break;}}
  return r;
}
unsigned parity(U x){return __builtin_parityll(x);}
int main(){
  U count=0,index=0;std::array<U,30> in{};
  try{
    const uint16_t endian=1;need(*reinterpret_cast<const uint8_t*>(&endian)==1,"little endian required");
    while(std::cin.read(reinterpret_cast<char*>(in.data()),sizeof(in))){
      index=in[0];std::array<U,13> full{};std::array<U,12> L{},B{},C{};
      for(unsigned a=0;a<12;++a){L[a]=in[a+1];B[a]=in[a+13];
        need(L[a]<(U(1)<<30),"physical mask");need(B[a]>0&&B[a]<(1<<12),"basis mask");full[a]=L[a];}
      full[12]=(U(1)<<30)-1;need(rank(full)==13,"full rank");need(rank(B)==12,"basis rank");
      for(unsigned a=0;a<12;++a)for(unsigned b=a;b<12;++b)need(!parity(L[a]&L[b]),"self orthogonality");
      std::array<unsigned,30> columns{};
      for(unsigned j=0;j<30;++j){for(unsigned a=0;a<12;++a)columns[j]|=((L[a]>>j)&1)<<a;
        for(unsigned i=0;i<j;++i)need(columns[i]!=columns[j],"projectivity");}
      std::array<W,12> contraction{};
      for(unsigned a=0;a<12;++a){unsigned bit=0;
        for(unsigned b=0;b<12;++b)for(unsigned c=b;c<12;++c,++bit)
          contraction[a]|=W(parity(L[a]&L[b]&L[c]))<<bit;}
      need(rank(contraction)==12,"intrinsic rank");
      for(unsigned a=0;a<12;++a)for(unsigned b=0;b<12;++b)if((B[a]>>b)&1)C[a]^=L[b];
      std::array<U,5> words{};unsigned bit=0;
      auto put=[&](unsigned a,unsigned b,unsigned c){words[bit/64]|=U(parity(C[a]&C[b]&C[c]))<<(bit%64);++bit;};
      for(unsigned c=0;c<12;++c){put(c,c,c);for(unsigned a=0;a<c;++a)put(a,a,c);
        for(unsigned a=0;a<c;++a)for(unsigned b=a+1;b<c;++b)put(a,b,c);}
      need(bit==298,"coefficient count");for(unsigned a=0;a<5;++a)need(words[a]==in[a+25],"explicit output basis");++count;
    }
    need(std::cin.eof()&&std::cin.gcount()==0,"truncated binary record");std::cout<<count<<'\n';
  }catch(const std::exception& e){std::cerr<<"index "<<index<<": "<<e.what()<<'\n';return 1;}
}
