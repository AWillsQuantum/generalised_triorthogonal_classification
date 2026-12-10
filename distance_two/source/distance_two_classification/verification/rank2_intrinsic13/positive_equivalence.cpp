// Positive witnesses only: a failed bounded search is NOT inequivalence.
#define main original_normalizer_unused_main
#include "normalize_pinned.cpp"
#undef main
#include "kernel_general.hpp"
#include <chrono>

struct Coloring { Classes parts; std::vector<unsigned> color; unsigned characteristic; };
Coloring coloring(const Tensor& t) {
 unsigned z=0,found=0; Form b{};unsigned br=0;
 for(unsigned i=0;i<t.q;++i){br+=insert(b,t.product(1U<<i,1U<<i));if(std::popcount(t.product(1U<<i,1U<<i)&(1U<<i))&1U)throw std::runtime_error("Odd tensor");}
 if(br!=2)throw std::runtime_error("Require bilinear rank two");
 for(unsigned v=1;v<t.size;++v){bool ok=true;for(unsigned i=0;i<t.q;++i)if(t.slice[v][i]!=t.product(1U<<i,1U<<i)){ok=false;break;}if(ok){z=v;++found;}}
 if(found!=1||t.product(z,z))throw std::runtime_error("Characteristic vector");
 Classes c;for(unsigned v=1;v<t.size;++v)c[{t.ranks[v],unsigned(t.product(v,v)!=0),unsigned(v==z)}].push_back(v);
 for(unsigned i=0;i<3;++i){auto n=refine(t,c);bool done=n.size()==c.size();c=std::move(n);if(done)break;}
 for(unsigned i=0;i<4;++i){auto n=kernel_refine(t,c);bool done=n.size()==c.size();c=std::move(n);if(done)break;}
 std::vector<unsigned> labels(t.size);unsigned j=1;for(auto&[sig,vs]:c){for(unsigned v:vs)labels[v]=j;++j;}
 return {std::move(c),std::move(labels),z};
}
unsigned bit(unsigned x){return std::popcount(x)&1U;}
struct Search {
 const Tensor& a;const Tensor& b;Coloring ca,cb;
 std::vector<unsigned> ab,bb,as{0},bs{0};
 std::vector<std::vector<unsigned>> bycolor;
 std::uint64_t nodes=0,limit;std::chrono::steady_clock::time_point deadline;
 bool exhausted=false;
 Search(const Tensor&x,const Tensor&y,std::uint64_t l,double seconds):a(x),b(y),ca(coloring(x)),cb(coloring(y)),limit(l),deadline(std::chrono::steady_clock::now()+std::chrono::milliseconds((long long)(seconds*1000))) {
  bycolor.resize(cb.parts.size()+1);for(unsigned v=1;v<b.size;++v)bycolor[cb.color[v]].push_back(v);
 }
 bool same_descriptor(){if(ca.parts.size()!=cb.parts.size())return false;auto i=ca.parts.begin(),j=cb.parts.begin();for(;i!=ca.parts.end();++i,++j)if(i->first!=j->first||i->second.size()!=j->second.size())return false;return true;}
 bool compatible(unsigned u,unsigned v){
  for(unsigned i=0;i<as.size();++i)if(ca.color[u^as[i]]!=cb.color[v^bs[i]])return false;
  for(unsigned i=0;i<ab.size();++i)for(unsigned j=i;j<ab.size();++j)if(bit(a.product(ab[i],ab[j])&u)!=bit(b.product(bb[i],bb[j])&v))return false;
  // Any primal isometry induces a single invertible dual map. Enforce every
  // linear relation between contractions, including ones not visible on the
  // current primal span; this is necessary even before a full basis is mapped.
  Form source{},target{},target_span{};
  auto add=[&](unsigned x,unsigned y){while(x){auto p=std::bit_width(x)-1;if(source[p]){x^=source[p];y^=target[p];}else{if(!insert(target_span,y))return false;source[p]=x;target[p]=y;return true;}}return y==0;};
  for(unsigned i=0;i<=ab.size();++i)for(unsigned j=i;j<=ab.size();++j){unsigned x=i==ab.size()?u:ab[i],y=j==ab.size()?u:ab[j],xx=i==bb.size()?v:bb[i],yy=j==bb.size()?v:bb[j];if(!add(a.product(x,y),b.product(xx,yy)))return false;}
  return true;
 }
 void push(unsigned u,unsigned v){ab.push_back(u);bb.push_back(v);const auto n=as.size();for(unsigned i=0;i<n;++i){as.push_back(as[i]^u);bs.push_back(bs[i]^v);}}
 void pop(){ab.pop_back();bb.pop_back();as.resize(as.size()/2);bs.resize(bs.size()/2);}
 bool recurse(){
  if(ab.size()==a.q)return true;
  if(nodes>=limit||std::chrono::steady_clock::now()>deadline){exhausted=true;return false;}
  Form span{};for(auto v:ab)insert(span,v);
  // An invariantly rare next vector gives small explicit candidate lists.  At
  // equal class sizes prefer larger contraction rank, then arbitrary coordinates.
  unsigned u=0;std::tuple<unsigned,unsigned,unsigned> best{~0U,~0U,~0U};
  Form contractions{};for(auto x:ab)for(auto y:ab)insert(contractions,a.product(x,y));
  for(unsigned x=1;x<a.size;++x){auto trial=span;if(!insert(trial,x))continue;auto next=contractions;unsigned added=insert(next,a.product(x,x));for(auto y:ab)added+=insert(next,a.product(x,y));
   auto score=ab.size()==1?std::tuple{a.q-a.ranks[x],unsigned(bycolor[ca.color[x]].size()),0U}:std::tuple{a.q-added,unsigned(bycolor[ca.color[x]].size()),a.q-a.ranks[x]};if(score<best){best=score;u=x;}}
  if(!u)throw std::logic_error("No basis extension");
  for(auto v:bycolor[ca.color[u]]){
   if(++nodes>=limit||(nodes%1024==0&&std::chrono::steady_clock::now()>deadline)){exhausted=true;return false;}
   if(!compatible(u,v))continue;push(u,v);if(recurse())return true;pop();if(exhausted)return false;
  }
  return false;
 }
};
int main(int argc,char**argv){try{
 double seconds=argc>1?std::stod(argv[1]):30;std::uint64_t limit=argc>2?std::stoull(argv[2]):5000000;
 std::string x,y;while(std::getline(std::cin,x)){if(!std::getline(std::cin,y))throw std::runtime_error("Require pairs of tensors");
  auto read=[](const std::string&s){std::istringstream in(s);unsigned q;Word w;std::vector<Word>words;if(!(in>>q)||q!=13)throw std::runtime_error("Require q13");while(in>>w)words.push_back(w);if(!in.eof())throw std::runtime_error("Malformed words");return Tensor(q,words);};
  auto a=read(x),b=read(y);Search search(a,b,limit,seconds);bool same=search.same_descriptor(),ok=false;if(same){search.push(search.ca.characteristic,search.cb.characteristic);ok=search.recurse();}
  std::cout<<"{\"equivalent\":"<<(ok?"true":"false")<<",\"descriptor_equal\":"<<(same?"true":"false")<<",\"search_exhausted\":"<<(search.exhausted?"true":"false")<<",\"nodes\":"<<search.nodes;
  if(ok){if(a.coefficients(search.ab)!=b.coefficients(search.bb))throw std::logic_error("Full tensor replay failed");std::cout<<",\"source_basis\":";array_json(search.ab);std::cout<<",\"target_basis\":";array_json(search.bb);std::cout<<",\"words\":";array_json(a.coefficients(search.ab));}
  std::cout<<"}\n";
 }
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
