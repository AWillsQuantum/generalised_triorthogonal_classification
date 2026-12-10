#define main original_normalizer_main
#include "../intrinsic_normalization/normalize.cpp"
#undef main
#include "kernel_colors.hpp"
Signature restriction(const Tensor&t,unsigned v){
 Form p{};for(unsigned j=0;j<t.q;++j)insert(p,t.slice[v][j]);std::vector<unsigned> basis;
 for(unsigned f=0;f<t.q;++f)if(!p[f]){unsigned x=1U<<f;for(unsigned j=0;j<t.q;++j)if(p[j]&&(std::popcount(p[j]&x)&1U))x^=1U<<j;if(t.product(v,x))throw std::logic_error("kernel");basis.push_back(x);}
 std::vector<unsigned> values{0};for(unsigned b:basis){auto size=values.size();for(unsigned i=0;i<size;++i)values.push_back(values[i]^b);}
 Signature histogram(basis.size()+1);
 for(unsigned x:values){Form rank_basis{};unsigned r=0;for(unsigned b:basis){auto f=t.product(x,b);unsigned row=0;for(unsigned j=0;j<basis.size();++j)row|=(std::popcount(f&basis[j])&1U)<<j;r+=insert(rank_basis,row);}++histogram[r];}return histogram;
}
int main(){try{std::string line;while(std::getline(std::cin,line)){
 std::istringstream in(line);unsigned q;Word w;std::vector<Word>words;if(!(in>>q)||q!=12)throw std::runtime_error("Require12");while(in>>w)words.push_back(w);Tensor t(q,words);
 auto colors=rank_colors(t);auto set=spanning(q,colors);if(set.needed>256)for(unsigned i=0;i<3;++i){auto next=refine(t,colors);if(next.size()==colors.size())break;colors=std::move(next);set=spanning(q,colors);if(set.needed<=256)break;}colors=refine(t,colors);
 for(unsigned i=0;i<4;++i){auto next=kernel_refine(t,colors);bool done=next.size()==colors.size();colors=std::move(next);if(done)break;}
 std::vector<std::pair<unsigned,Signature>>order;for(auto&[sig,points]:colors)order.emplace_back(points.size(),sig);std::sort(order.begin(),order.end());unsigned fed=0;std::cout<<"{\"q\":12,\"descriptor\":[";bool first=true;
 for(auto&[count,sig]:order){if(fed+count>64)break;fed+=count;std::map<Signature,unsigned> hist;for(unsigned v:colors.at(sig))++hist[restriction(t,v)];if(!first)std::cout<<',';first=false;std::cout<<'[';array_json(sig);std::cout<<",[";bool f=true;for(auto&[s,n]:hist){if(!f)std::cout<<',';f=false;std::cout<<'[';array_json(s);std::cout<<','<<n<<']';}std::cout<<"]]";}
 std::cout<<"],\"selected_points\":"<<fed<<"}\n";
 }}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
