// Independent full-word marked-code key for cross-campaign equivalence audits.
#include "../../baseline/prefix_native/marked_code_canonical.hpp"
#include <array>
#include <bit>
#include <iostream>
#include <stdexcept>
using utsp::Mask;
std::pair<utsp::LabelSpace,std::vector<Mask>> arbitrary_space(
        unsigned n,const std::vector<Mask>& h,const std::vector<Mask>& logical) {
    utsp::LabelSpace s;s.stabilizer_basis=utsp::rref_basis(h);s.coordinate_masks=s.stabilizer_basis;s.ambient_dimension=h.size();
    for (unsigned j=0;j<n;++j) {Mask p=0;for(unsigned i=0;i<h.size();++i)p|=((h[i]>>j)&1)<<i;s.points.push_back(p);}
    auto basis=s.stabilizer_basis;
    for(unsigned j=0;j<n;++j) {
        auto v=utsp::reduce_vector(Mask{1}<<j,utsp::rref_basis(basis));
        if(v){s.quotient_basis.push_back(v);basis.push_back(v);}
    }
    std::array<Mask,64> pivots{},coords{};
    for(unsigned i=0;i<basis.size();++i){Mask v=basis[i],c=Mask{1}<<i;while(v){unsigned p=63-std::countl_zero(v);if(pivots[p]){v^=pivots[p];c^=coords[p];}else{pivots[p]=v;coords[p]=c;break;}}}
    std::vector<Mask> rows;
    for(Mask v:logical){Mask c=0;while(v){unsigned p=63-std::countl_zero(v);if(!pivots[p])throw std::runtime_error("bad ambient basis");v^=pivots[p];c^=coords[p];}rows.push_back(c>>h.size());}
    return {s,utsp::rref_basis(rows)};
}

int main(){try{
 unsigned n,r,k;
 while(std::cin>>n>>r>>k){
  if(!n || n>32 || !r || !k || r+k>16 || r+k>n)throw std::runtime_error("Flag outside supported scope");
  std::vector<Mask>h(r),l(k),all;
  for(auto&v:h)if(!(std::cin>>v))throw std::runtime_error("Truncated check rows");
  for(auto&v:l)if(!(std::cin>>v))throw std::runtime_error("Truncated logical rows");
  all=h;all.insert(all.end(),l.begin(),l.end());
  for(auto v:all)if(v>>n)throw std::runtime_error("Row exceeds physical length");
  if(utsp::gf2_rank(all)!=r+k)throw std::runtime_error("Dependent flag basis");
  auto [s,rows]=arbitrary_space(n,h,l);
  auto form=d2_prefix::canonicalize_marked_code(s,rows);
  std::cout<<"{\"key_words\":[";
  for(unsigned i=0;i<form.key_words.size();++i)std::cout<<(i?",":"")<<form.key_words[i];
  std::cout<<"],\"automorphism_group_order\":"<<form.automorphism_group_order<<"}\n";
 }
 if(!std::cin.eof())throw std::runtime_error("Invalid flag header");
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
