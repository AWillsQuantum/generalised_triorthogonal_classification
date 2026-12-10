// Validate unique projective unit flags and compute the cubic radical rank.
// No canonicalization, equivalence pruning, or orbit arithmetic occurs here.
#include <bit>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using Word=std::uint64_t;
using Wide=unsigned __int128;
int main(int argc,char**argv) {
 try {
  if(argc!=3)throw std::runtime_error("Usage: physical n k");
  unsigned n=std::stoul(argv[1]),k=std::stoul(argv[2]);
  if(n<4||n>32||n%2||!k||k>=n/2)throw std::runtime_error("Unsupported flag domain");
  Word unit=(Word{1}<<n)-1;
  std::string line;
  while(std::getline(std::cin,line)) {
   std::istringstream in(line);std::vector<Word> rows(k);
   for(auto&word:rows)if(!(in>>word)||!word||(word>>n))throw std::runtime_error("Bad physical row");
   std::string extra;if(in>>extra)throw std::runtime_error("Trailing physical data");
   std::vector<Word> pivots(n);unsigned rank=0;
   auto insert=[&](Word value){for(unsigned b=0;b<n&&value;++b)if((value>>b)&1){if(pivots[b])value^=pivots[b];else{pivots[b]=value;++rank;break;}}};
   insert(unit);for(auto word:rows)insert(word);
   if(rank!=k+1)throw std::runtime_error("Dependent physical flag");
   for(auto a:rows)for(auto b:rows)if(std::popcount(a&b)&1)throw std::runtime_error("Nonisotropic flag");
   std::vector<bool> labels(Word{1}<<k);
   for(unsigned j=0;j<n;++j){Word column=0;for(unsigned i=0;i<k;++i)column|=((rows[i]>>j)&1)<<i;
    if(labels[column])throw std::runtime_error("Nonprojective flag");labels[column]=true;}
   const unsigned pairs=k*(k+1)/2;std::vector<Wide> slices(k),basis(pairs);unsigned intrinsic=0;
   for(unsigned i=0;i<k;++i){unsigned bit=0;for(unsigned a=0;a<k;++a)for(unsigned b=a;b<k;++b,++bit)
    slices[i]|=Wide(std::popcount(rows[i]&rows[a]&rows[b])&1)<<bit;}
   for(Wide value:slices)for(unsigned bit=0;bit<pairs&&value;++bit)if((value>>bit)&1){
    if(basis[bit])value^=basis[bit];else{basis[bit]=value;++intrinsic;break;}}
   std::cout<<intrinsic<<'\n';
  }
  if(!std::cin.eof())throw std::runtime_error("Physical input error");
 }catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}
}
