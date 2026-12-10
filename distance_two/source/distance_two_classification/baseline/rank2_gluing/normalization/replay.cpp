// Independent rank2 physical/quotient/normal-basis replay, no producer headers.
// Fixed little-endian records: idx,k,q,bounded,H[2],L[12],QB[12],NB[12],words[5].
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
using U=uint64_t;using W=unsigned __int128;
void need(bool b,const char* why){if(!b)throw std::runtime_error(why);}
template<class T,size_t N>unsigned rank(const std::array<T,N>&rows,unsigned count=N){
 std::array<T,128>p{};unsigned r=0;for(unsigned i=0;i<count;++i){T x=rows[i];while(x){unsigned b=0;for(T y=x;y>>1;y>>=1)++b;if(p[b])x^=p[b];else{p[b]=x;++r;break;}}}return r;
}
unsigned parity(U x){return __builtin_parityll(x);}
U combine(const std::array<U,12>&L,U x){U out=0;for(unsigned i=0;i<12;++i)if(x>>i&1)out^=L[i];return out;}
unsigned intrinsic(const std::array<U,12>&L,unsigned k){
 std::array<W,12>C{};for(unsigned i=0;i<k;++i){unsigned b=0;for(unsigned a=0;a<k;++a)for(unsigned j=a;j<k;++j,++b)C[i]|=W(parity(L[i]&L[a]&L[j]))<<b;}return rank(C,k);
}
int main(){U count=0,idx=0;std::array<U,47>x{};try{
 uint16_t endian=1;need(*reinterpret_cast<uint8_t*>(&endian)==1,"little endian");
 while(std::cin.read(reinterpret_cast<char*>(x.data()),sizeof(x))){idx=x[0];unsigned k=x[1],q=x[2],bounded=x[3];need(k>=4&&k<=12&&q>0&&q<=k&&bounded<=1,"dimensions");
  std::array<U,14>R{};std::array<U,12>L{},QB{},NB{},Q{},C{};
  need(x[4]<(1U<<30)&&x[5]<(1U<<30)&&x[4]&&x[5]&&x[4]!=x[5],"check masks");
  for(unsigned i=0;i<12;++i){L[i]=x[6+i];QB[i]=x[18+i];NB[i]=x[30+i];need(L[i]<(1U<<30),"physical mask");if(i>=k)need(!L[i],"physical padding");if(i<q){need(QB[i]>0&&QB[i]<(1U<<k),"quotient mask");if(bounded)need(NB[i]>0&&NB[i]<(1U<<q),"normal mask");else need(!NB[i],"unbounded normal mask");}else need(!QB[i]&&!NB[i],"basis padding");R[i]=L[i];}
  R[k]=x[4];R[k+1]=x[5];need(rank(R,k+2)==k+2,"full rank");
  unsigned syndromes=0;std::array<unsigned,30>columns{};
  for(unsigned j=0;j<30;++j){unsigned s=((x[4]>>j)&1)|(((x[5]>>j)&1)<<1);need(s,"full support");syndromes|=1<<s;for(unsigned i=0;i<k+2;++i)columns[j]|=((R[i]>>j)&1)<<i;for(unsigned i=0;i<j;++i)need(columns[i]!=columns[j],"projectivity");}need(syndromes==14,"three fibres");
  for(unsigned i=0;i<k;++i)need(!parity(L[i]),"odd logical row");
  for(unsigned h=k;h<k+2;++h)for(unsigned i=0;i<k+2;++i)for(unsigned j=i;j<k+2;++j)need(!parity(R[h]&R[i]&R[j]),"mixed moment");
  bool nonalternating=false;for(unsigned i=0;i<k;++i)for(unsigned j=i+1;j<k;++j)nonalternating|=parity(L[i]&L[j]);need(nonalternating,"alternating outside scope");need(intrinsic(L,k)==q,"physical intrinsic rank");need(rank(QB,q)==q,"quotient basis rank");for(unsigned i=0;i<q;++i)Q[i]=combine(L,QB[i]);need(intrinsic(Q,q)==q,"quotient complement");
  if(bounded){need(rank(NB,q)==q,"normal basis rank");for(unsigned i=0;i<q;++i)C[i]=combine(Q,NB[i]);std::array<U,5>words{};unsigned bit=0;auto put=[&](unsigned a,unsigned b,unsigned c){words[bit/64]|=U(parity(C[a]&C[b]&C[c]))<<(bit%64);++bit;};for(unsigned c=0;c<q;++c){put(c,c,c);for(unsigned a=0;a<c;++a)put(a,a,c);for(unsigned a=0;a<c;++a)for(unsigned b=a+1;b<c;++b)put(a,b,c);}for(unsigned i=0;i<5;++i)need(words[i]==x[42+i],"normal tensor replay");}
  else for(unsigned i=42;i<47;++i)need(!x[i],"unbounded word padding");++count;
 }
 need(std::cin.eof()&&std::cin.gcount()==0,"truncated record");std::cout<<count<<'\n';
 }catch(const std::exception&e){std::cerr<<"index "<<idx<<": "<<e.what()<<'\n';return 1;}}
