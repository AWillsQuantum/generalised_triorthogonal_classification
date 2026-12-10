#include "check_domain_core.hpp"
#include <fstream>
#include <ctime>
#include <string>

int main(int argc,char** argv) {
    const auto started=std::clock();
    try {
        if(argc!=4)throw std::runtime_error("Usage: check-domain-step parents-file start count");
        std::ifstream input(argv[1]);
        std::string magic;
        unsigned n,minimum,triorthogonal,parent_rank;
        std::uint64_t total,start=std::stoull(argv[2]),count=std::stoull(argv[3]);
        if(!(input>>magic>>n>>minimum>>triorthogonal>>parent_rank>>total)||magic!="D2CHECK1")throw std::runtime_error("Invalid parent header");
        if(n<8||n>54||minimum!=8||triorthogonal!=1||parent_rank>=16||start>total||count>total-start)throw std::runtime_error("Unsupported parent range");
        std::set<Code> children;
        std::uint64_t tested=0,feasible=0;
        for(std::uint64_t index=0;index<total;++index) {
            Code parent(parent_rank);
            for(auto& row:parent)if(!(input>>row))throw std::runtime_error("Truncated parent code");
            if(index<start||index>=start+count)continue;
            if(rref(parent)!=parent)throw std::runtime_error("Noncanonical reduced parent basis");
            for(auto row:parent)if(row>>n)throw std::runtime_error("Parent exceeds length");
            const auto span=words(parent);
            for(unsigned i=1;i<span.size();++i)if(std::popcount(span[i])<8)throw std::runtime_error("Parent below minimum distance");
            for(unsigned i=0;i<parent.size();++i) {
                if(std::popcount(parent[i])&1)throw std::runtime_error("Odd check weight");
                for(unsigned j=i+1;j<parent.size();++j) {
                    if(std::popcount(parent[i]&parent[j])&1)throw std::runtime_error("Odd pair overlap");
                    for(unsigned k=j+1;k<parent.size();++k)if(std::popcount(parent[i]&parent[j]&parent[k])&1)throw std::runtime_error("Odd triple overlap");
                }
            }
            Extend(parent,n,minimum,true,children,tested,feasible).visit(0,0);
        }
        std::string trailing;
        if(input>>trailing)throw std::runtime_error("Trailing parent data");
        for(const auto& child:children) {
            std::cout<<"{\"kind\":\"child\",\"check_rows\":";print(child);std::cout<<"}\n";
        }
        std::cout<<"{\"kind\":\"range_complete\",\"n\":"<<n<<",\"parent_rank\":"<<parent_rank<<",\"parent_total\":"<<total<<",\"start\":"<<start<<",\"count\":"<<count<<",\"tested\":"<<tested<<",\"feasible\":"<<feasible<<",\"children\":"<<children.size()<<",\"cpu_seconds\":"<<double(std::clock()-started)/CLOCKS_PER_SEC<<"}\n";
    }catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}
    return 0;
}
