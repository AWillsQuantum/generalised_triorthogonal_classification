// Exact simultaneous action on right target cosets, q<=6.
#include <algorithm>
#include <bit>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <unordered_map>
#include <vector>
using U=std::uint64_t;
unsigned q;
unsigned row(U A,unsigned i){return (A>>((q-1-i)*q))&((1U<<q)-1);}
U pack(const std::vector<unsigned>& rows){U x=0;for(auto r:rows)x=(x<<q)|r;return x;}
unsigned image(U A,unsigned x){unsigned y=0;while(x){auto i=std::countr_zero(x);y^=row(A,i);x&=x-1;}return y;}
U compose(U A,U B){U C=0;for(unsigned i=0;i<q;i++)C=(C<<q)|image(B,row(A,i));return C;}
unsigned dot(unsigned a,unsigned b){unsigned x=0;for(unsigned i=0;i<q;i+=2)x^=((a>>i&1)&(b>>(i+1)&1))^((a>>(i+1)&1)&(b>>i&1));return x;}
void generate(std::vector<unsigned>& basis,const std::vector<unsigned>& space,std::vector<U>& group){
 if(basis.size()==q){group.push_back(pack(basis));return;}
 for(auto a:space)for(auto b:space)if(dot(a,b)){
  std::vector<unsigned> next;for(auto c:space)if(!dot(c,a)&&!dot(c,b))next.push_back(c);
  basis.push_back(a);basis.push_back(b);generate(basis,next,group);basis.pop_back();basis.pop_back();
 }
}
struct Cosets{std::vector<unsigned> labels,representatives;};
Cosets cosets(const std::vector<U>& group,const std::unordered_map<U,unsigned>& lookup,const std::vector<U>& generators,unsigned order){
 Cosets c;c.labels.assign(group.size(),unsigned(-1));
 std::vector<std::vector<unsigned>> tables;for(auto g:generators){std::vector<unsigned> t(1U<<q);for(unsigned x=0;x<t.size();x++)t[x]=image(g,x);tables.push_back(std::move(t));}
 std::vector<unsigned> queue;
 for(unsigned first=0;first<group.size();first++){
  if(c.labels[first]!=unsigned(-1))continue;
  unsigned label=c.representatives.size();c.representatives.push_back(first);queue.clear();queue.push_back(first);c.labels[first]=label;
  for(unsigned next=0;next<queue.size();next++)for(const auto& t:tables){
   U A=group[queue[next]],B=0;for(unsigned i=0;i<q;i++)B=(B<<q)|t[row(A,i)];auto found=lookup.find(B);if(found==lookup.end())throw std::runtime_error("Non-group target action");auto j=found->second;
   if(c.labels[j]==unsigned(-1)){c.labels[j]=label;queue.push_back(j);}else if(c.labels[j]!=label)throw std::runtime_error("Overlapping right cosets");
  }
  if(queue.size()!=order)throw std::runtime_error("Exact target image order disagrees");
 }
 if(U(c.representatives.size())*order!=group.size())throw std::runtime_error("Incomplete coset cover");return c;
}
void print_matrix(U A){std::cout<<'[';for(unsigned i=0;i<q;i++){if(i)std::cout<<',';std::cout<<row(A,i);}std::cout<<']';}
int main(){try{
 if(!(std::cin>>q)||q<2||q>6||q%2)throw std::runtime_error("q must be2,4,6");
 std::vector<U> generators[3];unsigned orders[3];
 for(unsigned side=0;side<3;side++){
  unsigned count;if(!(std::cin>>orders[side]>>count)||!orders[side]||count>1000)throw std::runtime_error("Bad group header");
  for(unsigned j=0;j<count;j++){
   std::vector<unsigned> rows(q);for(auto& r:rows)if(!(std::cin>>r)||r>=(1U<<q))throw std::runtime_error("Invalid matrix");
   for(unsigned i=0;i<q;i++)for(unsigned k=0;k<q;k++)if(dot(rows[i],rows[k])!=unsigned(i/2==k/2&&i!=k))throw std::runtime_error("Nonsymplectic generator");generators[side].push_back(pack(rows));
  }
 }
 std::string extra;if(std::cin>>extra)throw std::runtime_error("Trailing input");
 std::vector<unsigned> basis,space;for(unsigned i=1;i<(1U<<q);i++)space.push_back(i);std::vector<U> group;generate(basis,space,group);std::sort(group.begin(),group.end());
 U expected=q==2?6:q==4?720:1451520;if(group.size()!=expected||std::adjacent_find(group.begin(),group.end())!=group.end())throw std::runtime_error("Bad symplectic group generation");
 std::unordered_map<U,unsigned> lookup;lookup.reserve(group.size()*2);for(unsigned i=0;i<group.size();i++)lookup.emplace(group[i],i);
 auto second=cosets(group,lookup,generators[1],orders[1]),third=cosets(group,lookup,generators[2],orders[2]);
 std::vector<std::vector<unsigned>> p2,p3;
 for(auto g:generators[0]){
  std::vector<unsigned> a,b;for(auto r:second.representatives)a.push_back(second.labels.at(lookup.at(compose(g,group[r]))));for(auto r:third.representatives)b.push_back(third.labels.at(lookup.at(compose(g,group[r]))));
  auto check=[](std::vector<unsigned> p){std::sort(p.begin(),p.end());for(unsigned i=0;i<p.size();i++)if(p[i]!=i)throw std::runtime_error("Source action is not permutation");};check(a);check(b);p2.push_back(std::move(a));p3.push_back(std::move(b));
 }
 U count=U(second.representatives.size())*third.representatives.size();if(count>250000000)throw std::runtime_error("Finite pair memory bound exceeded");
 std::vector<U> seen((count+63)/64);std::vector<unsigned> queue;U total=0;unsigned width=third.representatives.size(),reps=0;
 std::cout<<"{\"q\":"<<q<<",\"group_order\":"<<expected<<",\"target_coset_counts\":["<<second.representatives.size()<<','<<third.representatives.size()<<"],\"representatives\":[";
 for(unsigned first=0;first<count;first++){
  if(seen[first/64]>>(first%64)&1)continue;seen[first/64]|=U(1)<<(first%64);queue.clear();queue.push_back(first);
  for(unsigned next=0;next<queue.size();next++){unsigned x=queue[next],a=x/width,b=x%width;for(unsigned g=0;g<p2.size();g++){unsigned y=p2[g][a]*width+p3[g][b];if(!(seen[y/64]>>(y%64)&1)){seen[y/64]|=U(1)<<(y%64);queue.push_back(y);}}}
  U weight=U(queue.size())*orders[1]*orders[2];total+=weight;if(reps++)std::cout<<',';std::cout<<"{\"first\":";print_matrix(group[second.representatives[first/width]]);std::cout<<",\"second\":";print_matrix(group[third.representatives[first%width]]);std::cout<<",\"labelled_pairs\":"<<weight<<'}';
 }
 if(total!=expected*expected)throw std::runtime_error("Pair mass disagreement");std::cout<<"],\"pair_count\":"<<total<<"}\n";
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
