"""Generate an isolated invariant-weight-layer canonicalizer from frozen prefix sources."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
base=HERE.parent
source=base/'prefix_native/marked_code_canonical.cpp'
header=base/'prefix_native/marked_code_canonical.hpp'
s=source.read_text().replace('namespace d2_prefix','namespace d2_layers')
h=header.read_text().replace('namespace d2_prefix','namespace d2_layers')
h=h.replace('std::uint64_t canonical_search_nodes = 0;', 'std::uint64_t canonical_search_nodes = 0;\n  std::uint64_t selected_word_vertices = 0;\n  std::uint64_t selected_incidence_edges = 0;',1)
start=s.index('  const auto stabilizer_words =\n',s.index('MarkedCodeCanonicalForm canonicalize_marked_code('))
end=s.index('\n  bliss::Graph graph;',start)
replacement='''  // Include complete positive-weight layers, stopping only after a whole
  // layer has been processed and its accumulated span has the target rank.
  // This selection is invariant under every coordinate permutation.
  auto spanning_layers = [&](std::span<const Mask> words, unsigned target_rank) {
    std::vector<bool> chosen(words.size(), false);
    std::array<Mask, 64> pivots{};
    unsigned rank = 0;
    for (unsigned weight = 1; rank < target_rank && weight <= label_space.points.size(); ++weight) {
      for (std::size_t i = 0; i < words.size(); ++i) {
        if (std::popcount(words[i]) != weight) continue;
        chosen[i] = true;
        Mask value = words[i];
        while (value) {
          const unsigned pivot = 63U - std::countl_zero(value);
          if (pivots[pivot]) value ^= pivots[pivot];
          else { pivots[pivot] = value; ++rank; break; }
        }
      }
    }
    if (rank != target_rank) throw std::logic_error("Selected layers did not span the code");
    return chosen;
  };
  const auto selected_h = spanning_layers(
      std::span<const Mask>(codewords).first(stabilizer_count),
      label_space.stabilizer_basis.size());
  const auto selected_r = spanning_layers(codewords, full_basis.size());
  std::vector<Mask> stabilizer_words, nonstabilizer_words;
  for (std::size_t i = 0; i < codewords.size(); ++i) {
    if (!selected_r[i] && !(i < stabilizer_count && selected_h[i])) continue;
    (i < stabilizer_count ? stabilizer_words : nonstabilizer_words).push_back(codewords[i]);
  }
'''
s=s[:start]+replacement+s[end:]
needle='  result.canonical_search_nodes = statistics.get_nof_nodes();\n  return result;'
replace='''  result.canonical_search_nodes = statistics.get_nof_nodes();
  result.selected_word_vertices = stabilizer_words.size() + nonstabilizer_words.size();
  for (auto word : stabilizer_words) result.selected_incidence_edges += std::popcount(word);
  for (auto word : nonstabilizer_words) result.selected_incidence_edges += std::popcount(word);
  return result;'''
assert s.count(needle)==1
s=s.replace(needle,replace)
(HERE/'marked_code_canonical.cpp').write_text(s)
(HERE/'marked_code_canonical.hpp').write_text(h)
worker=base/'staged_native/raw_prefix_worker_q13.cpp'
w=worker.read_text().replace('#include "../prefix_native/marked_code_canonical.hpp"','#include "marked_code_canonical.hpp"').replace('d2_prefix::','d2_layers::')
(HERE/'raw_worker_layers.cpp').write_text(w)
(HERE/'generated-inputs.json').write_text(json.dumps({str(p.relative_to(base)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [source,header,worker,Path(__file__)]},indent=2)+'\n')
