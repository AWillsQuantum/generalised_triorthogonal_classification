// Independent exact membership and physical replay. No producer headers/imports.
// Hash collisions are resolved by full key equality; this is not a fingerprint audit.
#include <array>
#include <bit>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
using U128=unsigned __int128;
using Key=std::array<unsigned char,72>;
static unsigned keybytes,recordbytes;
struct Hash{std::size_t operator()(const Key&x)const{std::uint64_t h=14695981039346656037ULL;for(unsigned i=0;i<keybytes;++i){h^=x[i];h*=1099511628211ULL;}return h;}};
struct Equal{bool operator()(const Key&a,const Key&b)const{return std::memcmp(a.data(),b.data(),keybytes)==0;}};
struct State{U128 aut;bool seen=false;};
struct Record{Key key{};U128 aut=0;};
struct Count{
 std::array<std::uint64_t,4> limbs{};
 void add(U128 value){U128 carry=value;for(unsigned i=0;i<4;++i){U128 s=U128(limbs[i])+std::uint64_t(carry);limbs[i]=std::uint64_t(s);carry=(carry>>64)+(s>>64);}if(carry)throw std::runtime_error("Exact mass exceeds explicit256-bit bound");}
 std::string decimal()const{auto x=limbs;std::string out;bool nonzero;do{unsigned rem=0;nonzero=false;for(int i=3;i>=0;--i){U128 v=(U128(rem)<<64)|x[i];x[i]=v/10;rem=v%10;nonzero|=x[i]!=0;}out.push_back('0'+rem);}while(nonzero);return std::string(out.rbegin(),out.rend());}
};
static bool next(std::istream&in,Record&r){std::array<unsigned char,88>b{};in.read(reinterpret_cast<char*>(b.data()),recordbytes);if(in.gcount()==0&&in.eof())return false;
 if(in.gcount()!=recordbytes||!in)throw std::runtime_error("Truncated audited record");std::memcpy(r.key.data(),b.data(),keybytes);r.aut=0;for(unsigned i=0;i<16;++i)r.aut=(r.aut<<8)|b[keybytes+i];return true;}
