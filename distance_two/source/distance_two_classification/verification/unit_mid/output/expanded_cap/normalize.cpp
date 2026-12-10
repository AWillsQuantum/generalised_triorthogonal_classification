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
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

extern "C" unsigned long long d2_bliss_max_certificate_words();
using Word = std::uint64_t;
using Form = std::array<unsigned, 16>;
using Signature = std::vector<unsigned>;

bool insert(Form& basis, unsigned vector) {
    while (vector) {
        const unsigned bit = std::bit_width(vector)-1;
        if (!basis[bit]) { basis[bit]=vector; return true; }
        vector ^= basis[bit];
    }
    return false;
}

// T(e_i,e_j,-) is a covector. Reading repeated slots from the same pair
// coefficient enforces the identity T(x,x,y)=T(x,y,y) in this tensor family.
struct Tensor {
    unsigned q, size;
    std::vector<Form> slice;
    std::vector<unsigned> ranks;
    explicit Tensor(unsigned dim, const std::vector<Word>& words):q(dim),size(1U<<q),slice(size),ranks(size) {
        const unsigned bits=q+q*(q-1)/2+q*(q-1)*(q-2)/6;
        if (words.size()!=(bits+63)/64 || (bits%64 && words.back()>>(bits%64)))
            throw std::invalid_argument("Malformed interleaved coefficient words");
        unsigned pos=0;
        auto read=[&] { const unsigned i=pos++; return (words[i/64]>>(i%64))&1U; };
        auto put=[&](unsigned a,unsigned b,unsigned c) {
            std::array<unsigned,3> triple{a,b,c};
            std::sort(triple.begin(),triple.end());
            do {
                slice[1U<<triple[0]][triple[1]] |= 1U<<triple[2];
            } while(std::next_permutation(triple.begin(),triple.end()));
        };
        for(unsigned i=0;i<q;++i) {
            if(read()) put(i,i,i);
            for(unsigned a=0;a<i;++a) if(read()) {put(a,a,i);put(a,i,i);}
            for(unsigned a=0;a<i;++a) for(unsigned b=a+1;b<i;++b) if(read()) put(a,b,i);
        }
        for(unsigned v=1;v<size;++v) {
            const unsigned hi=v&(v-1),lo=v^hi;
            Form pivots{};
            for(unsigned j=0;j<q;++j) {
                if(hi) slice[v][j]=slice[hi][j]^slice[lo][j];
                ranks[v]+=insert(pivots,slice[v][j]);
            }
            if (!ranks[v]) throw std::invalid_argument("Abstract tensor has a nonzero radical");
        }
    }
    unsigned product(unsigned x,unsigned y) const {
        unsigned f=0;
        while(y) { f^=slice[x][std::countr_zero(y)]; y&=y-1; }
        return f;
    }
    std::vector<Word> coefficients(const std::vector<unsigned>& basis) const {
        std::vector<Word> out;unsigned bit=0;
        auto append=[&](unsigned x,unsigned y,unsigned z) {
            if(bit%64==0) out.push_back(0);
            out.back() |= Word(std::popcount(product(x,y)&z)&1U)<<(bit++%64);
        };
        for(unsigned i=0;i<q;++i) {
            unsigned v=basis.at(i);append(v,v,v);
            for(unsigned a=0;a<i;++a) append(v,basis[a],basis[a]);
            for(unsigned a=0;a<i;++a) for(unsigned b=a+1;b<i;++b) append(v,basis[a],basis[b]);
        }
        return out;
    }
};

using Classes=std::map<Signature,std::vector<unsigned>>;
struct Points { std::vector<unsigned> values,colors; unsigned needed=0; };

Points spanning(unsigned q, const Classes& classes) {
    std::vector<Classes::const_iterator> order;
    for(auto it=classes.begin();it!=classes.end();++it) order.push_back(it);
    std::sort(order.begin(),order.end(),[](auto a,auto b){
        if(a->second.size()!=b->second.size()) return a->second.size()<b->second.size();
        return a->first<b->first;
    });
    Points out; Form b{};unsigned dimension=0;
    for(unsigned i=0;i<order.size() && dimension<q;++i) {
        const auto& cls=order[i]->second;
        Form trial=b;unsigned added=0;
        for(unsigned v:cls) added+=insert(trial,v);
        if(!added) continue;
        dimension+=added;b=trial;
        for(unsigned v:cls) {out.values.push_back(v);out.colors.push_back(4+i);}
    }
    if(dimension!=q) throw std::logic_error("Cannot span nonzero vectors");
    out.needed=out.values.size();return out;
}

Classes rank_colors(const Tensor& t) {
    std::map<unsigned,std::vector<unsigned>> by_rank;
    for(unsigned v=1;v<t.size;++v) by_rank[t.ranks[v]].push_back(v);
    std::vector<std::pair<unsigned,unsigned>> order;
    for(auto& [rank,points]:by_rank) order.emplace_back(points.size(),rank);
    std::sort(order.begin(),order.end());
    Classes result;
    for(unsigned v=1;v<t.size;++v) {
        Signature signature{t.ranks[v]}; unsigned fed=0;
        for(auto [count,rank]:order) {
            if(fed+count>128) break;
            auto offset=signature.size();signature.resize(offset+t.q+1);
            for(unsigned x:by_rank.at(rank)) ++signature[offset+t.ranks[x^v]];
            fed+=count;
        }
        result[std::move(signature)].push_back(v);
    }
    return result;
}

