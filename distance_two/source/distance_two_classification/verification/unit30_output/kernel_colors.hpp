// Exact GL-invariant refinement for alternating tensors: colored contraction kernels.
// The input classes are globally named invariants. For each v, record the full
// joint histogram of colors of x and x+v for x in ker(T(v,-,-)).
Classes kernel_refine(const Tensor&t,const Classes& input){
 std::vector<unsigned> colors(t.size);unsigned color=1;for(const auto&[sig,points]:input){for(auto v:points)colors[v]=color;++color;}
 Classes output;
 for(unsigned v=1;v<t.size;++v){
  if(t.product(v,v))throw std::runtime_error("Kernel refinement requires an alternating tensor");
  Form pivots{};for(unsigned j=0;j<t.q;++j)insert(pivots,t.slice[v][j]);
  std::vector<unsigned> basis;
  for(unsigned f=0;f<t.q;++f)if(!pivots[f]){
   unsigned x=1U<<f;for(unsigned p=0;p<t.q;++p)if(pivots[p]&&(std::popcount(pivots[p]&x)&1U))x^=1U<<p;
   if(t.product(v,x))throw std::logic_error("Independent kernel solve failed");basis.push_back(x);
  }
  std::vector<unsigned> kernel{0};for(auto b:basis){auto n=kernel.size();for(unsigned j=0;j<n;++j)kernel.push_back(kernel[j]^b);}
  if(kernel.size()!=(1U<<(t.q-t.ranks[v])))throw std::logic_error("Kernel cardinality failed");
  std::map<std::pair<unsigned,unsigned>,unsigned> histogram;
  for(auto x:kernel)++histogram[{colors[x],colors[x^v]}];
  Signature signature{colors[v]};for(auto [pair,count]:histogram){signature.push_back(pair.first);signature.push_back(pair.second);signature.push_back(count);}output[std::move(signature)].push_back(v);
 }
 return output;
}
