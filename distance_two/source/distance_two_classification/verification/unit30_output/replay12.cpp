// Independent physical and explicit-basis verifier. No classification headers.
// Input per line: index bounded, 12 physical rows, 12 quotient masks,
// then (only if bounded) 12 canonical masks and 5 packed tensor words.
#include <array>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using U=uint64_t;
using W=unsigned __int128;
template<class T> unsigned rank(std::vector<T> rows) {
  std::array<T,128> p{}; unsigned out=0;
  for(T x:rows) while(x) {
    unsigned b=0; T y=x; while(!(y&1)){++b;y>>=1;}
    if(!p[b]) {p[b]=x;++out;break;} x^=p[b];
  }
  return out;
}
void require(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
unsigned parity(U x){return __builtin_popcountll(x)&1;}
U combine(const std::vector<U>& rows,U x){U v=0;for(unsigned i=0;i<rows.size();++i)if((x>>i)&1)v^=rows[i];return v;}
unsigned intrinsic(const std::vector<U>& rows){
  std::vector<W> slices;
  for(U v:rows){W s=0;unsigned bit=0;for(unsigned a=0;a<12;++a)for(unsigned b=a;b<12;++b,++bit)s|=W(parity(v&rows[a]&rows[b]))<<bit;slices.push_back(s);}
  return rank(slices);
}
std::array<U,5> words(const std::vector<U>& rows){
  std::array<U,5> out{};unsigned bit=0;
  auto put=[&](unsigned a,unsigned b,unsigned c){out[bit/64]|=U(parity(rows[a]&rows[b]&rows[c]))<<(bit%64);++bit;};
  for(unsigned c=0;c<12;++c){put(c,c,c);for(unsigned a=0;a<c;++a)put(a,a,c);for(unsigned a=0;a<c;++a)for(unsigned b=a+1;b<c;++b)put(a,b,c);}
  require(bit==298,"coefficient count");return out;
}
int main(){
  U count=0,bounded_count=0;std::string line;
  try {
    while(std::getline(std::cin,line)){
      std::istringstream in(line);U index,bounded;require(bool(in>>index>>bounded),"header");require(bounded<=1,"bounded flag");
      std::vector<U> physical(12),qb(12),basis(12),quotient,canonical;
      for(U& x:physical)require(bool(in>>x)&&x<(U(1)<<30),"physical mask");
      for(U& x:qb)require(bool(in>>x)&&x>0&&x<(U(1)<<12),"quotient mask");
      const U unit=(U(1)<<30)-1;auto full=physical;full.push_back(unit);require(rank(full)==13,"physical rank");
      for(U v:physical){require(!parity(v),"odd row");for(U w:physical)require(!parity(v&w),"nonorthogonal rows");}
      std::array<bool,4096> columns{};
      for(unsigned j=0;j<30;++j){unsigned s=0;for(unsigned i=0;i<12;++i)s|=((physical[i]>>j)&1)<<i;require(!columns[s],"duplicate column");columns[s]=true;}
      require(intrinsic(physical)==12,"intrinsic rank");require(rank(qb)==12,"quotient rank");
      for(U x:qb)quotient.push_back(combine(physical,x));
      if(bounded){
        for(U& x:basis)require(bool(in>>x)&&x>0&&x<(U(1)<<12),"canonical mask");require(rank(basis)==12,"canonical rank");
        std::array<U,5> expected{};for(U& x:expected)require(bool(in>>x),"coefficient words");
        for(U x:basis)canonical.push_back(combine(quotient,x));require(words(canonical)==expected,"tensor replay");++bounded_count;
      }
      std::string extra;require(!(in>>extra),"trailing data");++count;
    }
    require(!std::cin.bad(),"input read failure");
    std::cout<<count<<' '<<bounded_count<<'\n';
  } catch(const std::exception& e){std::cerr<<"record "<<count<<": "<<e.what()<<'\n';return 1;}
}
