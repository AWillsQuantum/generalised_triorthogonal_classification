// Independent final publication basis replay, sharing only the audited parity helper.
#define main full_physical_replay12_unused
#include "replay12.cpp"
#undef main
int main(){U count=0;std::string line;try{while(std::getline(std::cin,line)){std::istringstream in(line);U idx;require(bool(in>>idx),"index");std::vector<U>physical(12),basis(12),image;std::array<U,5>expected{};for(U&x:physical)require(bool(in>>x)&&x<(U(1)<<30),"physical mask");for(U&x:basis)require(bool(in>>x)&&0<x&&x<4096,"basis mask");require(rank(basis)==12,"basis rank");for(U&x:expected)require(bool(in>>x),"words");std::string extra;require(!(in>>extra),"trailing data");for(U x:basis)image.push_back(combine(physical,x));require(words(image)==expected,"published basis replay");++count;}require(!std::cin.bad(),"stream error");std::cout<<count<<'\n';return 0;}catch(const std::exception&e){std::cerr<<"record "<<count<<": "<<e.what()<<'\n';return 1;}}
