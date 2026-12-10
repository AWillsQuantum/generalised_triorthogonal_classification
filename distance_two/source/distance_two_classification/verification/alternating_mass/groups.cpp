// Independent faithful graph for exact stabilizer orders of alternating 3-forms.
#include <bliss/graph.hh>
#include <bliss/stats.hh>
#include <gmp.h>
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <sstream>
#include <stdexcept>
#include <vector>

using Word=std::uint64_t;
struct Tensor {
  unsigned q,size;
  std::vector<std::vector<unsigned>> form;
  Tensor(unsigned dim,const std::vector<Word>& words):q(dim),size(1U<<q),form(size,std::vector<unsigned>(size)) {
    unsigned count=q+q*(q-1)/2+q*(q-1)*(q-2)/6;
    if(q<3||q>9||words.size()!=(count+63)/64||(count%64&&words.back()>>(count%64)))throw std::runtime_error("bad dimensions/words");
    unsigned pos=0;
    auto get=[&]{unsigned i=pos++;return (words[i/64]>>(i%64))&1;};
    for(unsigned i=0;i<q;++i) {
      if(get())throw std::runtime_error("nonalternating diagonal");
      for(unsigned a=0;a<i;++a)if(get())throw std::runtime_error("nonalternating pair");
      for(unsigned a=0;a<i;++a)for(unsigned b=a+1;b<i;++b)if(get()) {
        std::array<unsigned,3> v{a,b,i};
        do{form[1U<<v[0]][1U<<v[1]]|=1U<<v[2];}while(std::next_permutation(v.begin(),v.end()));
      }
    }
    for(unsigned x=1;x<size;++x)for(unsigned y=1;y<size;++y) {
      if(x&(x-1))form[x][y]=form[x&(x-1)][y]^form[x&-x][y];
      else if(y&(y-1))form[x][y]=form[x][y&(y-1)]^form[x][y&-y];
    }
    for(unsigned x=1;x<size;++x)if(std::all_of(form[x].begin(),form[x].end(),[](unsigned f){return f==0;}))throw std::runtime_error("nonzero radical");
  }
  std::vector<Word> coefficients(const std::vector<unsigned>& basis)const {
    std::vector<Word> result;unsigned bit=0;
    auto put=[&](unsigned a,unsigned b,unsigned c){if(bit%64==0)result.push_back(0);result.back()|=Word(std::popcount(form[a][b]&c)%2)<<(bit++%64);};
    for(unsigned i=0;i<q;++i){put(basis[i],basis[i],basis[i]);for(unsigned a=0;a<i;++a)put(basis[i],basis[a],basis[a]);for(unsigned a=0;a<i;++a)for(unsigned b=a+1;b<i;++b)put(basis[i],basis[a],basis[b]);}
    return result;
  }
};
struct Context{unsigned q,size;std::vector<unsigned> primal;std::vector<std::vector<unsigned>> generators;};
void automorphism(void* pointer,unsigned n,const unsigned* p) {
  auto& c=*static_cast<Context*>(pointer);std::vector<unsigned> basis;
  // Primal vertices were inserted in vector order and occupy [0,2^q-2].
  for(unsigned i=0;i<c.q;++i){unsigned v=p[c.primal[1U<<i]];if(v>=c.size-1)throw std::runtime_error("primal color violated");basis.push_back(v+1);}
  for(unsigned x=1;x<c.size;++x){unsigned y=0;for(unsigned i=0;i<c.q;++i)if(x>>i&1)y^=basis[i];if(p[c.primal[x]]!=c.primal[y])throw std::runtime_error("nonlinear graph automorphism");}
  c.generators.push_back(basis);
}
template<class T>void array(const std::vector<T>& x){std::cout<<'[';for(unsigned i=0;i<x.size();++i){if(i)std::cout<<',';std::cout<<x[i];}std::cout<<']';}
int main(){try{
  std::string line;while(std::getline(std::cin,line)){
    if(line.empty())continue;std::istringstream in(line);unsigned q;in>>q;std::vector<Word> words;Word word;while(in>>word)words.push_back(word);
    Tensor t(q,words);bliss::Graph graph;Context c{q,t.size,std::vector<unsigned>(t.size),{}};std::vector<unsigned> dual(t.size);
    for(unsigned x=1;x<t.size;++x)c.primal[x]=graph.add_vertex(0);
    dual[0]=graph.add_vertex(2);for(unsigned f=1;f<t.size;++f)dual[f]=graph.add_vertex(1);
    for(unsigned x=1;x<t.size;++x)for(unsigned f=1;f<t.size;++f)if(std::popcount(x&f)%2)graph.add_edge(c.primal[x],dual[f]);
    // One uniquely determined vertex per unordered distinct pair. Alternating
    // diagonal contractions are identically zero, so no diagonal gadget needed.
    for(unsigned a=1;a<t.size;++a)for(unsigned b=a+1;b<t.size;++b){unsigned v=graph.add_vertex(3);graph.add_edge(v,c.primal[a]);graph.add_edge(v,c.primal[b]);graph.add_edge(v,dual[t.form[a][b]]);}
    graph.set_splitting_heuristic(bliss::Graph::shs_fsm);bliss::Stats stats;
    auto labeling=graph.canonical_form(stats,[&](unsigned n,const unsigned* p){automorphism(&c,n,p);});
    std::vector<unsigned> ordered(t.size-1);std::iota(ordered.begin(),ordered.end(),1);
    std::sort(ordered.begin(),ordered.end(),[&](unsigned a,unsigned b){return labeling[c.primal[a]]<labeling[c.primal[b]];});
    std::array<unsigned,9> pivot{};std::vector<unsigned> basis;
    for(unsigned x:ordered){unsigned v=x;while(v){unsigned h=std::bit_width(v)-1;if(!pivot[h]){pivot[h]=v;basis.push_back(x);break;}v^=pivot[h];}if(basis.size()==q)break;}
    mpz_t order;mpz_init(order);stats.get_group_size().get(order);std::vector<char> digits(mpz_sizeinbase(order,10)+2);mpz_get_str(digits.data(),10,order);mpz_clear(order);
    std::cout<<"{\"q\":"<<q<<",\"group_order\":"<<digits.data()<<",\"basis\":";array(basis);std::cout<<",\"words\":";array(t.coefficients(basis));std::cout<<",\"generators\":[";
    for(unsigned i=0;i<c.generators.size();++i){if(i)std::cout<<',';array(c.generators[i]);}
    std::cout<<"]}\n"<<std::flush;
  }
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
