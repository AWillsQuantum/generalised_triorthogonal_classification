// Isolated invariant refinement for the rank-two nonalternating q13 sector.
#define main original_normalizer_unused_main
#include "normalize_pinned.cpp"
#undef main
#include "kernel_general.hpp"
static void partition_json(const Classes& cs){std::cout<<'[';unsigned i=0;for(const auto&[sig,points]:cs){if(i++)std::cout<<',';std::cout<<'[';array_json(sig);std::cout<<','<<points.size()<<']';}std::cout<<']';}
int main(int argc,char**argv){try{
 const bool graph=argc==2&&std::string(argv[1])=="--graph";
 if(argc!=1&&!graph)throw std::runtime_error("Use no options or --graph");
 std::string line;while(std::getline(std::cin,line)){
  std::istringstream in(line);unsigned q;Word w;std::vector<Word>words;
  if(!(in>>q)||q!=13)throw std::runtime_error("Require intrinsic13");
  while(in>>w)words.push_back(w);if(!in.eof())throw std::runtime_error("Malformed coefficient stream");Tensor t(q,words);
  Form dual{},bilinear{};unsigned intrinsic=0,diagonal_rank=0;
  for(unsigned i=0;i<q;++i){diagonal_rank+=insert(bilinear,t.product(1U<<i,1U<<i));if((t.product(1U<<i,1U<<i)>>i)&1U)throw std::runtime_error("Odd linear moment outside sector");
   for(unsigned j=i;j<q;++j)intrinsic+=insert(dual,t.product(1U<<i,1U<<j));}
  if(intrinsic!=q||diagonal_rank!=2)throw std::runtime_error("Require nondegenerate tensor with diagonal rank2");
  unsigned characteristic=0,found=0;
  for(unsigned v=1;v<t.size;++v){bool matches=true;for(unsigned i=0;i<q;++i)if(t.slice[v][i]!=t.product(1U<<i,1U<<i)){matches=false;break;}if(matches){characteristic=v;++found;}}
  if(found!=1||t.product(characteristic,characteristic))throw std::runtime_error("Missing unique radical characteristic vector");
  Classes colors;for(unsigned v=1;v<t.size;++v)colors[Signature{t.ranks[v],unsigned(t.product(v,v)!=0),unsigned(v==characteristic)}].push_back(v);
  std::cout<<"{\"q\":13,\"characteristic_vector\":"<<characteristic<<",\"descriptor\":[";partition_json(colors);
  for(unsigned r=0;r<3;++r){auto next=refine(t,colors);std::cout<<',';partition_json(next);bool done=next.size()==colors.size();colors=std::move(next);if(done)break;}
  for(unsigned r=0;r<4;++r){auto next=kernel_refine(t,colors);std::cout<<',';partition_json(next);bool done=next.size()==colors.size();colors=std::move(next);if(done)break;}
  const auto points=spanning(q,colors);std::cout<<"],\"colors\":"<<colors.size()<<",\"spanning_points\":"<<points.needed<<",\"bounded\":"<<(points.needed<=2048?"true":"false");
  if(graph&&points.needed<=2048){auto basis=canonical_basis(t,points);std::cout<<",\"basis\":";array_json(basis);std::cout<<",\"words\":";array_json(t.coefficients(basis));std::cout<<",\"checked_bliss_peak_words\":"<<d2_bliss_max_certificate_words();}
  std::cout<<"}\n";
 }
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
