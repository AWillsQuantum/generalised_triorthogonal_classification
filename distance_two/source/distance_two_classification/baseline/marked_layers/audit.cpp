#define main original_raw_worker_main
#include "../staged_native/raw_prefix_worker_q13.cpp"
#undef main
#include "marked_code_canonical.hpp"
#include <chrono>
#include <map>
#include <random>
#include <numeric>

using Clock=std::chrono::steady_clock;
using Signature=std::map<std::vector<Mask>,std::string>;
static std::uint64_t cases=0, full_vertices=0, selected_vertices=0, selected_edges=0;
static double old_seconds=0,new_seconds=0;
static std::map<std::vector<Mask>,std::vector<Mask>> old_to_new,new_to_old;

std::vector<std::vector<Mask>> subspaces(unsigned n) {
    std::set<std::vector<Mask>> all{{}}; std::vector<std::vector<Mask>> queue{{}};
    for (std::size_t at=0;at<queue.size();++at) {
        for (Mask v=1;v<(Mask{1}<<n);++v) {
            auto rows=queue[at];rows.push_back(v);rows=utsp::rref_basis(rows);
            if (all.insert(rows).second) queue.push_back(rows);
        }
    }
    return queue;
}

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

Mask permute(Mask v,const std::vector<unsigned>& perm){Mask w=0;for(unsigned i=0;i<perm.size();++i)w|=((v>>i)&1)<<perm[i];return w;}
void test_pair(unsigned n,const std::vector<Mask>& h,const std::vector<Mask>& logical,std::mt19937_64& rng) {
    auto [space,rows]=arbitrary_space(n,h,logical);
    auto t=Clock::now();auto full=d2_prefix::canonicalize_marked_code(space,rows);old_seconds+=std::chrono::duration<double>(Clock::now()-t).count();
    t=Clock::now();auto reduced=d2_layers::canonicalize_marked_code(space,rows);new_seconds+=std::chrono::duration<double>(Clock::now()-t).count();
    if(full.automorphism_group_order!=reduced.automorphism_group_order)throw std::runtime_error("group order differs");
    auto a=old_to_new.emplace(full.key_words,reduced.key_words),b=new_to_old.emplace(reduced.key_words,full.key_words);
    if(a.first->second!=reduced.key_words || b.first->second!=full.key_words)throw std::runtime_error("canonical equivalence relation differs");
    std::vector<unsigned> p(n);std::iota(p.begin(),p.end(),0);std::shuffle(p.begin(),p.end(),rng);
    std::vector<Mask> hp,lp;for(auto v:h)hp.push_back(permute(v,p));for(auto v:logical)lp.push_back(permute(v,p));
    auto [sp,rp]=arbitrary_space(n,hp,lp);
    auto f2=d2_prefix::canonicalize_marked_code(sp,rp);auto r2=d2_layers::canonicalize_marked_code(sp,rp);
    if(f2.key_words!=full.key_words || r2.key_words!=reduced.key_words || f2.automorphism_group_order!=r2.automorphism_group_order)throw std::runtime_error("coordinate permutation invariance failed");
    ++cases;full_vertices+=Mask{1}<<(h.size()+logical.size());selected_vertices+=reduced.selected_word_vertices;selected_edges+=reduced.selected_incidence_edges;
}

template<class Level> Signature signature(const utsp::LabelSpace& s,const Level& level){
 Signature result;d2_exact::ExactCount sum=0;
 for(unsigned i=0;i<level.representatives.size();++i){auto canonical=d2_prefix::canonicalize_marked_code(s,level.representatives[i]);std::ostringstream o;o<<level.orbit_sizes[i];if(!result.emplace(canonical.key_words,o.str()).second)throw std::runtime_error("duplicate orbit");sum+=level.orbit_sizes[i];}
 if(sum!=level.weighted_subspace_count)throw std::runtime_error("weighted sum mismatch");return result;
}

