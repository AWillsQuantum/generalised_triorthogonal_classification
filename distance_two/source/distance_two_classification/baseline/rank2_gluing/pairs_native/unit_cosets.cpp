// Symplectic cosets of S_(q+2) via the exact weight-two configuration, q=6,8.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
using U=std::uint64_t;using Big=unsigned __int128;using Set=std::array<U,4>;
unsigned q;
unsigned row(U A,unsigned i){return(A>>((q-1-i)*q))&((1U<<q)-1);}
U pack(const std::vector<unsigned>& rows){U A=0;for(auto x:rows)A=(A<<q)|x;return A;}
unsigned image(U A,unsigned x){unsigned y=0;while(x){auto i=std::countr_zero(x);y^=row(A,i);x&=x-1;}return y;}
U compose(U A,U B){U C=0;for(unsigned i=0;i<q;i++)C=(C<<q)|image(B,row(A,i));return C;}
unsigned dot(unsigned a,unsigned b){return std::popcount((((a&85U)<<1)|((a>>1)&85U))&b)&1U;}
U inverse(U A){std::vector<unsigned> inv(1U<<q),rows;for(unsigned x=0;x<inv.size();x++)inv[image(A,x)]=x;for(unsigned i=0;i<q;i++)rows.push_back(inv[1U<<i]);U B=pack(rows);for(unsigned i=0;i<q;i++)if(image(B,image(A,1U<<i))!=(1U<<i))throw std::runtime_error("Inverse failed");return B;}
struct Hash{std::size_t operator()(const Set& s)const{std::size_t h=1469598103934665603ULL;for(auto x:s){h^=x;h*=1099511628211ULL;}return h;}};
Set transform(const Set& s,U A){Set out{};for(unsigned w=0;w<4;w++){U bits=s[w];while(bits){unsigned bit=std::countr_zero(bits),x=64*w+bit,y=image(A,x);out[y/64]|=U(1)<<(y%64);bits&=bits-1;}}return out;}
Set transvection(const Set& s,unsigned v){Set out{};for(unsigned w=0;w<4;w++){U bits=s[w];while(bits){unsigned bit=std::countr_zero(bits),x=64*w+bit,y=x^(dot(x,v)?v:0);out[y/64]|=U(1)<<(y%64);bits&=bits-1;}}return out;}
void print(U A){std::cout<<'[';for(unsigned i=0;i<q;i++){if(i)std::cout<<',';std::cout<<row(A,i);}std::cout<<']';}
std::string decimal(Big x){if(!x)return"0";std::string s;while(x){s.push_back('0'+x%10);x/=10;}std::reverse(s.begin(),s.end());return s;}
int main(){try{
 unsigned n,gcount,pointcount;U order;if(!(std::cin>>q>>n>>order>>gcount)||(q!=6&&q!=8)||n!=q+2||gcount>1000)throw std::runtime_error("Bad dimensions");
 U fact=1;for(unsigned i=2;i<=n;i++)fact*=i;if(order!=fact)throw std::runtime_error("Wrong S_n image order");
 std::vector<U> gens;for(unsigned j=0;j<gcount;j++){std::vector<unsigned> rows(q);for(auto& r:rows)if(!(std::cin>>r)||r>=(1U<<q))throw std::runtime_error("Bad matrix");for(unsigned a=0;a<q;a++)for(unsigned b=0;b<q;b++)if(dot(rows[a],rows[b])!=unsigned(a/2==b/2&&a!=b))throw std::runtime_error("Nonsymplectic action");gens.push_back(pack(rows));}
 if(!(std::cin>>pointcount)||pointcount!=n*(n-1)/2)throw std::runtime_error("Bad configuration cardinality");Set initial{};for(unsigned i=0;i<pointcount;i++){unsigned x;if(!(std::cin>>x)||!x||x>=(1U<<q)||(initial[x/64]>>(x%64)&1))throw std::runtime_error("Bad initial point");initial[x/64]|=U(1)<<(x%64);}std::string extra;if(std::cin>>extra)throw std::runtime_error("Trailing input");
 for(auto g:gens)if(transform(initial,g)!=initial)throw std::runtime_error("S_n generator does not preserve weight-two set");
 U sp=U(1)<<((q/2)*(q/2));for(unsigned i=1;i<=q/2;i++)sp*=((U(1)<<(2*i))-1);if(sp%order)throw std::runtime_error("Bad group index");unsigned expected=sp/order;
 std::vector<unsigned> identity;for(unsigned i=0;i<q;i++)identity.push_back(1U<<i);std::vector<Set> configs{initial};std::vector<U> maps{pack(identity)};std::unordered_map<Set,unsigned,Hash> lookup;lookup.reserve(expected*2);lookup.emplace(initial,0);
 for(unsigned next=0;next<configs.size();next++)for(unsigned v=1;v<(1U<<q);v++){
  auto value=transvection(configs[next],v);if(lookup.contains(value))continue;
  unsigned id=configs.size();lookup.emplace(value,id);configs.push_back(value);std::vector<unsigned> rows;for(unsigned i=0;i<q;i++)rows.push_back((1U<<i)^(dot(1U<<i,v)?v:0));maps.push_back(compose(maps[next],pack(rows)));if(configs.size()>expected)throw std::runtime_error("Configuration stabilizer bound exceeded");
 }
 if(configs.size()!=expected)throw std::runtime_error("Incomplete symplectic coset orbit");
 std::vector<std::vector<unsigned>> permutations;for(auto g:gens){std::vector<unsigned> p;for(const auto& c:configs)p.push_back(lookup.at(transform(c,g)));auto sorted=p;std::sort(sorted.begin(),sorted.end());for(unsigned i=0;i<sorted.size();i++)if(sorted[i]!=i)throw std::runtime_error("Bad source permutation");permutations.push_back(std::move(p));}
 for(auto& A:maps)A=inverse(A);
 U count=U(expected)*expected;if(count>250000000)throw std::runtime_error("Pair bound exceeded");std::vector<U> seen((count+63)/64);std::vector<unsigned> queue;Big total=0;unsigned reps=0;
 std::cout<<"{\"q\":"<<q<<",\"group_order\":"<<sp<<",\"target_coset_counts\":["<<expected<<','<<expected<<"],\"representatives\":[";
 for(unsigned first=0;first<count;first++){
  if(seen[first/64]>>(first%64)&1)continue;seen[first/64]|=U(1)<<(first%64);queue.clear();queue.push_back(first);
  for(unsigned next=0;next<queue.size();next++){unsigned x=queue[next],a=x/expected,b=x%expected;for(const auto& p:permutations){unsigned y=p[a]*expected+p[b];if(!(seen[y/64]>>(y%64)&1)){seen[y/64]|=U(1)<<(y%64);queue.push_back(y);}}}
  Big weight=Big(queue.size())*order*order;total+=weight;if(reps++)std::cout<<',';std::cout<<"{\"first\":";print(maps[first/expected]);std::cout<<",\"second\":";print(maps[first%expected]);std::cout<<",\"labelled_pairs\":"<<decimal(weight)<<'}';
 }
 if(total!=Big(sp)*sp)throw std::runtime_error("Pair mass failure");std::cout<<"],\"pair_count\":"<<decimal(total)<<"}\n";
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
