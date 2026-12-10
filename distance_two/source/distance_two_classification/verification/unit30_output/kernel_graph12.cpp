#define main original_descriptor_main
#include "../intrinsic_normalization/normalize.cpp"
#undef main
#include "kernel_colors.hpp"
void partition_json(const Classes& cs){std::cout<<'[';unsigned i=0;for(const auto&[sig,points]:cs){if(i++)std::cout<<',';std::cout<<'[';array_json(sig);std::cout<<','<<points.size()<<']';}std::cout<<']';}
int main(){try{std::string line;while(std::getline(std::cin,line)){
 std::istringstream in(line);unsigned q;Word w;std::vector<Word> words;if(!(in>>q)||q!=12)throw std::runtime_error("Require intrinsic12");while(in>>w)words.push_back(w);Tensor t(q,words);
 auto colors=rank_colors(t);auto set=spanning(q,colors);if(set.needed>256)for(unsigned r=0;r<3;++r){auto next=refine(t,colors);if(next.size()==colors.size())break;colors=std::move(next);set=spanning(q,colors);if(set.needed<=256)break;}
 colors=refine(t,colors);std::cout<<"{\"q\":12,\"descriptor\":[";partition_json(colors);
 for(unsigned r=0;r<4;++r){auto next=kernel_refine(t,colors);std::cout<<',';partition_json(next);bool done=next.size()==colors.size();colors=std::move(next);if(done)break;}
 std::cout<<"],\"colors\":"<<colors.size()<<",\"spanning_points\":"<<spanning(q,colors).needed;
 auto chosen=spanning(q,colors);if(chosen.needed>4095)throw std::runtime_error("Kernel graph bound");auto basis=canonical_basis(t,chosen);std::cout<<",\"basis\":";array_json(basis);std::cout<<",\"words\":";array_json(t.coefficients(basis));std::cout<<",\"checked_bliss_peak_words\":"<<d2_bliss_max_certificate_words()<<"}\n";

 }}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
