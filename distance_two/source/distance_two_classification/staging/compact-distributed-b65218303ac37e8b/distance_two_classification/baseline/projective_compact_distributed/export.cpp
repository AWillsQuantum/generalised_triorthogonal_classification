// Fixed-byte extraction only. All physical/rank semantics are independently
// certified on the complete canonical union before this exporter is invoked.
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
int main(int argc,char**argv){try{
 if(argc!=6)throw std::runtime_error("export n k canonical ranks fresh_logical");
 unsigned n=std::stoul(argv[1]),k=std::stoul(argv[2]);
 if(n<8||n>32||n%2||k<1||k>=n/2)throw std::runtime_error("Unsupported fixed physical scope");
 const unsigned bytes=4*(k+3)+16,logical_bytes=4*k;const std::uint64_t unit=(std::uint64_t{1}<<n)-1;
 if(std::filesystem::exists(argv[5]))throw std::runtime_error("Fresh logical output required");
 std::ifstream input(argv[3],std::ios::binary),ranks(argv[4],std::ios::binary);std::ofstream output(argv[5],std::ios::binary);
 if(!input||!ranks||!output)throw std::runtime_error("Cannot open fixed input/output");
 std::array<unsigned char,88> row{};std::array<std::uint64_t,16> counts{};std::uint64_t total=0;
 auto word=[&](unsigned i){std::uint32_t v=0;for(unsigned j=0;j<4;++j)v=(v<<8)|row[4*i+j];return v;};
 while(true){input.read(reinterpret_cast<char*>(row.data()),bytes);if(!input.gcount()&&input.eof())break;
  if(input.gcount()!=bytes||!input)throw std::runtime_error("Truncated canonical record");
  if(word(0)!=(n|(1U<<8)|(k<<16))||word(1)!=unit)throw std::runtime_error("Wrong canonical key header");
  const int rank=ranks.get();if(rank<0||unsigned(rank)>k)throw std::runtime_error("Truncated/invalid intrinsic sidecar");
  // Bytes0..7 are header+unit;8..11 are the leading full-RREF row.
  output.write(reinterpret_cast<const char*>(row.data()+12),logical_bytes);++counts[rank];++total;
 }
 if(ranks.get()!=EOF)throw std::runtime_error("Trailing intrinsic sidecar");output.close();if(!output)throw std::runtime_error("Logical output failed");
 std::cout<<"{\"records\":"<<total<<",\"bytes_per_record\":"<<logical_bytes<<",\"intrinsic_counts\":{";bool first=true;
 for(unsigned i=0;i<=k;++i)if(counts[i]){if(!first)std::cout<<',';first=false;std::cout<<'\"'<<i<<"\":"<<counts[i];}std::cout<<"}}\n";return 0;
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
