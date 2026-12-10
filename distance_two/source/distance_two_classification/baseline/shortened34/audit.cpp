// Independent full-rank/minimum-weight/triorthogonality audit, no producer imports.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <set>
#include <stdexcept>
#include <vector>
using U=std::uint64_t;
static void need(bool b,const char*s){if(!b)throw std::runtime_error(s);}
int main(int argc,char**argv){try{
 need(argc==3,"audit rank binary-u64be");unsigned r=std::stoul(argv[1]);need(r==8||r==9,"scope");std::ifstream in(argv[2],std::ios::binary);need(bool(in),"input");U count=0,full=0,eligible=0;std::vector<U>previous;
 while(true){std::array<unsigned char,72>bytes{};in.read(reinterpret_cast<char*>(bytes.data()),8*r);if(!in.gcount()&&in.eof())break;need(in.gcount()==8*r,"truncated record");std::vector<U>rows(r);for(unsigned i=0;i<r;++i)for(unsigned j=0;j<8;++j)rows[i]=(rows[i]<<8)|bytes[8*i+j];need(previous.empty()||previous<rows,"unordered/repeated class");previous=rows;std::array<U,34>pivots{};U support=0;unsigned dimension=0;
  for(U x:rows){need(x&&x<(U(1)<<34),"mask");support|=x;while(x){unsigned b=std::bit_width(x)-1;if(pivots[b])x^=pivots[b];else{pivots[b]=x;++dimension;break;}}}need(dimension==r,"rank");for(unsigned b=0;b<34;++b)if(pivots[b])for(unsigned c=b+1;c<34;++c)if((pivots[c]>>b)&1)pivots[c]^=pivots[b];std::vector<U>reduced;for(int b=33;b>=0;--b)if(pivots[b])reduced.push_back(pivots[b]);need(reduced==rows,"RREF");
  std::vector<U>words{0};for(U x:rows){unsigned old=words.size();for(unsigned i=0;i<old;++i){U v=words[i]^x;need(std::popcount(v)>=8,"minimum weight");words.push_back(v);}}
  for(unsigned a=0;a<r;++a){need(std::popcount(rows[a])%2==0,"odd weight");for(unsigned b=0;b<a;++b){need(std::popcount(rows[a]&rows[b])%2==0,"odd pair");for(unsigned c=0;c<b;++c)need(std::popcount(rows[a]&rows[b]&rows[c])%2==0,"odd triple");}}
  if(support==(U(1)<<34)-1){++full;std::set<unsigned>labels;for(unsigned j=0;j<34;++j){unsigned label=0;for(unsigned i=0;i<r;++i)label|=((rows[i]>>j)&1)<<i;labels.insert(label);}if(labels.size()<34)++eligible;}++count;
 }
 need(!in.bad(),"read error");std::cout<<"{\"status\":\"PASS\",\"n\":34,\"r\":"<<r<<",\"classes\":"<<count<<",\"full_support\":"<<full<<",\"distance_two_eligible\":"<<eligible<<"}\n";
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
