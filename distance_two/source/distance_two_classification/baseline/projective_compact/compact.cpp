// Exact fixed-record external union and canonical physical representative decoder.
// Scientific canonicalization remains in the separately audited native producer.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <queue>
#include <stdexcept>
#include <string>
#include <vector>
namespace fs=std::filesystem;
using Wide=unsigned __int128;
using Record=std::array<unsigned char,88>; // (k+3)*4+16, k<=15.
static unsigned key_bytes=0,record_bytes=0;
static bool less_key(const Record&a,const Record&b){return std::memcmp(a.data(),b.data(),key_bytes)<0;}
static bool equal_key(const Record&a,const Record&b){return std::memcmp(a.data(),b.data(),key_bytes)==0;}
static void check_equal(const Record&a,const Record&b){
 if(std::memcmp(a.data()+key_bytes,b.data()+key_bytes,16))throw std::runtime_error("Conflicting exact automorphism orders");
}
static bool read_record(std::istream&in,Record&r){
 in.read(reinterpret_cast<char*>(r.data()),record_bytes);
 if(in.gcount()==0&&in.eof())return false;
 if(in.gcount()!=record_bytes||!in)throw std::runtime_error("Truncated fixed record");
 return true;
}
static void write_record(std::ostream&out,const Record&r){
 out.write(reinterpret_cast<const char*>(r.data()),record_bytes);
 if(!out)throw std::runtime_error("Fixed-record write failed");
}
static std::uint32_t word(const Record&r,unsigned i){
 std::uint32_t v=0;for(unsigned j=0;j<4;++j)v=(v<<8)|r[4*i+j];return v;
}
static Wide automorphisms(const Record&r){Wide v=0;for(unsigned i=0;i<16;++i)v=(v<<8)|r[key_bytes+i];return v;}
static std::string decimal(Wide x){std::string s;do{s.push_back('0'+x%10);x/=10;}while(x);std::reverse(s.begin(),s.end());return s;}
static void configure(unsigned words){
 if(words<4||words>18)throw std::runtime_error("Unsupported canonical key length");
 key_bytes=4*words;record_bytes=key_bytes+16;
}
struct Head{Record row{};std::size_t stream=0;};
struct Later{bool operator()(const Head&a,const Head&b)const{return less_key(b.row,a.row);}};
// Inputs must already be strictly increasing, including independently sorted runs.
static std::uint64_t merge(const std::vector<fs::path>&paths,const fs::path&target,bool disjoint){
 if(fs::exists(target))throw std::runtime_error("Output already exists");
 std::vector<std::unique_ptr<std::ifstream>> streams;
 std::vector<Record> previous(paths.size());std::vector<bool> seen(paths.size(),false);
 std::priority_queue<Head,std::vector<Head>,Later> queue;
 auto advance=[&](std::size_t i){Record row{};if(read_record(*streams[i],row)){
  if(seen[i]&&!less_key(previous[i],row))throw std::runtime_error("Input keys not strictly increasing");
  previous[i]=row;seen[i]=true;queue.push({row,i});}};
 for(std::size_t i=0;i<paths.size();++i){auto in=std::make_unique<std::ifstream>(paths[i],std::ios::binary);
  if(!*in)throw std::runtime_error("Cannot open sorted input");streams.push_back(std::move(in));advance(i);}
 std::ofstream out(target,std::ios::binary);if(!out)throw std::runtime_error("Cannot create merged output");
 Record last{};bool have=false;std::uint64_t count=0;
 while(!queue.empty()){Head h=queue.top();queue.pop();
  if(have&&equal_key(last,h.row)){check_equal(last,h.row);if(disjoint)throw std::runtime_error("Duplicate across disjoint buckets");}
  else{write_record(out,h.row);last=h.row;have=true;++count;}advance(h.stream);}
 out.close();if(!out)throw std::runtime_error("Merged output close failed");return count;
}
static void external_union(int argc,char**argv){
 if(argc<7)throw std::runtime_error("union key_words records_per_run output scratch input...");
 configure(std::stoul(argv[2]));const std::size_t limit=std::stoull(argv[3]);
 if(limit<1||limit>16000000)throw std::runtime_error("Invalid finite sort memory budget");
 fs::path target=argv[4],scratch=argv[5];if(fs::exists(target)||!fs::is_empty(scratch))throw std::runtime_error("Fresh output and empty scratch required");
 std::vector<Record> rows;rows.reserve(limit);std::vector<fs::path> runs;std::uint64_t occurrences=0;
 auto flush=[&](){if(rows.empty())return;std::sort(rows.begin(),rows.end(),less_key);
  const fs::path path=scratch/("run-"+std::to_string(runs.size())+".bin");std::ofstream out(path,std::ios::binary);
  Record last{};bool have=false;for(const auto&row:rows){if(have&&equal_key(last,row))check_equal(last,row);else{write_record(out,row);last=row;have=true;}}
  out.close();if(!out)throw std::runtime_error("Run close failed");runs.push_back(path);rows.clear();};
 for(int i=6;i<argc;++i){std::ifstream in(argv[i],std::ios::binary);if(!in)throw std::runtime_error("Cannot open partition input");
  Record row{};while(read_record(in,row)){rows.push_back(row);++occurrences;if(rows.size()==limit)flush();}}
 flush();if(runs.size()>4096)throw std::runtime_error("Too many sorted runs; enlarge bounded run memory or use more buckets");
 const auto count=merge(runs,target,false);
 for(const auto&p:runs)fs::remove(p);
 std::cout<<"{\"occurrences\":"<<occurrences<<",\"unique\":"<<count<<",\"sort_runs\":"<<runs.size()<<"}\n";
}
static void decode(unsigned n,unsigned k,const fs::path&path){
 if(n<8||n>32||n%2||k<1||k>=n/2)throw std::runtime_error("Unsupported unit projective domain");
 configure(k+3);std::ifstream in(path,std::ios::binary);if(!in)throw std::runtime_error("Cannot open canonical record input");
 const std::uint64_t unit=(std::uint64_t{1}<<n)-1;Wide factorial=1;for(unsigned i=2;i<=n;++i)factorial*=i;
 Record row{},previous{};bool seen=false;
 while(read_record(in,row)){
  if(seen&&!less_key(previous,row))throw std::runtime_error("Canonical records not strictly ordered");previous=row;seen=true;
  if(word(row,0)!=(n|(1U<<8)|(k<<16))||word(row,1)!=unit)throw std::runtime_error("Wrong canonical marked-key header");
  std::vector<std::uint64_t> full(k+1);std::vector<unsigned> pivots(k+1);
  for(unsigned i=0;i<=k;++i){full[i]=word(row,i+2);if(!full[i]||(full[i]>>n))throw std::runtime_error("Bad canonical physical mask");
   pivots[i]=63-std::countl_zero(full[i]);if(i&&pivots[i]>=pivots[i-1])throw std::runtime_error("Canonical rows not in descending RREF");}
  for(unsigned i=0;i<=k;++i)for(unsigned j=0;j<=k;++j)if(i!=j&&((full[i]>>pivots[j])&1))throw std::runtime_error("Canonical rows not reduced");
  std::uint64_t residual=unit;for(unsigned i=0;i<=k;++i)if((residual>>pivots[i])&1)residual^=full[i];
  if(residual||pivots[0]!=n-1)throw std::runtime_error("Unit check missing from canonical R");
  // Unit has coefficient 1 on full[0], so the remaining RREF rows are a complement.
  std::vector<std::uint64_t> logical(full.begin()+1,full.end());
  for(auto a:full)for(auto b:full)if(std::popcount(a&b)&1)throw std::runtime_error("Nonisotropic canonical physical flag");
  std::vector<bool> columns(std::size_t{1}<<k);
  for(unsigned j=0;j<n;++j){unsigned label=0;for(unsigned i=0;i<k;++i)label|=((logical[i]>>j)&1)<<i;
   if(columns[label])throw std::runtime_error("Nonprojective canonical flag");columns[label]=true;}
  const unsigned pairs=k*(k+1)/2;std::vector<Wide> basis(pairs);unsigned intrinsic=0;
  for(unsigned i=0;i<k;++i){Wide value=0;unsigned bit=0;for(unsigned a=0;a<k;++a)for(unsigned b=a;b<k;++b,++bit)
    value|=Wide(std::popcount(logical[i]&logical[a]&logical[b])&1)<<bit;
   for(bit=0;bit<pairs&&value;++bit)if((value>>bit)&1){if(basis[bit])value^=basis[bit];else{basis[bit]=value;++intrinsic;break;}}}
  const Wide aut=automorphisms(row);if(!aut||aut>factorial||factorial%aut)throw std::runtime_error("Impossible exact automorphism order");
  std::cout<<"{\"flag\":{\"kind\":\"projective_orbit\",\"key\":[";
  for(unsigned i=0;i<k+3;++i){if(i)std::cout<<',';std::cout<<word(row,i);}std::cout<<"],\"logical_rows\":[";
  for(unsigned i=0;i<k;++i){if(i)std::cout<<',';std::cout<<logical[i];}
  std::cout<<"],\"automorphism_order\":"<<decimal(aut)<<",\"orbit_size\":"<<decimal(factorial/aut)<<"},\"intrinsic_k\":"<<intrinsic<<"}\n";
 }
 if(!std::cout)throw std::runtime_error("Decoded output failed");
}
int main(int argc,char**argv){try{
 if(argc<2)throw std::runtime_error("Mode required");const std::string mode=argv[1];
 if(mode=="union")external_union(argc,argv);
 else if(mode=="merge"){if(argc<5)throw std::runtime_error("merge key_words output input...");configure(std::stoul(argv[2]));
  std::vector<fs::path> paths;for(int i=4;i<argc;++i)paths.emplace_back(argv[i]);std::cout<<"{\"unique\":"<<merge(paths,argv[3],true)<<"}\n";}
 else if(mode=="decode"){if(argc!=5)throw std::runtime_error("decode n k input");decode(std::stoul(argv[2]),std::stoul(argv[3]),argv[4]);}
 else throw std::runtime_error("Unknown mode");
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
