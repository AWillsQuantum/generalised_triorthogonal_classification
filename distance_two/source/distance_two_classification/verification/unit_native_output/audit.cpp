// Independent fixed-record and physical tensor replay; no normalizer imports.
#include <array>
#include <bit>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <set>
#include <stdexcept>
#include <vector>
using U=std::uint64_t;using W=unsigned __int128;
static void need(bool b,const char*s){if(!b)throw std::runtime_error(s);}
static U read(const unsigned char*p,unsigned n){U x=0;while(n--)x=(x<<8)|*p++;return x;}
template<class T>static unsigned rank(const std::vector<T>&rows){std::array<T,128>b{};unsigned r=0;for(T x:rows)while(x){unsigned p=0;for(T y=x;y>>=1;)++p;if(!b[p]){b[p]=x;++r;break;}x^=b[p];}return r;}
int main(int argc,char**argv){try{
 need(argc==3,"audit physical-u32be normalized-fixed");std::ifstream in(argv[1],std::ios::binary),out(argv[2],std::ios::binary);need(bool(in)&&bool(out),"missing input");
 std::array<unsigned char,64>h{};out.read(reinterpret_cast<char*>(h.data()),h.size());need(out.gcount()==64,"short header");const std::array<unsigned char,8>magic{'D','2','U','N','O','1','1',0};need(std::equal(magic.begin(),magic.end(),h.begin()),"magic");
 const unsigned n=read(h.data()+8,4),k=read(h.data()+12,4);const U first=read(h.data()+16,8),count=read(h.data()+24,8);
 need(n>=8&&n<=30&&n%2==0&&k>=1&&k<=11&&k<n/2,"scope");need(read(h.data()+32,4)==1&&read(h.data()+36,4)==80,"version");for(unsigned j=40;j<64;++j)need(!h[j],"header padding");
 const U bytes=std::filesystem::file_size(argv[1]),size=4*k;need(bytes%size==0&&first<=bytes/size&&count<=bytes/size-first,"input interval");need(std::filesystem::file_size(argv[2])==64+80*count,"output size");in.seekg(first*size);need(bool(in),"seek");
 U zero=0,radical=0,bounded=0,unsupported=0;std::array<U,12>hist{};const U unit=(U(1)<<n)-1;
 for(U index=first;index<first+count;++index){
  std::array<unsigned char,80>r{};out.read(reinterpret_cast<char*>(r.data()),80);need(out.gcount()==80,"short output");need(read(r.data(),8)==index,"index");unsigned status=r[8],q=r[9];need(status<=2&&q<=k,"status/rank");need(read(r.data()+18,2)==0,"reserved");for(unsigned j=74;j<80;++j)need(!r[j],"record padding");
  unsigned initial=read(r.data()+10,2),points=read(r.data()+12,2),colors=read(r.data()+14,2),rounds=read(r.data()+16,2);need(initial<(1U<<k)&&points<(1U<<k)&&colors<(1U<<k)&&rounds<=3,"selection bounds");
  std::vector<U>logical(k);for(auto&v:logical){std::array<unsigned char,4>b{};in.read(reinterpret_cast<char*>(b.data()),4);need(in.gcount()==4,"short physical row");v=read(b.data(),4);need(v&&v<=unit,"physical mask");}
  auto full=logical;full.push_back(unit);need(rank(full)==k+1,"physical rank");for(U a:full)for(U b:full)need(!(std::popcount(a&b)&1),"physical isotropy");std::set<U>labels;for(unsigned j=0;j<n;++j){U label=0;for(unsigned i=0;i<k;++i)label|=((logical[i]>>j)&1)<<i;need(labels.insert(label).second,"physical projectivity");}
  std::vector<W>slices;for(U row:logical){W slice=0;unsigned bit=0;for(unsigned i=0;i<k;++i)for(unsigned j=i;j<k;++j,++bit)slice|=W(std::popcount(row&logical[i]&logical[j])&1)<<bit;slices.push_back(slice);}need(rank(slices)==q,"intrinsic rank");++hist[q];
  std::array<U,4>key{};for(unsigned j=0;j<4;++j)key[j]=read(r.data()+20+8*j,8);std::vector<U>basis(k);for(unsigned j=0;j<11;++j){U b=read(r.data()+52+2*j,2);if(j<k)basis[j]=b;else need(!b,"basis padding");}
  if(status==0){need(q<k&&!(initial|points|colors|rounds),"degenerate status");for(auto x:key)need(!x,"degenerate key");for(auto x:basis)need(!x,"degenerate basis");if(q)++radical;else++zero;continue;}
  need(q==k&&initial>=k&&points>=k&&colors>0,"nondegenerate selection");
  if(status==2){need(points>1024,"unsupported bound");for(auto x:key)need(!x,"unsupported key");for(auto x:basis)need(!x,"unsupported basis");++unsupported;continue;}
  need(points<=1024,"supported bound");for(auto b:basis)need(b>0&&b<(U(1)<<k),"basis masks");need(rank(basis)==k,"basis rank");std::vector<U>image;for(U b:basis){U v=0;for(unsigned j=0;j<k;++j)if((b>>j)&1)v^=logical[j];image.push_back(v);}
  std::array<U,4>expected{};unsigned bit=0;auto add=[&](U x){expected[bit/64]|=U(std::popcount(x)&1)<<(bit%64);++bit;};for(unsigned c=0;c<k;++c){add(image[c]);for(unsigned a=0;a<c;++a)add(image[a]&image[c]);for(unsigned a=0;a<c;++a)for(unsigned b=a+1;b<c;++b)add(image[a]&image[b]&image[c]);}need(key==expected,"exact canonical tensor/padding");++bounded;
 }
 need(!out.bad()&&!in.bad(),"I/O error");std::cout<<"{\"schema\":\"d2-unit-native-normalization-replay-v1\",\"status\":\"PASS\",\"n\":"<<n<<",\"k\":"<<k<<",\"first\":"<<first<<",\"count\":"<<count<<",\"zero\":"<<zero<<",\"intrinsic_less_than_physical\":"<<radical<<",\"bounded\":"<<bounded<<",\"unsupported\":"<<unsupported<<",\"intrinsic_counts\":{";bool comma=false;for(unsigned q=0;q<=k;++q)if(hist[q]){if(comma)std::cout<<',';comma=true;std::cout<<'"'<<q<<"\":"<<hist[q];}std::cout<<"}}\n";
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
