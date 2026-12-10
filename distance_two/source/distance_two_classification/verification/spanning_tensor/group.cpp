#include "utsp/native_core.hpp"
#include "utsp/tensor_canonical.hpp"
#include <bliss/graph.hh>
#include <bliss/stats.hh>
#include <algorithm>
#include <array>
#include <bit>
#include <iostream>
#include <map>
#include <numeric>
#include <set>
#include <sstream>
#include <stdexcept>
#include <vector>

using utsp::Mask;
using Basis = std::array<unsigned, 15>;

bool insert(Basis& pivots, unsigned vector) {
  while (vector) {
    const auto bit = std::bit_width(vector) - 1;
    if (!pivots[bit]) { pivots[bit] = vector; return true; }
    vector ^= pivots[bit];
  }
  return false;
}

unsigned product(Mask pair, const std::vector<Mask>& labels) {
  unsigned covector = 0;
  for (unsigned i=0; i<labels.size(); ++i)
    covector |= (std::popcount(pair & labels[i]) & 1U) << i;
  return covector;
}

void group(const std::vector<Mask>& rows, unsigned cap) {
  if (rows.empty() || rows.size()>14 || utsp::gf2_rank(rows)!=rows.size())
    throw std::runtime_error("Expected 1 through 14 independent physical rows");
  auto spanning = utsp::tensor_radical_basis(rows);
  std::vector<Mask> labels;
  std::vector<unsigned> logical_indices;
  for (unsigned i=0; i<rows.size(); ++i) {
    auto trial = spanning;
    trial.push_back(Mask(1)<<i);
    if (utsp::gf2_rank(trial)>spanning.size()) {
      labels.push_back(rows[i]); logical_indices.push_back(i); spanning=std::move(trial);
    }
  }
  const unsigned q=labels.size(), size=1U<<q;
  if (!q) throw std::runtime_error("Zero output tensor");
  std::vector<Mask> words(size);
  std::vector<unsigned> ranks(size);
  std::map<unsigned, std::vector<unsigned>> by_rank;
  for (unsigned v=1; v<size; ++v) {
    words[v]=words[v&(v-1)] ^ labels[std::countr_zero(v)];
    Basis pivots{};
    for (Mask row:labels) ranks[v]+=insert(pivots,product(words[v]&row,labels));
    by_rank[ranks[v]].push_back(v);
  }
  // Each seed is a whole contraction-rank class. Cardinality and rank
  // order the classes without introducing a basis-dependent tie break.
  std::vector<std::pair<unsigned,unsigned>> seed_order;
  for (const auto& [rank, points]:by_rank) seed_order.emplace_back(points.size(),rank);
  std::sort(seed_order.begin(),seed_order.end());
  using Signature = std::vector<unsigned>;
  std::map<Signature,std::vector<unsigned>> classes;
  for (unsigned v=1; v<size; ++v) {
    Signature signature{ranks[v]}; unsigned seed_count=0;
    for (const auto& [count,rank]:seed_order) {
      if (seed_count+count>128) break;
      auto offset=signature.size(); signature.resize(offset+q+1);
      for (unsigned s:by_rank.at(rank)) ++signature[offset+ranks[v^s]];
      seed_count+=count;
    }
    classes[std::move(signature)].push_back(v);
  }
  std::vector<std::pair<unsigned, Signature>> order;
  for (const auto& [signature,points]:classes) order.emplace_back(points.size(),signature);
  std::sort(order.begin(),order.end());
  Basis span{}; unsigned dimension=0;
  std::vector<unsigned> points,colors;
  for (unsigned i=0; i<order.size() && dimension<q; ++i) {
    const auto& part=classes.at(order[i].second);
    Basis trial=span; unsigned added=0;
    for (unsigned x:part) added+=insert(trial,x);
    if (!added) continue;
    if (points.size()+part.size()>cap) {
      std::cout << "{\"grouped\":false,\"q\":" << q << "}\n"; return;
    }
    span=trial; dimension+=added;
    for (unsigned x:part) { points.push_back(x); colors.push_back(4+i); }
  }
  if (dimension!=q) throw std::logic_error("Primal vectors do not span");
  bliss::Graph graph;
  std::vector<unsigned> primal;
  for (unsigned color:colors) primal.push_back(graph.add_vertex(color));
  std::map<unsigned,unsigned> dual;
  for (unsigned i=0; i<points.size(); ++i) for (unsigned j=i; j<points.size(); ++j) {
    const unsigned f=product(words[points[i]]&words[points[j]],labels);
    if (!dual.contains(f)) dual.emplace(f, graph.add_vertex(0));
    const unsigned vertex=graph.add_vertex(i==j ? 1 : 2);
    graph.add_edge(vertex,primal[i]);
    if (j!=i) graph.add_edge(vertex,primal[j]);
    graph.add_edge(vertex,dual.at(f));
  }
  Basis dual_span{}; unsigned dual_dimension=0;
  for (const auto& [f,vertex]:dual) {
    dual_dimension+=insert(dual_span,f);
    for (unsigned i=0; i<points.size(); ++i)
      if (std::popcount(f & points[i]) & 1U) graph.add_edge(vertex,primal[i]);
  }
  if (dual_dimension!=q) throw std::logic_error("Contractions do not span dual");
  graph.set_splitting_heuristic(bliss::Graph::shs_fsm);
  bliss::Stats stats;
  const auto* canonical=graph.canonical_form(stats,nullptr,nullptr);
  if (!canonical) throw std::runtime_error("No canonical labeling");
  std::vector<unsigned> indices(points.size());std::iota(indices.begin(),indices.end(),0U);
  std::sort(indices.begin(),indices.end(),[&](auto a,auto b){return canonical[primal[a]]<canonical[primal[b]];});
  Basis pivots{};std::vector<std::uint32_t> basis;
  for(auto i:indices) if(insert(pivots,points[i])) basis.push_back(points[i]);
  const auto key=utsp::interleaved_tensor_words_from_labels(labels,basis);
  std::cout << "{\"grouped\":true,\"q\":" << q << ",\"primal\":" << points.size()
            << ",\"vertices\":" << graph.get_nof_vertices() << ",\"key\":[";
  for(unsigned i=0;i<key.size();++i) std::cout << (i ? "," : "") << key[i];
  std::cout << "],\"basis_in_logical_rows\":[";
  for (unsigned i=0; i<basis.size(); ++i) {
    unsigned physical=0;
    for (unsigned j=0; j<q; ++j) if ((basis[i]>>j)&1U) physical |= 1U<<logical_indices[j];
    std::cout << (i ? "," : "") << physical;
  }
  std::cout << "]}\n";
}

int main(int argc,char** argv) {
  try {
    const unsigned cap=argc==2 ? std::stoul(argv[1]) : 128;
    if (argc>2 || !cap || cap>256) throw std::runtime_error("Invalid primal-size cap");
    for (std::string line; std::getline(std::cin,line);) {
      std::istringstream input(line); std::vector<Mask> rows;
      for (Mask row; input>>row;) rows.push_back(row);
      if (!input.eof()) throw std::runtime_error("Invalid row input");
      group(rows,cap);
    }
  }catch(const std::exception& e){std::cerr << e.what() << '\n';return 1;}
}
