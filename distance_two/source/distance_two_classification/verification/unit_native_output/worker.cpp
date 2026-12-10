// Compact unit-check physical rows -> exact old bounded tensor keys and bases.
// No output IDs or fallback equivalence are invented here.
#define main pinned_normalizer_unused_main
#include "normalize_pinned.cpp"
#undef main
#include <chrono>
#include <filesystem>
#include <fstream>
#include <limits>
using Wide=unsigned __int128;
static bool insert_low(std::array<Wide,128>&b,Wide v){while(v){auto lo=std::uint64_t(v);unsigned p=lo?std::countr_zero(lo):64+std::countr_zero(std::uint64_t(v>>64));if(!b[p]){b[p]=v;return true;}v^=b[p];}return false;}
static unsigned physical_rank(const std::vector<Word>& rows){std::array<Wide,128>b{};unsigned r=0;for(auto v:rows)r+=insert_low(b,v);return r;}
static unsigned intrinsic(const std::vector<Word>&rows){std::array<Wide,128>b{};unsigned r=0;for(auto v:rows){Wide slice=0;unsigned p=0;for(unsigned a=0;a<rows.size();++a)for(unsigned c=a;c<rows.size();++c,++p)slice|=Wide(std::popcount(v&rows[a]&rows[c])&1U)<<p;r+=insert_low(b,slice);}return r;}
static std::vector<Word> physical_words(const std::vector<Word>&rows){std::vector<Word>out;unsigned p=0;auto put=[&](unsigned a,unsigned b,unsigned c){if(p%64==0)out.push_back(0);out.back()|=Word(std::popcount(rows[a]&rows[b]&rows[c])&1U)<<(p++%64);};for(unsigned c=0;c<rows.size();++c){put(c,c,c);for(unsigned a=0;a<c;++a)put(a,a,c);for(unsigned a=0;a<c;++a)for(unsigned b=a+1;b<c;++b)put(a,b,c);}return out;}
static void put(unsigned char*out,unsigned&pos,Word value,unsigned size){for(unsigned i=size;i>0;--i)out[pos++]=value>>(8*(i-1));}
static Word number(const char*s){std::string text(s);if(text.empty()||text.find_first_not_of("0123456789")!=std::string::npos)throw std::runtime_error("Bad unsigned argument");return std::stoull(text);}
int main(int argc,char**argv){try{
 if(argc!=7)throw std::runtime_error("Use worker n k first count input-u32be output-fixed");Word nn=number(argv[1]),kk=number(argv[2]),first=number(argv[3]),count=number(argv[4]);if(nn<8||nn>30||nn%2||kk<1||kk>11||kk>=nn/2)throw std::runtime_error("Require even8<=n<=30 and1<=k<=min(11,n/2-1)");const unsigned n=nn,k=kk;const Word stride=4*k;const auto bytes=std::filesystem::file_size(argv[5]);if(bytes%stride||first>bytes/stride||count>bytes/stride-first||first>Word(std::numeric_limits<std::int64_t>::max())/stride)throw std::runtime_error("Invalid physical interval");if(std::filesystem::exists(argv[6]))throw std::runtime_error("Refusing an existing output");
 std::ifstream input(argv[5],std::ios::binary);input.seekg(first*stride);if(!input)throw std::runtime_error("Cannot seek input");std::ofstream output(argv[6],std::ios::binary);if(!output)throw std::runtime_error("Cannot create output");
 std::array<unsigned char,64>header{};const char magic[8]={'D','2','U','N','O','1','1','\0'};std::copy(magic,magic+8,header.begin());unsigned pos=8;put(header.data(),pos,n,4);put(header.data(),pos,k,4);put(header.data(),pos,first,8);put(header.data(),pos,count,8);put(header.data(),pos,1,4);put(header.data(),pos,80,4);output.write(reinterpret_cast<char*>(header.data()),header.size());
 Word zero=0,radical=0,bounded=0,unsupported=0;unsigned maximum_points=0;const Word unit=(Word(1)<<n)-1;const auto begun=std::chrono::steady_clock::now();
 for(Word index=first;index<first+count;++index){
  std::vector<Word> rows(k);for(auto&row:rows){unsigned char b[4];input.read(reinterpret_cast<char*>(b),4);if(!input)throw std::runtime_error("Truncated physical record");for(unsigned j=0;j<4;++j)row=(row<<8)|b[j];if(!row||(row>>n))throw std::runtime_error("Physical mask outside domain");}
  auto full=rows;full.push_back(unit);if(physical_rank(full)!=k+1)throw std::runtime_error("Dependent physical flag");for(auto u:full)for(auto v:full)if(std::popcount(u&v)&1)throw std::runtime_error("Unit check isotropy fails");std::vector<bool>labels(1U<<k);for(unsigned j=0;j<n;++j){unsigned s=0;for(unsigned i=0;i<k;++i)s|=((rows[i]>>j)&1)<<i;if(labels[s])throw std::runtime_error("Nonprojective physical flag");labels[s]=true;}
  const unsigned q=intrinsic(rows);unsigned status=0,initial=0,points=0,colors_count=0,rounds=0;std::vector<Word>key(4);std::vector<unsigned>basis;
  if(q<k){if(q)++radical;else++zero;}
  else{
   Tensor t(q,physical_words(rows));auto colors=rank_colors(t);auto set=spanning(q,colors);initial=set.needed;
   if(set.needed>256){while(rounds<3){auto next=refine(t,colors);if(next.size()==colors.size())break;colors=std::move(next);++rounds;set=spanning(q,colors);if(set.needed<=256)break;}}
   points=set.needed;colors_count=colors.size();maximum_points=std::max(maximum_points,points);
   if(set.needed<=1024){status=1;++bounded;basis=canonical_basis(t,set);auto words=t.coefficients(basis);if(words.size()>4)throw std::logic_error("Key packing bound");std::copy(words.begin(),words.end(),key.begin());}
   else{status=2;++unsupported;}
  }
  std::array<unsigned char,80>record{};pos=0;put(record.data(),pos,index,8);put(record.data(),pos,status,1);put(record.data(),pos,q,1);for(unsigned value:{initial,points,colors_count,rounds,0U})put(record.data(),pos,value,2);for(auto w:key)put(record.data(),pos,w,8);for(unsigned i=0;i<11;++i)put(record.data(),pos,i<basis.size()?basis[i]:0,2);if(pos!=74)throw std::logic_error("Fixed record layout");output.write(reinterpret_cast<char*>(record.data()),record.size());if(!output)throw std::runtime_error("Normalization write failed");
 }
 output.close();if(!output)throw std::runtime_error("Normalization close failed");const double seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-begun).count();
 std::cout<<"{\"schema\":\"d2-unit-native-normalization-interval-v1\",\"n\":"<<n<<",\"k\":"<<k<<",\"first\":"<<first<<",\"count\":"<<count<<",\"zero\":"<<zero<<",\"intrinsic_less_than_physical\":"<<radical<<",\"bounded\":"<<bounded<<",\"unsupported\":"<<unsupported<<",\"maximum_selected_points\":"<<maximum_points<<",\"checked_bliss_peak_words\":"<<d2_bliss_max_certificate_words()<<",\"wall_seconds\":"<<seconds<<"}\n";return 0;
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
