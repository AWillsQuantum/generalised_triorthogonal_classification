// Reuse the audited coefficient reader and deterministic invariant partitions.
#define main d2_bounded_normalizer_cli
#include "normalize.cpp"
#undef main

void partition_json(const Classes& cs) {
    std::cout<<'[';
    unsigned i=0;
    for(const auto& [signature,points]:cs) {
        if(i++)std::cout<<',';
        std::cout<<'[';array_json(signature);std::cout<<','<<points.size()<<']';
    }
    std::cout<<']';
}

int main() {
    try {
        std::string line;
        while(std::getline(std::cin,line)) {
            std::istringstream in(line);unsigned q;Word w;std::vector<Word> words;
            if(!(in>>q) || !q || q>16)throw std::runtime_error("Invalid intrinsic dimension");
            while(in>>w) words.push_back(w);
            Tensor t(q,words);Classes colors=rank_colors(t);auto set=spanning(q,colors);
            // Retain the full invariant names and cardinalities at each round;
            // equality of descriptors is only a necessary isomorphism condition.
            std::vector<Classes> partitions;
            if(set.needed>256) {
                for(unsigned round=0;round<3;++round) {
                    auto next=refine(t,colors);
                    if(next.size()==colors.size())break;
                    partitions.push_back(std::move(colors));colors=std::move(next);
                    set=spanning(q,colors);
                    if(set.needed<=256)break;
                }
            }
            std::cout<<"{\"q\":"<<q<<",\"bounded\":"<<(set.needed<=1024?"true":"false")<<",\"primal_points\":"<<set.needed;
            if(set.needed>1024) {
                // A stable partition can still gain new cross-class convolution
                // information without splitting a class. Include one final round.
                partitions.push_back(colors);partitions.push_back(refine(t,colors));
                std::cout<<",\"descriptor\":[";
                for(unsigned i=0;i<partitions.size();++i) {
                    if(i)std::cout<<',';
                    partition_json(partitions[i]);
                }
                std::cout<<']';
            }
            std::cout<<"}\n";
        }
    } catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
