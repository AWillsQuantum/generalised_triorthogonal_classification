// Heuristic discovery only: toggle affine four-flats, preserving all moments<=3.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <random>
#include <vector>
int main(int argc,char**argv){if(argc!=4)return 2;unsigned target=std::stoul(argv[1]);double seconds=std::stod(argv[2]);std::mt19937_64 rng(std::stoull(argv[3]));
 std::array<bool,512> bits{};unsigned v;while(std::cin>>v){if(v>=512)return 3;bits[v]=!bits[v];}std::vector<unsigned> support;for(unsigned x=0;x<512;++x)if(bits[x])support.push_back(x);auto bestbits=bits;unsigned best=support.size();auto begun=std::chrono::steady_clock::now();std::uint64_t attempts=0;
 while(best>target&&std::chrono::duration<double>(std::chrono::steady_clock::now()-begun).count()<seconds){++attempts;if(attempts%20000==0){bits=bestbits;support.clear();for(unsigned x=0;x<512;++x)if(bits[x])support.push_back(x);}
  unsigned origin=support[rng()%support.size()];std::vector<unsigned> span{0};std::array<unsigned,9> pivot{};unsigned rank=0;
  for(unsigned tries=0;rank<4&&tries<40;++tries){unsigned x=support[rng()%support.size()]^origin,y=x;while(y){unsigned h=31-__builtin_clz(y);if(!pivot[h]){pivot[h]=y;unsigned count=span.size();for(unsigned i=0;i<count;++i)span.push_back(span[i]^x);++rank;break;}y^=pivot[h];}}
  if(rank!=4)continue;unsigned overlap=0;for(auto&x:span){x^=origin;overlap+=bits[x];}int change=16-2*int(overlap);double temp=0.25+2.25*(1.-(attempts%20000)/20000.);
  bool accept=change<0||(change==0&&rng()%4==0)||(change>0&&support.size()+change<=best+6&&std::generate_canonical<double,53>(rng)<std::exp(-change/temp));if(!accept)continue;
  for(auto x:span)bits[x]=!bits[x];support.clear();for(unsigned x=0;x<512;++x)if(bits[x])support.push_back(x);
  if(support.size()<best){best=support.size();bestbits=bits;std::cout<<"{\"weight\":"<<best<<",\"attempt\":"<<attempts<<",\"support\":[";for(unsigned i=0;i<support.size();++i)std::cout<<(i?",":"")<<support[i];std::cout<<"]}\n"<<std::flush;}
 }
 std::cout<<"{\"kind\":\"summary\",\"best\":"<<best<<",\"attempts\":"<<attempts<<"}\n";
}