static std::uint32_t get(const Key&k,unsigned i){std::uint32_t x=0;for(unsigned j=0;j<4;++j)x=256*x+k[4*i+j];return x;}
static std::uint32_t crc(const Key&key){std::uint32_t c=~0U;for(unsigned i=0;i<keybytes;++i){c^=key[i];for(unsigned j=0;j<8;++j)c=(c>>1)^(0xedb88320U&-(c&1U));}return~c;}
static unsigned physical(const Key&key,unsigned n,unsigned k){
 const std::uint64_t unit=(std::uint64_t{1}<<n)-1;
 if(get(key,0)!=(n+256+65536*k)||get(key,1)!=unit)throw std::runtime_error("Wrong marked key header");
 std::vector<std::uint64_t> full;std::array<std::uint64_t,32> basis{};unsigned dimension=0;
 for(unsigned i=0;i<=k;++i){std::uint64_t value=get(key,i+2);if(!value||(value>>n))throw std::runtime_error("Bad physical mask");full.push_back(value);
  for(int bit=n-1;bit>=0;--bit)if((value>>bit)&1){if(basis[bit])value^=basis[bit];else{basis[bit]=value;++dimension;break;}}}
 if(dimension!=k+1)throw std::runtime_error("Dependent full canonical space");
 for(unsigned bit=0;bit<n;++bit)if(basis[bit])for(unsigned higher=bit+1;higher<n;++higher)if((basis[higher]>>bit)&1)basis[higher]^=basis[bit];
 std::vector<std::uint64_t> reduced;for(int bit=n-1;bit>=0;--bit)if(basis[bit])reduced.push_back(basis[bit]);
 if(reduced!=full)throw std::runtime_error("Full rows are not canonical RREF");
 auto remaining=unit;for(int bit=n-1;bit>=0;--bit)if((remaining>>bit)&1){if(!basis[bit])throw std::runtime_error("Unit absent from full space");remaining^=basis[bit];}
 if(remaining||!(full[0]>>(n-1)))throw std::runtime_error("Leading-row complement condition fails");
 for(auto a:full)for(auto b:full)if(std::popcount(a&b)%2)throw std::runtime_error("Physical self-orthogonality fails");
 std::vector<std::uint64_t> logical(full.begin()+1,full.end());std::vector<unsigned> columns;
 for(unsigned bit=0;bit<n;++bit){unsigned label=0;for(unsigned i=0;i<k;++i)label|=((logical[i]>>bit)&1)<<i;for(auto old:columns)if(old==label)throw std::runtime_error("Physical columns collide");columns.push_back(label);}
 // Repeated contraction slots vanish by the independently checked even overlaps.
 std::array<U128,105> pivots{};unsigned rank=0;
 for(unsigned i=0;i<k;++i){U128 contraction=0;unsigned at=0;for(unsigned j=0;j<k;++j)for(unsigned l=j+1;l<k;++l,++at)
  if(std::popcount(logical[i]&logical[j]&logical[l])%2)contraction|=U128{1}<<at;
  for(unsigned b=0;b<k*(k-1)/2;++b)if((contraction>>b)&1){if(pivots[b])contraction^=pivots[b];else{pivots[b]=contraction;++rank;break;}}}
 return rank;
}
int main(int argc,char**argv){try{
 if(argc<8)throw std::runtime_error("audit n k bucket bucket_count max_unique sorted_unique input_partition... [--ranks fresh_file]");
 unsigned n=std::stoul(argv[1]),k=std::stoul(argv[2]),bucket=std::stoul(argv[3]),buckets=std::stoul(argv[4]);const std::uint64_t maximum=std::stoull(argv[5]);
 if(n<8||n>32||n%2||k<1||k>=n/2||!buckets||buckets>256||(buckets&(buckets-1))||bucket>=buckets||!maximum)throw std::runtime_error("Unsupported exact audit scope");
 keybytes=4*(k+3);recordbytes=keybytes+16;const auto bytes=std::filesystem::file_size(argv[6]);if(bytes%recordbytes)throw std::runtime_error("Bad complete file length");
 const auto count=bytes/recordbytes;if(count>maximum)throw std::runtime_error("Explicit audit memory bound exceeded");
 U128 order=1;for(unsigned i=2;i<=n;++i)order*=i;
 int inputs_end=argc;std::ofstream rank_output;
 if(argc>=10&&std::string(argv[argc-2])=="--ranks"){
  if(std::filesystem::exists(argv[argc-1]))throw std::runtime_error("Fresh rank sidecar required");
  rank_output.open(argv[argc-1],std::ios::binary);if(!rank_output)throw std::runtime_error("Cannot create rank sidecar");inputs_end-=2;
 }
 std::unordered_map<Key,State,Hash,Equal> known;known.reserve(count);std::ifstream input(argv[6],std::ios::binary);if(!input)throw std::runtime_error("Missing unique file");
 Record r{};Key previous{};bool have=false;std::array<std::uint64_t,16> histogram{};Count mass;std::uint64_t rows=0;
 while(next(input,r)){
  if(have&&std::memcmp(previous.data(),r.key.data(),keybytes)>=0)throw std::runtime_error("Unique keys unordered or repeated");previous=r.key;have=true;
  if((crc(r.key)&(buckets-1))!=bucket||!r.aut||r.aut>order||order%r.aut)throw std::runtime_error("Wrong bucket or exact weight");
  const auto rank=physical(r.key,n,k);++histogram[rank];mass.add(order/r.aut);known.emplace(r.key,State{r.aut,false});++rows;
  if(rank_output.is_open()){rank_output.put(char(rank));if(!rank_output)throw std::runtime_error("Rank sidecar write failed");}
 }
 if(rows!=count)throw std::runtime_error("Unique count changed");
 std::uint64_t occurrences=0,covered=0;
 for(int i=7;i<inputs_end;++i){std::ifstream in(argv[i],std::ios::binary);if(!in)throw std::runtime_error("Missing partition file");while(next(in,r)){
   auto found=known.find(r.key);if(found==known.end()||found->second.aut!=r.aut)throw std::runtime_error("Source key/Aut absent or changed in exact union");
   if(!found->second.seen){found->second.seen=true;++covered;}if(occurrences==std::numeric_limits<std::uint64_t>::max())throw std::runtime_error("Occurrence counter bound");++occurrences;}}
 if(covered!=count)throw std::runtime_error("Invented union key has no immutable source occurrence");
 if(rank_output.is_open()){rank_output.close();if(!rank_output)throw std::runtime_error("Rank sidecar close failed");}
 std::cout<<"{\"status\":\"PASS\",\"unique\":"<<count<<",\"occurrences\":"<<occurrences<<",\"projective_mass\":"<<mass.decimal()<<",\"intrinsic_counts\":{";
 bool first=true;for(unsigned i=0;i<=k;++i)if(histogram[i]){if(!first)std::cout<<',';first=false;std::cout<<'\"'<<i<<"\":"<<histogram[i];}std::cout<<"}}\n";
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
