// Exact bounded-output grouping. A key is all four uint64 tensor words;
// the representative is the least physical ordinal among equal full keys.
// Unsupported intrinsic tensors are never merged or silently discarded.
#include <algorithm>
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <queue>
#include <stdexcept>
#include <string>
#include <vector>
using U=std::uint64_t;using Key=std::array<U,4>;
struct Record{Key key{};U index=0;};
void need(bool ok,const char*s){if(!ok)throw std::runtime_error(s);}
U read(const unsigned char*p,unsigned n){U x=0;while(n--)x=(x<<8)|*p++;return x;}
void write(std::ostream&out,U x,unsigned n){for(unsigned i=n;i;--i)out.put(char(x>>(8*(i-1))));need(bool(out),"write failed");}
void write(std::ostream&out,const Record&r){for(U w:r.key)write(out,w,8);write(out,r.index,8);}
std::ofstream fresh(const char*path){need(!std::filesystem::exists(path),"fresh output required");std::ofstream out(path,std::ios::binary);need(bool(out),"output open failed");return out;}
struct Source{
 std::ifstream in;Record current{};Key previous{};bool first=true;U count=0;
 explicit Source(const char*path):in(path,std::ios::binary){need(bool(in),"source open failed");need(std::filesystem::file_size(path)%40==0,"truncated source record");}
 bool next(){std::array<unsigned char,40>b{};in.read(reinterpret_cast<char*>(b.data()),40);if(in.gcount()==0){need(in.eof()&&!in.bad(),"source read failed");return false;}need(in.gcount()==40,"short source record");for(unsigned i=0;i<4;++i)current.key[i]=read(b.data()+8*i,8);current.index=read(b.data()+32,8);need(current.key!=Key{},"zero output key");need(first||previous<current.key,"source keys not strictly increasing");previous=current.key;first=false;++count;return true;}
};
int main(int argc,char**argv){try{
 need(argc>=2,"extract INPUT BOUNDED UNSUPPORTED or merge OUTPUT INPUT...");const std::string mode=argv[1];
 if(mode=="extract"){
  need(argc==5,"extract INPUT BOUNDED UNSUPPORTED");std::ifstream in(argv[2],std::ios::binary);need(bool(in),"input open failed");std::array<unsigned char,64>h{};in.read(reinterpret_cast<char*>(h.data()),64);need(in.gcount()==64,"short header");const std::array<unsigned char,8>magic{'D','2','U','N','O','1','1',0};need(std::equal(magic.begin(),magic.end(),h.begin()),"wrong magic");unsigned n=read(h.data()+8,4),k=read(h.data()+12,4);U first=read(h.data()+16,8),count=read(h.data()+24,8);need(8<=n&&n<=30&&n%2==0&&1<=k&&k<=11&&k<n/2,"scope");need(count<=65536&&read(h.data()+32,4)==1&&read(h.data()+36,4)==80,"range/version");for(unsigned j=40;j<64;++j)need(!h[j],"header padding");need(std::filesystem::file_size(argv[2])==64+80*count,"input size");need(first<=UINT64_MAX-count,"ordinal overflow");
  auto bounded=fresh(argv[3]),unsupported=fresh(argv[4]);std::vector<Record>records;records.reserve(count);std::array<U,12>hist{};U zeros=0,radicals=0,unbounded=0;
  for(U ordinal=first;ordinal<first+count;++ordinal){std::array<unsigned char,80>r{};in.read(reinterpret_cast<char*>(r.data()),80);need(in.gcount()==80,"short record");need(read(r.data(),8)==ordinal,"wrong ordinal");unsigned status=r[8],q=r[9];need(status<=2&&q<=k,"status/rank");++hist[q];need(!read(r.data()+18,2),"reserved");for(unsigned j=74;j<80;++j)need(!r[j],"record padding");unsigned initial=read(r.data()+10,2),points=read(r.data()+12,2),colors=read(r.data()+14,2),rounds=read(r.data()+16,2);need(initial<(1U<<k)&&points<(1U<<k)&&colors<(1U<<k)&&rounds<=3,"selector bounds");
   if(status==0){need(q<k,"degenerate rank");for(unsigned j=10;j<80;++j)need(!r[j],"degenerate payload");if(q)++radicals;else++zeros;continue;}
   need(q==k&&initial>=k&&points>=k&&colors,"nondegenerate selector");
   if(status==2){need(points>1024,"unsupported predicate");for(unsigned j=20;j<80;++j)need(!r[j],"unsupported payload");write(unsupported,ordinal,8);++unbounded;continue;}
   need(points<=1024,"bounded predicate");Record rec;rec.index=ordinal;for(unsigned i=0;i<4;++i)rec.key[i]=read(r.data()+20+8*i,8);need(rec.key!=Key{},"zero key");unsigned bits=k+k*(k-1)/2+k*(k-1)*(k-2)/6,used=(bits+63)/64;for(unsigned j=used;j<4;++j)need(!rec.key[j],"key word padding");if(bits%64)need(!(rec.key[used-1]>>(bits%64)),"key bit padding");for(unsigned j=k;j<11;++j)need(!read(r.data()+52+2*j,2),"basis padding");records.push_back(rec);
  }
  std::sort(records.begin(),records.end(),[](const Record&a,const Record&b){return a.key<b.key||(a.key==b.key&&a.index<b.index);});Key previous{};bool seen=false;U unique=0;for(const auto&r:records)if(!seen||previous!=r.key){write(bounded,r);previous=r.key;seen=true;++unique;}bounded.close();unsupported.close();need(!bounded.fail()&&!unsupported.fail(),"close failed");
  std::cout<<"{\"schema\":\"d2-native-output-extraction-v1\",\"n\":"<<n<<",\"k\":"<<k<<",\"first\":"<<first<<",\"count\":"<<count<<",\"bounded_occurrences\":"<<records.size()<<",\"bounded_unique\":"<<unique<<",\"unsupported\":"<<unbounded<<",\"zero\":"<<zeros<<",\"degenerate_nonzero\":"<<radicals<<",\"intrinsic_counts\":{";bool comma=false;for(unsigned q=0;q<=k;++q)if(hist[q]){if(comma)std::cout<<',';comma=true;std::cout<<'"'<<q<<"\":"<<hist[q];}std::cout<<"}}\n";
 }else if(mode=="merge"){
  need(argc>=4&&argc<=515,"merge needs1..512 sources");auto out=fresh(argv[2]);std::vector<std::unique_ptr<Source>> sources;using Item=std::pair<Key,unsigned>;std::priority_queue<Item,std::vector<Item>,std::greater<Item>>heap;
  for(int i=3;i<argc;++i){sources.push_back(std::make_unique<Source>(argv[i]));if(sources.back()->next())heap.push({sources.back()->current.key,unsigned(sources.size()-1)});}
  U unique=0,occurrences=0;while(!heap.empty()){Record chosen;chosen.key=heap.top().first;chosen.index=UINT64_MAX;do{unsigned i=heap.top().second;heap.pop();chosen.index=std::min(chosen.index,sources[i]->current.index);need(occurrences<UINT64_MAX,"occurrence overflow");++occurrences;if(sources[i]->next())heap.push({sources[i]->current.key,i});}while(!heap.empty()&&heap.top().first==chosen.key);write(out,chosen);need(unique<UINT64_MAX,"unique overflow");++unique;}
  out.close();need(!out.fail(),"output close failed");std::cout<<"{\"schema\":\"d2-native-output-key-union-v1\",\"sources\":"<<sources.size()<<",\"occurrences\":"<<occurrences<<",\"unique\":"<<unique<<",\"representative\":\"least physical ordinal per exact full tensor key\"}\n";
 }else throw std::runtime_error("unknown mode");
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
