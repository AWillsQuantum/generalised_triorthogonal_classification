#include "../tensor_line_graph.hpp"
#include "fixture30.hpp"
#include <chrono>
#include <iostream>
#include <sys/resource.h>

extern "C" unsigned long long d2_bliss_max_certificate_words();
static_assert(sizeof(unsigned)==4 && sizeof(std::size_t)==8 && sizeof(utsp::Mask)==8);

int main(int argc,char** argv) {
  try {
    const std::string mode=argc==2?argv[1]:"";
    if(mode!="--smoke" && mode!="--smoke-q3" && mode!="--smoke-q8" && mode!="--smoke-q9" && mode!="--allow-q14")
      throw std::runtime_error("Use --smoke for a small existing fixture, or --allow-q14 only on a high-memory cluster node");
    const bool heavy=mode=="--allow-q14";
    const unsigned smoke_q=mode=="--smoke-q3"?3:mode=="--smoke-q8"?8:mode=="--smoke-q9"?9:6;
    std::vector<utsp::Mask> original=heavy?fixture_labels:std::vector<utsp::Mask>(smoke_q);
    if(!heavy) {
      unsigned column=0;
      for(unsigned start=0;start<smoke_q;start+=3) {
        const unsigned block=std::min(3U,smoke_q-start);
        for(unsigned mask=1;mask<(1U<<block);++mask,++column)
          for(unsigned j=0;j<block;++j)if(mask&(1U<<j))original[start+j]|=utsp::Mask(1)<<column;
      }
    }
    auto changed=heavy?fixture_changed:original;
    if(!heavy)for(unsigned j=0;j<40*smoke_q;++j)changed[j%smoke_q]^=changed[(j+1)%smoke_q];
    if(!utsp::tensor_radical_basis(original).empty() || !utsp::tensor_radical_basis(changed).empty())
      throw std::runtime_error("Fixture has a tensor radical");
    const auto started=std::chrono::steady_clock::now();
    LineGraphMetrics first_metrics,second_metrics;
    const auto first=tensor_graph_canonical(original,&first_metrics);
    struct rusage usage{};getrusage(RUSAGE_SELF,&usage);
    std::cerr<<"First canonicalization complete: q="<<original.size()
             <<" maxrss_native="<<usage.ru_maxrss
             <<" certificate_words="<<d2_bliss_max_certificate_words()<<'\n';
    const auto second=tensor_graph_canonical(changed,&second_metrics);
    if(first.canonical_key_words!=second.canonical_key_words)
      throw std::runtime_error("Basis/coordinate invariance failed");
    getrusage(RUSAGE_SELF,&usage);
    std::cout<<"{\"status\":\"PASS\",\"q\":"<<original.size()
             <<",\"vertices\":"<<first_metrics.vertices<<",\"edges\":"<<first_metrics.edges
             <<",\"first_build_seconds\":"<<first_metrics.build_seconds
             <<",\"first_canonical_seconds\":"<<first_metrics.canonical_seconds
             <<",\"second_build_seconds\":"<<second_metrics.build_seconds
             <<",\"second_canonical_seconds\":"<<second_metrics.canonical_seconds
             <<",\"max_certificate_words\":"<<d2_bliss_max_certificate_words()
             <<",\"elapsed_seconds\":"<<std::chrono::duration<double>(std::chrono::steady_clock::now()-started).count()
             <<",\"maxrss_native\":"<<usage.ru_maxrss
#ifdef __APPLE__
             <<",\"maxrss_units\":\"bytes\""
#else
             <<",\"maxrss_units\":\"KiB\""
#endif
             <<",\"key\":[";
    for(unsigned i=0;i<first.canonical_key_words.size();++i)
      std::cout<<(i?",":"")<<first.canonical_key_words[i];
    std::cout<<"]}\n";
  }catch(const std::exception& error){std::cerr<<error.what()<<'\n';return 1;}
}
