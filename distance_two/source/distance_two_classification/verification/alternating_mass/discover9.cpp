// Bounded witness discovery only. No physical-completeness claim.
#define main frozen_normalizer_main
#include "../intrinsic_normalization/normalize.cpp"
#undef main
#include <chrono>
#include <fstream>
#include <random>

struct Parent {unsigned index,n,k;std::vector<Word> rows;};
int main(int argc,char**argv){try{
  if(argc!=5)throw std::runtime_error("known_words maximum_attempts maximum_seconds seed; parents on stdin");
  std::set<std::vector<Word>> known;std::ifstream keys(argv[1]);std::string line;
  while(std::getline(keys,line)){std::istringstream in(line);std::vector<Word>w;Word x;while(in>>x)w.push_back(x);known.insert(w);}
  const unsigned before=known.size();std::vector<Parent> parents;
  while(std::getline(std::cin,line)){std::istringstream in(line);Parent p;in>>p.index>>p.n>>p.k;Word x;while(in>>x)p.rows.push_back(x);if(p.n!=28||p.k!=13||p.rows.size()!=13)throw std::runtime_error("invalid parent");parents.push_back(p);}
  if(parents.empty())throw std::runtime_error("no parents");
  const auto begun=std::chrono::steady_clock::now();const unsigned maximum=std::stoul(argv[2]);const double seconds=std::stod(argv[3]);std::mt19937_64 rng(std::stoull(argv[4]));
  unsigned attempted=0,projective=0,radical=0,nonzero=0;
  while(attempted<maximum&&std::chrono::duration<double>(std::chrono::steady_clock::now()-begun).count()<seconds){
    const auto&p=parents[attempted%parents.size()];++attempted;Form pivots{};std::vector<unsigned> coordinates;std::vector<Word> rows;
    while(coordinates.size()<9){unsigned x=(rng()&((1U<<p.k)-1));if(!insert(pivots,x))continue;coordinates.push_back(x);Word row=0;for(unsigned j=0;j<p.k;++j)if(x>>j&1)row^=p.rows[j];rows.push_back(row);}
    std::set<unsigned> columns;for(unsigned j=0;j<28;++j){unsigned c=0;for(unsigned i=0;i<9;++i)c|=((rows[i]>>j)&1)<<i;columns.insert(c);}if(columns.size()!=28)continue;++projective;
    std::vector<Word> words;unsigned bit=0;
    auto put=[&](unsigned a,unsigned b,unsigned c){if(bit%64==0)words.push_back(0);words.back()|=Word(std::popcount(rows[a]&rows[b]&rows[c])&1)<<(bit++%64);};
    for(unsigned i=0;i<9;++i){put(i,i,i);for(unsigned a=0;a<i;++a)put(i,a,a);for(unsigned a=0;a<i;++a)for(unsigned b=a+1;b<i;++b)put(i,a,b);}
    try{
      Tensor t(9,words);++nonzero;auto colors=rank_colors(t);auto points=spanning(9,colors);unsigned rounds=0;
      if(points.needed>256)while(rounds<3){auto next=refine(t,colors);if(next.size()==colors.size())break;colors=std::move(next);++rounds;points=spanning(9,colors);if(points.needed<=256)break;}
      if(points.needed>1024)throw std::runtime_error("q9 unexpectedly exceeds invariant cap");
      auto basis=canonical_basis(t,points);auto key=t.coefficients(basis);if(!known.insert(key).second)continue;
      std::cout<<"{\"kind\":\"discovered\",\"attempt\":"<<attempted<<",\"parent_index\":"<<p.index<<",\"n\":28,\"k\":9,\"logical_rows\":";array_json(rows);std::cout<<",\"coordinates_in_parent\":";array_json(coordinates);std::cout<<",\"input_words\":";array_json(words);std::cout<<",\"basis\":";array_json(basis);std::cout<<",\"words\":";array_json(key);std::cout<<"}\n"<<std::flush;
    }catch(const std::invalid_argument&e){if(std::string(e.what())!="Abstract tensor has a nonzero radical")throw;++radical;}
  }
  std::cout<<"{\"kind\":\"discovery_summary\",\"attempts\":"<<attempted<<",\"projective\":"<<projective<<",\"intrinsic9\":"<<nonzero<<",\"radical\":"<<radical<<",\"new_classes\":"<<known.size()-before<<",\"seconds\":"<<std::chrono::duration<double>(std::chrono::steady_clock::now()-begun).count()<<"}\n";
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
