#include <bliss/graph.hh>
#include <bliss/stats.hh>
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <iostream>
#include <map>
#include <numeric>
#include <set>
#include <stdexcept>
#include <vector>
using Word=std::uint64_t;
using Code=std::vector<Word>;

Code rref(Code input) {
    Code basis;
    for (Word row:input) {
        for (Word old:basis) row=std::min(row,row^old);
        if (!row) continue;
        for (Word& old:basis) old=std::min(old,old^row);
        basis.push_back(row);
        std::sort(basis.rbegin(),basis.rend());
    }
    return basis;
}
Code words(const Code& rows) {
    Code out{0};
    for (Word row:rows) {
        const auto size=out.size();
        for (std::size_t i=0;i<size;++i) out.push_back(out[i]^row);
    }
    return out;
}
Code canonical(const Code& rows,unsigned n) {
    auto nonzero=words(rows);
    nonzero.erase(nonzero.begin());
    std::sort(nonzero.begin(),nonzero.end(),[](Word a,Word b) {
        return std::make_pair(std::popcount(a),a)<std::make_pair(std::popcount(b),b);
    });
    Code basis;
    unsigned threshold=0;
    for (Word word:nonzero) {
        auto trial=basis; trial.push_back(word); basis=rref(trial);
        if (basis.size()==rows.size()) {threshold=std::popcount(word);break;}
    }
    bliss::Graph graph;
    for (unsigned j=0;j<n;++j) graph.add_vertex(0);
    for (Word row:nonzero) {
        if (std::popcount(row)>threshold) break;
        const auto vertex=graph.add_vertex(1+std::popcount(row));
        while(row) {auto j=std::countr_zero(row);graph.add_edge(j,vertex);row&=row-1;}
    }
    graph.set_splitting_heuristic(bliss::Graph::shs_fsm);
    bliss::Stats stats;
    auto labels=graph.canonical_form(stats,[](unsigned,const unsigned*){});
    std::vector<unsigned> order(n);std::iota(order.begin(),order.end(),0);
    std::sort(order.begin(),order.end(),[&](unsigned a,unsigned b){return labels[a]<labels[b];});
    Code result;
    for(Word row:rows) {
        Word mapped=0;
        for(unsigned j=0;j<n;++j) mapped|=((row>>order[j])&1)<<j;
        result.push_back(mapped);
    }
    return rref(result);
}
struct Extend {
    const Code& parent;
    unsigned n,minimum;
    bool triorthogonal;
    Code parent_words;
    Code equations;
    std::vector<std::vector<unsigned>> fibres;
    std::vector<Word> features;
    std::vector<std::array<Word,64>> suffix_bases;
    std::set<Code>& children;
    std::uint64_t& tested;
    std::uint64_t& feasible;
    Extend(const Code& p,unsigned length,unsigned d,bool tri,std::set<Code>& out,std::uint64_t& t,std::uint64_t& f):parent(p),n(length),minimum(d),triorthogonal(tri),parent_words(words(p)),children(out),tested(t),feasible(f) {
        std::map<Word,std::vector<unsigned>> partition;
        for(unsigned j=0;j<n;++j) {
            Word syndrome=0;
            for(unsigned i=0;i<p.size();++i) syndrome|=((p[i]>>j)&1)<<i;
            partition[syndrome].push_back(j);
        }
        for(auto& [value,indices]:partition) fibres.push_back(indices);
        if(tri) {
            equations=p;
            equations.push_back((Word{1}<<n)-1);
            for(unsigned i=0;i<p.size();++i) for(unsigned j=i+1;j<p.size();++j) equations.push_back(p[i]&p[j]);
            equations=rref(equations);
        }
    }
    void visit(unsigned index,Word row,Word syndrome=0) {
        if(index==0) {
            for(const auto& fibre:fibres) {
                Word feature=0;
                for(unsigned j=0;j<equations.size();++j)feature|=((equations[j]>>fibre[0])&1)<<j;
                features.push_back(feature);
            }
            suffix_bases.resize(fibres.size()+1);
            for(unsigned i=fibres.size();i-->0;) {
                suffix_bases[i]=suffix_bases[i+1];
                Word value=features[i];
                while(value) {
                    auto pivot=std::bit_width(value)-1;
                    if(suffix_bases[i][pivot])value^=suffix_bases[i][pivot];
                    else {suffix_bases[i][pivot]=value;break;}
                }
            }
        }
        Word residual=syndrome;
        while(residual) {
            auto pivot=std::bit_width(residual)-1;
            if(!suffix_bases[index][pivot])return;
            residual^=suffix_bases[index][pivot];
        }
        if(index==fibres.size()) {
            ++tested;
            for(Word equation:equations) if(std::popcount(equation&row)&1) return;
            for(Word word:parent_words) if(std::popcount(row^word)<minimum) return;
            for(Word word:parent_words) {
                for(const auto& fibre:fibres) {
                    unsigned count=0;
                    for(unsigned position:fibre)count+=(row>>position)&1;
                    const unsigned transformed=(word>>fibre[0])&1?fibre.size()-count:count;
                    if(transformed<count)return;
                    if(transformed>count)break;
                }
            }
            ++feasible;
            Code extended=parent;extended.push_back(row);
            children.insert(canonical(extended,n));
            return;
        }
        visit(index+1,row,syndrome);
        for(unsigned position:fibres[index]) {row|=Word{1}<<position;syndrome^=features[index];visit(index+1,row,syndrome);}
    }
};
void print(Code rows) {std::cout<<'[';for(unsigned i=0;i<rows.size();++i)std::cout<<(i?",":"")<<rows[i];std::cout<<']';}
int main(int argc,char** argv) {
 try {
    if(argc!=5)throw std::runtime_error("Usage: check_domain n minimum_weight triorthogonal[0|1] max_dimension");
    unsigned n=std::stoul(argv[1]),d=std::stoul(argv[2]),maxdim=std::stoul(argv[4]);bool tri=std::stoul(argv[3]);
    if(n<1||n>54||maxdim>54||d<1||d>n)throw std::runtime_error("Unsupported finite domain");
    unsigned rank_ceiling=0;
    for(unsigned rank=1;rank<=n;++rank) {
        unsigned bound=0;
        for(unsigned i=0;i<rank;++i)bound+=i<31?((d+(1U<<i)-1)>>i):1;
        if(bound>n)break;
        rank_ceiling=rank;
    }
    if(tri)rank_ceiling=std::min(rank_ceiling,n/2);
    if(maxdim<rank_ceiling)throw std::runtime_error("Requested dimension cap is below the Griesmer bound; incomplete domain");
    std::set<Code> level{Code{}};
    for(unsigned rank=1;rank<=std::min(maxdim,rank_ceiling);++rank) {
        if(rank>16)throw std::runtime_error("Reached implementation limit rank sixteen with live parents");
        unsigned bound=0;
        for(unsigned i=0;i<rank;++i)bound+=(d+(1U<<i)-1)>>i;
        if(bound>n)break;
        std::set<Code> next;std::uint64_t tested=0,feasible=0,full=0;
        for(const auto& code:level) Extend(code,n,d,tri,next,tested,feasible).visit(0,0);
        for(const auto& code:next) {
            Word support=0;for(auto row:code)support|=row;
            if(support!=((Word{1}<<n)-1))continue;
            ++full;
            std::cout<<"{\"kind\":\"check_space\",\"n\":"<<n<<",\"r\":"<<rank<<",\"minimum_weight\":"<<d<<",\"triorthogonal\":"<<(tri?"true":"false")<<",\"check_rows\":";print(code);std::cout<<"}\n";
        }
        std::cerr<<"n="<<n<<" r="<<rank<<" parents="<<level.size()<<" tested="<<tested<<" feasible="<<feasible<<" classes="<<next.size()<<" full_support="<<full<<'\n';
        std::cout<<"{\"kind\":\"census\",\"n\":"<<n<<",\"r\":"<<rank<<",\"parents\":"<<level.size()<<",\"tested\":"<<tested<<",\"feasible\":"<<feasible<<",\"classes\":"<<next.size()<<",\"full_support\":"<<full<<"}\n";std::cout.flush();
        level=std::move(next);
        if(level.empty())break;
    }
    std::cout<<"{\"kind\":\"complete\",\"n\":"<<n<<",\"griesmer_rank_ceiling\":"<<rank_ceiling<<"}\n";
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
