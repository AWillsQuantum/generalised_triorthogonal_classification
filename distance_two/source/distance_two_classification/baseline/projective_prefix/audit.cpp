#define main prototype_raw_main
#include "raw_worker_projective.cpp"
#undef main
#include "../marked_layers/marked_code_canonical.hpp"
#include <map>

using Signature=std::map<std::vector<Mask>,std::string>;
bool has_weight_two(const utsp::LabelSpace&s,const std::vector<Mask>&rows){
 auto full=s.stabilizer_basis;for(auto v:rows)full.push_back(utsp::linear_combination(v,s.quotient_basis));full=utsp::rref_basis(full);
 for(unsigned i=0;i<s.points.size();++i)for(unsigned j=i+1;j<s.points.size();++j)
  if(!utsp::reduce_vector((Mask{1}<<i)^(Mask{1}<<j),full))return true;
 return false;
}
template<class Level>Signature signature(const utsp::LabelSpace&s,const Level&v,bool filter){
 Signature answer;
 for(unsigned i=0;i<v.representatives.size();++i){
  bool bad=has_weight_two(s,v.representatives[i]);if(bad && filter)continue;if(bad)throw std::runtime_error("Pruned output contains weight two");
  auto key=d2_layers::canonicalize_marked_code(s,v.representatives[i]).key_words;std::ostringstream weight;weight<<v.orbit_sizes[i];
  if(!answer.emplace(key,weight.str()).second)throw std::runtime_error("Repeated retained orbit");
 }
 return answer;
}
int main(){try{
 unsigned levels=0,full_orbits=0,retained_orbits=0;
 for(unsigned n=8;n<=16;n+=2){
  const auto space=label_space(n,{(Mask{1}<<n)-1});std::map<unsigned,Signature>expected;std::map<unsigned,d2_exact::ExactCount>weights;
  d2_layers::enumerate_isotropic_subspace_orbit_levels(space,n/2,[&](const auto&level){
   expected[level.dimension]=signature(space,level,true);full_orbits+=level.representatives.size();
   for(unsigned i=0;i<level.representatives.size();++i)if(!has_weight_two(space,level.representatives[i]))weights[level.dimension]+=level.orbit_sizes[i];
  },1);
  for(unsigned threads:{1U,3U})d2_projective::enumerate_isotropic_subspace_orbit_levels(space,n/2,[&](const auto&level){
   if(signature(space,level,false)!=expected[level.dimension] || level.weighted_subspace_count!=weights[level.dimension])throw std::runtime_error("Retained orbit census differs from full enumeration filtered independently");
   ++levels;retained_orbits+=level.representatives.size();
  },threads);
 }
 std::cout<<"{\"status\":\"PASS\",\"unit_check_spaces\":5,\"pruned_levels_compared\":"<<levels<<",\"full_orbits_once\":"<<full_orbits<<",\"retained_orbits_two_thread_settings\":"<<retained_orbits<<"}\n";
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
