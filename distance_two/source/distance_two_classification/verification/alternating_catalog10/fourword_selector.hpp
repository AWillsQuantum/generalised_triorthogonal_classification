#pragma once
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <limits>
#include <unordered_map>
#include <vector>

// If a weight-four vector y is in S^perp outside S, then <S,y> is a
// projective, isotropic extension. The mark below depends only on S and
// coordinate intersections. Every child orbit therefore retains an extension.
class FourWordSelector {
    using Mask=std::uint32_t;
    struct Mark { Mask word; int coefficient; };
    std::array<std::vector<Mark>,2048> by_syndrome;
    bool parent_has_four=false;
    std::vector<Mark> choices;
public:
    explicit FourWordSelector(const std::array<Mask,11>& rows,unsigned n) {
        const Mask unit=static_cast<Mask>((std::uint64_t(1)<<n)-1);
        std::unordered_map<Mask,int> in_parent;
        std::array<Mask,2048> span{};
        for (unsigned c=1;c<2048;++c) {
            span[c]=span[c&(c-1)] ^ rows[std::countr_zero(c)];
            for (auto y:{span[c],span[c]^unit})
                if (std::popcount(y)==4) in_parent.emplace(y,static_cast<int>(c));
        }
        parent_has_four=!in_parent.empty();
        std::array<unsigned,32> cols{};
        for (unsigned j=0;j<n;++j)
            for (unsigned i=0;i<11;++i) cols[j]|=((rows[i]>>j)&1U)<<i;
        for (unsigned i=0;i<n;++i) for (unsigned j=0;j<i;++j)
        for (unsigned k=0;k<j;++k) for (unsigned l=0;l<k;++l) {
            unsigned s=cols[i]^cols[j]^cols[k]^cols[l];
            Mask y=(Mask(1)<<i)|(Mask(1)<<j)|(Mask(1)<<k)|(Mask(1)<<l);
            int coefficient=-1;
            if (s==0) {
                auto it=in_parent.find(y);
                if (it!=in_parent.end()) coefficient=it->second;
            }
            by_syndrome[s].push_back({y,coefficient});
        }
    }

    bool accept(unsigned normal) {
        // Every y with nonzero syndrome can belong to a child dual only
        // when that syndrome equals the child's defining normal.
        if (!parent_has_four)
            return by_syndrome[0].empty() && by_syndrome[normal].empty();
        choices.clear();
        bool has_mark_in_extension=false;
        for (auto m:by_syndrome[0]) {
            if (m.coefficient>=0) {
                if (std::popcount(static_cast<unsigned>(m.coefficient)&normal)%2==0) continue;
                has_mark_in_extension=true;
            }
            choices.push_back(m);
        }
        if (!has_mark_in_extension)
            return choices.empty() && by_syndrome[normal].empty();
        choices.insert(choices.end(),by_syndrome[normal].begin(),by_syndrome[normal].end());
        std::array<unsigned,3> best;
        best.fill(std::numeric_limits<unsigned>::max());
        bool retains=false;
        for (const auto& mark:choices) {
            std::array<unsigned,3> intersections{};
            for (const auto& other:choices) {
                const unsigned size=std::popcount(mark.word&other.word);
                if (size>0 && size<4) ++intersections[3-size];
            }
            if (intersections<best) { best=intersections;retains=false; }
            if (intersections==best && mark.coefficient>=0) retains=true;
        }
        return retains;
    }
};
