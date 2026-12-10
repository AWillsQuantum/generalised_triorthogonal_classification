// Search for explicit quotient equivalences with two selected marked points.
// The chosen input representatives need not be invariant: equality is certified
// afterward by independently replaying the two returned invertible bases.
#define main d2_original_normalizer_main
#include "normalize.cpp"
#undef main
int main(int argc,char**argv) {
 try {
  const bool only=argc==2 && std::string(argv[1])=="--select-only";
  std::string line;
  while(std::getline(std::cin,line)) {
   std::istringstream in(line);unsigned q;Word word;std::vector<Word> words;
   if(!(in>>q)||q<2||q>16)throw std::runtime_error("Bad dimension");
   while(in>>word)words.push_back(word);if(!in.eof())throw std::runtime_error("Trailing data");
   Tensor t(q,words);auto colors=rank_colors(t);auto selected=spanning(q,colors);
   if(selected.needed>256)for(unsigned round=0;round<3;++round){
    auto next=refine(t,colors);if(next.size()==colors.size())break;
    colors=std::move(next);selected=spanning(q,colors);if(selected.needed<=256)break;
   }
   colors=refine(t,colors);auto rare=colors.end();
   for(auto it=colors.begin();it!=colors.end();++it)if(it->second.size()>1&&
       (rare==colors.end()||it->second.size()<rare->second.size()))rare=it;
   if(rare==colors.end())throw std::runtime_error("No rare class");
   const unsigned a=rare->second[0]; unsigned b=0; Form small_span{}; for(auto v:rare->second)insert(small_span,v); std::vector<Classes::const_iterator> ordered; for(auto it=colors.begin();it!=colors.end();++it)ordered.push_back(it); std::sort(ordered.begin(),ordered.end(),[](auto x,auto y){return x->second.size()!=y->second.size()?x->second.size()<y->second.size():x->first<y->first;}); for(auto it:ordered){for(auto v:it->second){auto trial=small_span;if(insert(trial,v)){b=v;break;}}if(b)break;} if(!b)throw std::runtime_error("No outside point");
   std::vector<unsigned> ids(t.size);unsigned color=0;
   for(const auto&[sig,points]:colors){for(auto v:points)ids[v]=color;++color;}
   Classes pointed;
   for(unsigned v=1;v<t.size;++v){
    Signature sig{ids[v],v==a,v==b,t.ranks[v^a],t.ranks[v^b],t.ranks[v^a^b],t.product(a,v)==0,t.product(b,v)==0};
    pointed[sig].push_back(v);
   }
   auto points=spanning(q,pointed);unsigned rounds=0;
   while(points.needed>256&&rounds<6){auto next=refine(t,pointed);if(next.size()==pointed.size())break;
    pointed=std::move(next);++rounds;points=spanning(q,pointed);}
   std::cout<<"{\"q\":"<<q<<",\"point_a\":"<<a<<",\"point_b\":"<<b<<",\"primal_points\":"<<points.needed<<",\"rounds\":"<<rounds;
   if(!only&&points.needed<=1024){auto basis=canonical_basis(t,points);std::cout<<",\"basis\":";array_json(basis);std::cout<<",\"words\":";array_json(t.coefficients(basis));}
   std::cout<<"}\n";
  }
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}
}
