// Exact sorted-stream union replay, independent of producer semantics.
#define main pinned_membership_audit_unused_main
#include "physical_pinned.cpp"
#undef main
#include <memory>
#include <queue>

struct Source {
 std::array<char,1<<20> buffer{};
 std::ifstream stream;
 Record current{};
 Key previous{};
 bool have=false;
 std::uint64_t observed=0,expected=0;
 explicit Source(const std::string&path){
  const auto bytes=std::filesystem::file_size(path);
  if(bytes%recordbytes)throw std::runtime_error("Source length is not record-aligned");
  expected=bytes/recordbytes;stream.rdbuf()->pubsetbuf(buffer.data(),buffer.size());
  stream.open(path,std::ios::binary);if(!stream)throw std::runtime_error("Missing sorted source");
 }
 bool advance(){
  if(!next(stream,current)){if(observed!=expected)throw std::runtime_error("Source record count changed");return false;}
  if(have&&std::memcmp(previous.data(),current.key.data(),keybytes)>=0)throw std::runtime_error("Source keys unordered or repeated");
  if(observed==expected)throw std::runtime_error("Source grew while reading");
  previous=current.key;have=true;++observed;return true;
 }
};
struct Minimum {
 const std::vector<std::unique_ptr<Source>>*sources;
 bool operator()(unsigned a,unsigned b)const{
  const int order=std::memcmp((*sources)[a]->current.key.data(),(*sources)[b]->current.key.data(),keybytes);
  return order?order>0:a>b;
 }
};
static std::uint64_t checked_increment(std::uint64_t value){
 if(value==std::numeric_limits<std::uint64_t>::max())throw std::runtime_error("Counter exceeds uint64 bound");return value+1;
}
static std::uint64_t argument(const char*raw){
 const std::string value(raw);
 if(value.empty()||value.find_first_not_of("0123456789")!=std::string::npos)throw std::runtime_error("Invalid unsigned dimension argument");
 return std::stoull(value);
}
int main(int argc,char**argv){
 std::string ranks_path;bool created_ranks=false;
 try{
  if(argc<5)throw std::runtime_error("audit n k claimed_unique.bin sorted_input.bin... [--physical] [--ranks fresh.bin]");
  const auto nn=argument(argv[1]),kk=argument(argv[2]);
  if(nn<8||nn>32||nn%2||kk<1||kk>=nn/2)throw std::runtime_error("Unsupported physical scope");
  const unsigned n=nn,k=kk;
  keybytes=4*(k+3);recordbytes=keybytes+16;
  std::vector<std::string>paths;bool do_physical=false;
  for(int i=4;i<argc;++i){std::string arg=argv[i];
   if(arg=="--physical"){if(do_physical)throw std::runtime_error("Repeated physical flag");do_physical=true;}
   else if(arg=="--ranks"){if(!ranks_path.empty()||++i>=argc)throw std::runtime_error("Invalid rank sidecar option");ranks_path=argv[i];}
   else{if(arg.starts_with("--"))throw std::runtime_error("Unknown audit option");paths.push_back(arg);}
  }
  if(paths.empty()||paths.size()>512)throw std::runtime_error("Require1..512 sorted sources");
  if(!ranks_path.empty()&&!do_physical)throw std::runtime_error("Rank sidecar requires explicit --physical");
  const auto claimed_bytes=std::filesystem::file_size(argv[3]);
  if(claimed_bytes%recordbytes)throw std::runtime_error("Claimed union length is not record-aligned");
  const auto claimed_count=claimed_bytes/recordbytes;
  std::ifstream claimed(argv[3],std::ios::binary);if(!claimed)throw std::runtime_error("Missing claimed union");
  std::vector<std::unique_ptr<Source>>sources;sources.reserve(paths.size());
  for(const auto&path:paths)sources.push_back(std::make_unique<Source>(path));
  std::priority_queue<unsigned,std::vector<unsigned>,Minimum>heap(Minimum{&sources});
  for(unsigned i=0;i<sources.size();++i)if(sources[i]->advance())heap.push(i);
  std::ofstream rank_output;
  if(!ranks_path.empty()){
   if(std::filesystem::exists(ranks_path))throw std::runtime_error("Fresh rank sidecar required");
   rank_output.open(ranks_path,std::ios::binary);if(!rank_output)throw std::runtime_error("Cannot create rank sidecar");created_ranks=true;
  }
  U128 order=1;for(unsigned i=2;i<=n;++i)order*=i;
  Count mass;std::array<std::uint64_t,16>histogram{};std::uint64_t unique=0,occurrences=0;
  while(!heap.empty()){
   const Record expected=sources[heap.top()]->current;
   if(!expected.aut||expected.aut>order||order%expected.aut)throw std::runtime_error("Invalid exact automorphism order");
   Record actual{};
   if(!next(claimed,actual)||std::memcmp(expected.key.data(),actual.key.data(),keybytes)||expected.aut!=actual.aut)throw std::runtime_error("Claimed union does not equal the exact source minimum");
   unique=checked_increment(unique);mass.add(order/expected.aut);
   if(do_physical){const unsigned rank=physical(expected.key,n,k);histogram[rank]=checked_increment(histogram[rank]);
    if(rank_output.is_open()){rank_output.put(char(rank));if(!rank_output)throw std::runtime_error("Rank sidecar write failed");}}
   do{
    const unsigned index=heap.top();heap.pop();
    if(sources[index]->current.aut!=expected.aut)throw std::runtime_error("Conflicting Aut values across source copies");
    occurrences=checked_increment(occurrences);
    if(sources[index]->advance())heap.push(index);
   }while(!heap.empty()&&std::memcmp(expected.key.data(),sources[heap.top()]->current.key.data(),keybytes)==0);
  }
  Record trailing{};if(next(claimed,trailing)||unique!=claimed_count)throw std::runtime_error("Trailing/invented claimed union records");
  if(rank_output.is_open()){rank_output.close();if(!rank_output)throw std::runtime_error("Rank sidecar close failed");}
  std::cout<<"{\"schema\":\"d2-projective-sorted-union-independent-v1\",\"status\":\"PASS\",\"n\":"<<n<<",\"k\":"<<k<<",\"sources\":"<<sources.size()<<",\"source_buffer_bytes\":"<<(sources.size()*(1ULL<<20))<<",\"unique\":"<<unique<<",\"occurrences\":"<<occurrences<<",\"physical_checked\":"<<(do_physical?"true":"false")<<",\"projective_mass\":"<<mass.decimal()<<",\"intrinsic_counts\":{";
  bool first=true;for(unsigned i=0;i<=k;++i)if(histogram[i]){if(!first)std::cout<<',';first=false;std::cout<<'\"'<<i<<"\":"<<histogram[i];}std::cout<<"}}\n";
 }catch(const std::exception&e){if(created_ranks){std::error_code ignored;std::filesystem::remove(ranks_path,ignored);}std::cerr<<e.what()<<'\n';return 1;}
}