int main(int argc,char**argv){try{
 std::mt19937_64 rng(0x25c0de);
 if(argc>1 && std::string(argv[1])=="records") {
  unsigned n,r,q;
  while(std::cin>>n>>r>>q) {
   std::vector<Mask>h(r),l(q);for(auto&v:h)std::cin>>v;for(auto&v:l)std::cin>>v;
   auto [s,rows]=arbitrary_space(n,h,l);
   auto full=d2_prefix::canonicalize_marked_code(s,rows);
   auto small=d2_layers::canonicalize_marked_code(s,rows);
   if(full.automorphism_group_order!=small.automorphism_group_order)throw std::runtime_error("record group order differs");
   std::cout<<"{\"full_key\":";list(full.key_words);std::cout<<",\"layers_key\":";list(small.key_words);
   std::cout<<",\"group_order\":"<<full.automorphism_group_order<<",\"full_word_vertices\":"<<(Mask{1}<<(r+q))<<",\"selected_word_vertices\":"<<small.selected_word_vertices<<",\"selected_incidence_edges\":"<<small.selected_incidence_edges<<"}\n";
  }
 }
 if(argc==1 || std::string(argv[1])=="canonical") {
  for(unsigned n=1;n<=4;++n)for(const auto&r:subspaces(n))for(const auto&hc:subspaces(r.size())){
   std::vector<Mask> h;for(auto c:hc)h.push_back(utsp::linear_combination(c,r));h=utsp::rref_basis(h);auto b=h;std::vector<Mask> logical;for(auto v:r){v=utsp::reduce_vector(v,utsp::rref_basis(b));if(v){logical.push_back(v);b.push_back(v);}}
   test_pair(n,h,logical,rng);
  }
  for(unsigned trial=0;trial<180;++trial){unsigned n=8+trial%21,r=trial%5,q=std::min<unsigned>(n-r,(trial*7)%11);std::vector<Mask> h,l,b;
   for(unsigned j=0;j<r+q;++j){Mask v;do{v=(rng()&((Mask{1}<<n)-1));v=utsp::reduce_vector(v,utsp::rref_basis(b));}while(!v);b.push_back(v);(j<r?h:l).push_back(v);}test_pair(n,h,l,rng);}
  std::cout<<"{\"mode\":\"canonical\",\"status\":\"PASS\",\"cases\":"<<cases<<",\"distinct_classes\":"<<old_to_new.size()<<",\"full_word_vertices\":"<<full_vertices<<",\"selected_word_vertices\":"<<selected_vertices<<",\"selected_incidence_edges\":"<<selected_edges<<",\"full_seconds\":"<<old_seconds<<",\"layers_seconds\":"<<new_seconds<<"}\n";
 }
 if(argc>1 && std::string(argv[1])=="prefix"){
  struct Case{unsigned n,q,threads;std::vector<Mask>h;};std::vector<Case>tests{{8,6,1,{255}},{10,5,1,{1023}},{12,5,1,{3855,4080}},{16,5,1,{61455,61680,65280}},{16,4,3,{52239,61680,65280}},{20,4,3,{577344,314559,153336,103879,16191}},{22,3,1,{4194303}},{22,3,3,{2461263,1398451,842556,246768,16368}}};
  unsigned levels=0,orbits=0;double full_time=0,layer_time=0;
  for(const auto&x:tests){auto s=label_space(x.n,x.h);std::map<unsigned,Signature>expected;std::map<unsigned,std::string>weights;auto t=Clock::now();
   d2_prefix::enumerate_isotropic_subspace_orbit_levels(s,x.q,[&](const auto&v){expected[v.dimension]=signature(s,v);std::ostringstream o;o<<v.weighted_subspace_count;weights[v.dimension]=o.str();},x.threads);full_time+=std::chrono::duration<double>(Clock::now()-t).count();t=Clock::now();
   d2_layers::enumerate_isotropic_subspace_orbit_levels(s,x.q,[&](const auto&v){std::ostringstream o;o<<v.weighted_subspace_count;if(signature(s,v)!=expected.at(v.dimension)||o.str()!=weights.at(v.dimension))throw std::runtime_error("prefix orbit partition differs");++levels;orbits+=v.representatives.size();},x.threads);layer_time+=std::chrono::duration<double>(Clock::now()-t).count();
   std::cerr<<"checked n="<<x.n<<" q="<<x.q<<" threads="<<x.threads<<'\n';
  }
  std::cout<<"{\"mode\":\"prefix\",\"status\":\"PASS\",\"check_spaces\":"<<tests.size()<<",\"levels\":"<<levels<<",\"orbits\":"<<orbits<<",\"full_seconds_with_verification\":"<<full_time<<",\"layers_seconds_with_verification\":"<<layer_time<<"}\n";
 }
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
