#pragma once
#include <map>
#include <unordered_set>
#include <vector>

// Coordinates are relative to the extension basis of P^perp/P for all check
// forms at once. Distinct full columns are necessary for a projective flag.
class ProjectiveExtensions {
  using Mask = utsp::Mask;
  using Basis = std::vector<Mask>;
  bool possible_ = true;
  std::unordered_set<Mask> differences_;
  std::vector<Basis> forms_;
  std::vector<Basis> capacity_groups_;
  unsigned capacity_;
public:
  ProjectiveExtensions(const utsp::LabelSpace& space, const Basis& logical,
                       const Basis& physical_lifts, unsigned remaining_after_child)
    : capacity_(1U << remaining_after_child) {
    std::map<std::pair<Mask,Mask>,Basis> groups;
    for (unsigned j=0;j<space.points.size();++j) {
      Mask current=0, possible=0;
      for (unsigned i=0;i<logical.size();++i) current|=((logical[i]>>j)&1U)<<i;
      for (unsigned i=0;i<physical_lifts.size();++i) possible|=((physical_lifts[i]>>j)&1U)<<i;
      groups[{space.points[j],current}].push_back(possible);
    }
    for (const auto& [key, columns]:groups) {
      if (columns.size()>2*capacity_) { possible_=false; return; }
      if (columns.size()>capacity_) capacity_groups_.push_back(columns);
      for (unsigned i=0;i<columns.size();++i) {
        for (unsigned j=0;j<i;++j) {
          const Mask d=columns[i]^columns[j];
          if (!d) { possible_=false; return; }
          differences_.insert(d);
        }
      }
    }
    if (differences_.empty() || remaining_after_child==0) return;
    for (const auto h:space.stabilizer_basis) {
      Basis form;
      for (const auto x:physical_lifts) {
        Mask row=0;
        for (unsigned i=0;i<physical_lifts.size();++i)
          row|=Mask(std::popcount(h&x&physical_lifts[i])&1U)<<i;
        form.push_back(row);
      }
      forms_.push_back(std::move(form));
    }
  }
  bool possible() const { return possible_; }
  bool admits(Mask extension) const {
    for (const auto& columns:capacity_groups_) {
      unsigned ones=0;
      for (const Mask word:columns) ones+=std::popcount(word&extension)&1U;
      if (ones>capacity_ || columns.size()-ones>capacity_) return false;
    }
    // Every future added row must annihilate B_h(extension,-) for every h.
    // A coincident pair whose difference is in their span can never separate.
    Mask span[16]={0};
    unsigned size=1;
    for (const auto& form:forms_) {
      const Mask f=utsp::linear_combination(extension,form);
      for (unsigned i=0;i<size;++i) {
        span[size+i]=span[i]^f;
        if (differences_.count(span[size+i])) return false;
      }
      size*=2;
    }
    return true;
  }
};
