// Bounded positive isomorphism witness search; never certifies inequivalence.
#define main original_bounded_normalizer_main
#include "../intrinsic_normalization/normalize.cpp"
#undef main
#include <chrono>
#include "kernel_colors.hpp"
struct Search {
 const Tensor& a;const Tensor& b;unsigned q;std::vector<unsigned> ac,bc,adual,bdual,source,target,span_a{0},span_b{0};std::vector<std::vector<unsigned>> candidates;std::uint64_t nodes=0;std::chrono::steady_clock::time_point deadline;bool timed=false;
 static std::vector<Signature> dual_signatures(const std::vector<unsigned>& ids){
  unsigned size=ids.size(),count=*std::max_element(ids.begin(),ids.end());std::vector<Signature> result(size);
  for(unsigned color=1;color<=count;++color){std::vector<std::int64_t> v(size);unsigned total=0;for(unsigned x=1;x<size;++x)if(ids[x]==color){v[x]=1;++total;}walsh(v);for(unsigned f=0;f<size;++f)result[f].push_back((total-v[f])/2);}
  return result;
 }
 static Classes colors(const Tensor&t){auto c=rank_colors(t);auto p=spanning(t.q,c);if(p.needed>256)for(unsigned i=0;i<3;++i){auto n=refine(t,c);if(n.size()==c.size())break;c=std::move(n);p=spanning(t.q,c);if(p.needed<=256)break;}c=refine(t,c);for(unsigned r=0;r<4;++r){auto next=kernel_refine(t,c);bool done=next.size()==c.size();c=std::move(next);if(done)break;}return c;}
 Search(const Tensor&x,const Tensor&y):a(x),b(y),q(x.q),ac(x.size),bc(y.size),deadline(std::chrono::steady_clock::now()+std::chrono::seconds(30)){
  auto ca=colors(a),cb=colors(b);if(ca.size()!=cb.size())throw std::runtime_error("Different invariant colors");
  std::vector<std::pair<unsigned,Signature>> order;unsigned color=1;
  for(const auto&[sig,points]:ca){auto it=cb.find(sig);if(it==cb.end()||it->second.size()!=points.size())throw std::runtime_error("Different invariant class");for(auto v:points)ac[v]=color;for(auto v:it->second)bc[v]=color;++color;order.emplace_back(points.size(),sig);}
  auto da=dual_signatures(ac),db=dual_signatures(bc);std::map<Signature,unsigned> dual_ids;adual.resize(a.size);bdual.resize(b.size);
  for(unsigned f=0;f<a.size;++f){auto [it,inserted]=dual_ids.emplace(da[f],dual_ids.size());adual[f]=it->second;}
  for(unsigned f=0;f<b.size;++f){auto it=dual_ids.find(db[f]);if(it==dual_ids.end())throw std::runtime_error("Different dual invariant");bdual[f]=it->second;}
  std::sort(order.begin(),order.end());Form basis{};
  for(const auto&[size,sig]:order)for(auto v:ca.at(sig))if(insert(basis,v)){source.push_back(v);candidates.push_back(cb.at(sig));if(source.size()==q)break;}
  if(source.size()!=q)throw std::logic_error("Source basis failed");
 }
 bool visit(unsigned depth){
  if(depth==q)return true;
  if(std::chrono::steady_clock::now()>deadline){timed=true;return false;}
  const auto v=source[depth];std::vector<unsigned> constraints;
  for(unsigned i=0;i<depth;++i)for(unsigned j=i+1;j<depth;++j)constraints.push_back(std::popcount(a.product(v,source[i])&source[j])&1U);
  for(unsigned w:candidates[depth]){
   ++nodes;if((nodes&1023)==0&&std::chrono::steady_clock::now()>deadline){timed=true;return false;}
   if(std::find(span_b.begin(),span_b.end(),w)!=span_b.end())continue;
   if((std::popcount(a.product(v,v)&v)&1U)!=(std::popcount(b.product(w,w)&w)&1U))continue;
   bool ok=true;for(unsigned i=0;i<depth&&ok;++i)if((std::popcount(a.product(v,source[i])&source[i])&1U)!=(std::popcount(b.product(w,target[i])&target[i])&1U))ok=false;
   unsigned c=0;for(unsigned i=0;i<depth&&ok;++i)for(unsigned j=i+1;j<depth;++j)if(constraints[c++]!=(std::popcount(b.product(w,target[i])&target[j])&1U)){ok=false;break;}
   if(!ok)continue;
   for(unsigned i=0;i<depth;++i)if(adual[a.product(v,source[i])]!=bdual[b.product(w,target[i])]){ok=false;break;}
   if(!ok)continue;
   for(unsigned i=0;i<span_a.size();++i)if(ac[v^span_a[i]]!=bc[w^span_b[i]]){ok=false;break;}
   if(!ok)continue;
   for(unsigned i=1;i<span_a.size();++i)if(adual[a.product(v,span_a[i])]!=bdual[b.product(w,span_b[i])]){ok=false;break;}
   if(!ok)continue;
   const auto size=span_a.size();for(unsigned i=0;i<size;++i){span_a.push_back(span_a[i]^v);span_b.push_back(span_b[i]^w);}target.push_back(w);
   if(visit(depth+1))return true;
   target.pop_back();span_a.resize(size);span_b.resize(size);if(timed)return false;
  }
  return false;
 }
};
std::vector<unsigned> inverse_images(const std::vector<unsigned>& source,const std::vector<unsigned>& target){
 const unsigned q=source.size();std::vector<unsigned> answer(q);std::vector<unsigned> values(1U<<q);
 for(unsigned c=1;c<(1U<<q);++c){unsigned lo=c&-c;values[c]=values[c^lo]^target[std::countr_zero(lo)];}
 for(unsigned j=0;j<q;++j){auto pos=std::find(values.begin(),values.end(),1U<<j);if(pos==values.end())throw std::logic_error("Target basis singular");unsigned c=pos-values.begin(),v=0;for(unsigned i=0;i<q;++i)if(c>>i&1)v^=source[i];answer[j]=v;}
 return answer;
}
int main(){try{std::string line;while(std::getline(std::cin,line)){std::istringstream in(line);unsigned q;if(!(in>>q)||q!=12)throw std::runtime_error("Only intrinsic12 is audited");unsigned count=(q+q*(q-1)/2+q*(q-1)*(q-2)/6+63)/64;std::vector<Word>aw(count),bw(count);for(auto&x:aw)if(!(in>>x))throw std::runtime_error("Missing source words");for(auto&x:bw)if(!(in>>x))throw std::runtime_error("Missing target words");std::string extra;if(in>>extra)throw std::runtime_error("Trailing input");Tensor a(q,aw),b(q,bw);Search search(a,b);bool found=search.visit(0);std::cout<<"{\"q\":12,\"found\":"<<(found?"true":"false")<<",\"timed_out\":"<<(search.timed?"true":"false")<<",\"nodes\":"<<search.nodes;if(found){auto basis=inverse_images(search.source,search.target);if(a.coefficients(basis)!=bw)throw std::logic_error("Positive witness replay failed");std::cout<<",\"basis_in_source\":";array_json(basis);}std::cout<<"}\n";}}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