void walsh(std::vector<std::int64_t>& data) {
    for(std::size_t step=1;step<data.size();step*=2)
        for(std::size_t i=0;i<data.size();i+=2*step)
            for(std::size_t j=0;j<step;++j) {
                const auto x=data[i+j], y=data[i+j+step];
                data[i+j]=x+y;data[i+j+step]=x-y;
            }
}

// The integer XOR convolution counts ordered pairs (a,b) in two invariant
// classes with a+b=v. Its values transport under every change of coordinates.
Classes refine(const Tensor& t,const Classes& input) {
    std::vector<std::pair<unsigned,unsigned>> order;
    std::vector<const std::vector<unsigned>*> parts;
    std::vector<Signature> signatures(t.size);
    unsigned color=0;
    for(const auto& [sig,points]:input) {
        for(unsigned v:points) signatures[v].push_back(color);
        order.emplace_back(points.size(),color++);parts.push_back(&points);
    }
    std::sort(order.begin(),order.end());
    if(order.size()>12) order.resize(12);
    std::vector<std::vector<std::int64_t>> transformed;
    for(const auto& [count,index]:order) {
        std::vector<std::int64_t> row(t.size);
        for(auto v:*parts[index]) row[v]=1;
        walsh(row);transformed.push_back(std::move(row));
    }
    std::vector<std::int64_t> work(t.size);
    for(unsigned i=0;i<order.size();++i) for(unsigned j=i;j<order.size();++j) {
        for(unsigned k=0;k<t.size;++k) work[k]=transformed[i][k]*transformed[j][k];
        walsh(work);
        for(unsigned k=1;k<t.size;++k) {
            if(work[k]<0 || work[k]%t.size || work[k]/t.size>t.size)
                throw std::logic_error("Invalid exact XOR convolution");
            signatures[k].push_back(work[k]/t.size);
        }
    }
    Classes out;for(unsigned v=1;v<t.size;++v)out[std::move(signatures[v])].push_back(v);
    return out;
}

std::vector<unsigned> canonical_basis(const Tensor& t,const Points& points) {
    bliss::Graph graph;std::vector<unsigned> primal;
    for(auto color:points.colors) primal.push_back(graph.add_vertex(color));
    std::map<unsigned,unsigned> dual;
    for(unsigned i=0;i<primal.size();++i) for(unsigned j=i;j<primal.size();++j) {
        auto f=t.product(points.values[i],points.values[j]);
        if(!dual.contains(f)) dual.emplace(f,graph.add_vertex(0));
        const auto p=graph.add_vertex(i==j?1:2);
        graph.add_edge(p,primal[i]);if(i!=j)graph.add_edge(p,primal[j]);
        graph.add_edge(p,dual.at(f));
    }
    Form b{};unsigned rank=0;
    for(auto [f,u]:dual) {
        rank+=insert(b,f);
        for(unsigned i=0;i<primal.size();++i) if(std::popcount(f&points.values[i])&1U) graph.add_edge(u,primal[i]);
    }
    if(rank!=t.q) throw std::logic_error("Dual contraction set did not span");
    graph.set_splitting_heuristic(bliss::Graph::shs_fsm);bliss::Stats stats;
    auto labeling=graph.canonical_form(stats,nullptr,nullptr);
    if(!labeling)throw std::runtime_error("No Bliss canonical labeling");
    std::vector<unsigned> idx(primal.size());std::iota(idx.begin(),idx.end(),0);
    std::sort(idx.begin(),idx.end(),[&](unsigned i,unsigned j){return labeling[primal[i]]<labeling[primal[j]];});
    Form primal_span{};std::vector<unsigned> out;
    for(unsigned i:idx) if(insert(primal_span,points.values[i])) out.push_back(points.values[i]);
    if(out.size()!=t.q)throw std::logic_error("Missing canonical basis");
    return out;
}

template<class T> void array_json(const std::vector<T>& data) {
    std::cout << '[';
    for(unsigned i=0;i<data.size();++i) std::cout<<(i?",":"")<<data[i];
    std::cout<<']';
}

int main(int argc,char** argv) {
    try {
        bool only=argc==2 && std::string(argv[1])=="--select-only";
        if(argc!=1 && !only)throw std::invalid_argument("Use --select-only or no options");
        std::string line;
        while(std::getline(std::cin,line)) {
            std::istringstream in(line);unsigned q=0;std::vector<Word> words;Word w;
            if(!(in>>q) || q<1 || q>16) throw std::invalid_argument("Require 1..16 intrinsic coordinates");
            while(in>>w)words.push_back(w);
            if(!in.eof())throw std::invalid_argument("Invalid word");
            Tensor t(q,words);auto colors=rank_colors(t);auto set=spanning(q,colors);
            unsigned initial=set.needed, rounds=0;
            if(set.needed>256) {
                while(rounds<3) {
                    auto next=refine(t,colors);
                    if(next.size()==colors.size())break;
                    colors=std::move(next);++rounds;set=spanning(q,colors);
                    if(set.needed<=256)break;
                }
            }
            const bool supported=set.needed <= (q==11 ? 2048U : 1024U);
            std::cout<<"{\"q\":"<<q<<",\"initial_points\":"<<initial<<",\"refinements\":"<<rounds
                     <<",\"primal_points\":"<<set.needed<<",\"colors\":"<<colors.size()
                     <<",\"bounded\":"<<(supported?"true":"false");
            if(supported && !only) {
                auto basis=canonical_basis(t,set);std::cout<<",\"basis\":";array_json(basis);
                std::cout<<",\"words\":";array_json(t.coefficients(basis));
                std::cout<<",\"checked_bliss_peak_words\":"<<d2_bliss_max_certificate_words();
            }
            std::cout<<"}\n";
        }
    } catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
