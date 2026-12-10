// Isolated pointed-isomorphism experiment. Never changes production keys.
#define main d2_original_normalizer_main
#include "normalize.cpp"
#undef main

int main(int argc,char** argv) {
  try {
    bool select_only=argc==2 && std::string(argv[1])=="--select-only";
    std::string line;
    while(std::getline(std::cin,line)) {
      std::istringstream in(line); unsigned q; Word word; std::vector<Word> words;
      if(!(in>>q) || q<1 || q>16)throw std::runtime_error("Bad dimension");
      while(in>>word)words.push_back(word);
      if(!in.eof())throw std::runtime_error("Trailing junk");
      Tensor t(q,words);auto colors=rank_colors(t);auto chosen=spanning(q,colors);
      if(chosen.needed>256)for(unsigned round=0;round<3;++round) {
        auto next=refine(t,colors);if(next.size()==colors.size())break;
        colors=std::move(next);chosen=spanning(q,colors);if(chosen.needed<=256)break;
      }
      colors=refine(t,colors);
      auto rare=colors.end();
      for(auto it=colors.begin();it!=colors.end();++it)if(it->second.size()>1 &&
          (rare==colors.end() || it->second.size()<rare->second.size()))rare=it;
      if(rare==colors.end() || rare->second.size()>16)throw std::runtime_error("No bounded rare class");
      std::vector<unsigned> class_id(t.size);unsigned color=0;
      for(const auto&[sig,points]:colors){for(auto v:points)class_id[v]=color;++color;}
      std::cout<<"{\"q\":"<<q<<",\"rare_signature\":";array_json(rare->first);std::cout<<",\"cases\":[";
      unsigned ordinal=0;
      for(unsigned a:rare->second) {
        Classes pointed;
        for(unsigned v=1;v<t.size;++v) {
          Signature sig{class_id[v],v==a,t.ranks[v^a],t.product(a,v)==0};
          pointed[sig].push_back(v);
        }
        auto points=spanning(q,pointed);unsigned rounds=0;
        while(points.needed>256 && rounds<6) {
          auto next=refine(t,pointed);if(next.size()==pointed.size())break;
          pointed=std::move(next);++rounds;points=spanning(q,pointed);
        }
        std::cout<<(ordinal++?",":"")<<"{\"point\":"<<a<<",\"points\":"<<points.needed<<",\"refinements\":"<<rounds;
        if(!select_only && points.needed<=1024) {
          auto basis=canonical_basis(t,points);std::cout<<",\"basis\":";array_json(basis);
          std::cout<<",\"words\":";array_json(t.coefficients(basis));
        }
        std::cout<<'}';
      }
      std::cout<<"]}\n";
    }
  } catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
