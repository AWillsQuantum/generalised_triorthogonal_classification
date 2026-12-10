#include "tensor_line_graph.hpp"
#include <chrono>
#include <iostream>
#include <random>
#include <set>
#include <sys/resource.h>

int main(int argc,char** argv) {
  try {
    unsigned q=argc>1?std::stoul(argv[1]):13;
    std::string pattern=argc>2?argv[2]:"selfdual";
    std::mt19937_64 rng(20261209);
    std::vector<utsp::Mask> labels(q);
    unsigned column=0,attempts=0;
    if(pattern=="selfdual") {
      const unsigned half=q+1;column=2*half;
      if(column>63)throw std::runtime_error("Physical mask overflow");
      do {
        std::vector<unsigned> a(half);
        for(unsigned i=0;i<half;++i)a[i]=1U<<i;
        for(unsigned j=0;j<40*half;++j) {
          unsigned v=rng()&((1U<<half)-1);
          if(std::popcount(v)%2)v^=1;
          for(auto& row:a)if(std::popcount(row&v)%2)row^=v;
        }
        for(unsigned i=0;i<half;++i)for(unsigned j=0;j<half;++j)
          if((std::popcount(a[i]&a[j])%2)!=(i==j))throw std::runtime_error("Orthogonal construction failed");
        for(unsigned i=0;i<q;++i)labels[i]=(utsp::Mask(1)<<i)|(utsp::Mask(a[i])<<half);
        std::set<utsp::Mask> complete_columns;
        for(unsigned j=0;j<column;++j) {
          utsp::Mask v=utsp::Mask(1)<<q;
          for(unsigned i=0;i<q;++i)v|=((labels[i]>>j)&1)<<i;
          complete_columns.insert(v);
        }
        ++attempts;
        if(complete_columns.size()==column&&utsp::tensor_radical_basis(labels).empty())break;
        if(attempts>1000)throw std::runtime_error("No nondegenerate projective selfdual sample");
      }while(true);
    } else {
      auto gate=[&](std::vector<unsigned> indices) {
        for(unsigned mask=1;mask<(1U<<indices.size());++mask) {
          if(column>=63)throw std::runtime_error("Physical mask overflow");
          for(unsigned j=0;j<indices.size();++j)if((mask>>j)&1)labels[indices[j]]|=utsp::Mask(1)<<column;
          ++column;
        }
      };
      for(unsigned i=0;i+3<=q;i+=3)gate({i,i+1,i+2});
      if(q%3==1)gate({q-1});if(q%3==2)gate({q-2,q-1});
    }
    if(!utsp::tensor_radical_basis(labels).empty())throw std::runtime_error("Degenerate tensor sample");
    const auto original=labels;
    LineGraphMetrics first_metrics,second_metrics;
    auto start=std::chrono::steady_clock::now();
    auto first=tensor_graph_canonical(labels,&first_metrics);
    struct rusage usage{};getrusage(RUSAGE_SELF,&usage);
    std::cerr<<"q="<<q<<" pattern="<<pattern<<" first_build="<<first_metrics.build_seconds
             <<" first_canonical="<<first_metrics.canonical_seconds<<" maxrss="<<usage.ru_maxrss<<'\n';
    for(unsigned j=0;j<40*q;++j) {
      unsigned a=rng()%q,b=rng()%q;if(a!=b)labels[a]^=labels[b];
    }
    auto second=tensor_graph_canonical(labels,&second_metrics);
    if(first.canonical_key_words!=second.canonical_key_words)throw std::runtime_error("Basis invariance failed");
    getrusage(RUSAGE_SELF,&usage);
    std::cout<<"{\"status\":\"PASS\",\"q\":"<<q<<",\"pattern\":\""<<pattern<<"\",\"sample_attempts\":"<<attempts
             <<",\"tensor_columns\":"<<column<<",\"vertices\":"<<first_metrics.vertices<<",\"edges\":"<<first_metrics.edges
             <<",\"first_build_seconds\":"<<first_metrics.build_seconds<<",\"first_canonical_seconds\":"<<first_metrics.canonical_seconds
             <<",\"second_build_seconds\":"<<second_metrics.build_seconds<<",\"second_canonical_seconds\":"<<second_metrics.canonical_seconds
             <<",\"total_seconds\":"<<std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count()
             <<",\"maxrss_bytes_macos\":"<<usage.ru_maxrss<<",\"logical_rows\":[";
    for(unsigned i=0;i<q;++i)std::cout<<(i?",":"")<<original[i];
    std::cout<<"],\"key\":[";
    for(unsigned i=0;i<first.canonical_key_words.size();++i)std::cout<<(i?",":"")<<first.canonical_key_words[i];
    std::cout<<"]}\n";
  }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
