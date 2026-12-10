#pragma once
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <numeric>
#include <stdexcept>

// Double transpositions on the support of a parent word of weight four
// stabilize the physical code. Keep one hyperplane normal per generated orbit.
class ParentNormalOrbits {
    using Row = std::uint32_t;
    static constexpr unsigned size = 1U << 11;
    std::array<unsigned short, size> leader{};
    bool contains_four = false;
    bool dual_contains_four = false;

    unsigned find(unsigned v) {
        while (leader[v] != v) {
            leader[v] = leader[leader[v]];
            v = leader[v];
        }
        return v;
    }

    void join(unsigned x, unsigned y) {
        const unsigned a = find(x), b = find(y);
        leader[std::max(a,b)] = std::min(a,b);
    }

public:
    ParentNormalOrbits(const std::array<Row,11>& rows, unsigned n) {
        std::iota(leader.begin(),leader.end(),0U);
        std::array<unsigned,32> column{};
        std::array<bool,size> difference{};
        for (unsigned j=0; j<n; ++j) {
            for (unsigned i=0; i<rows.size(); ++i) column[j] |= ((rows[i]>>j)&1U)<<i;
            for (unsigned k=0; k<j; ++k) {
                const auto delta = column[j]^column[k];
                if (!delta) throw std::runtime_error("source is not projective");
                if (difference[delta]) dual_contains_four = true;
                difference[delta] = true;
            }
        }
        const Row unit = static_cast<Row>((std::uint64_t(1)<<n)-1);
        Row word = 0;
        for (unsigned index=1; index<size; ++index) {
            word ^= rows[std::countr_zero(index)];
            const unsigned weight = std::popcount(word);
            if (weight!=4 && n-weight!=4) continue;
            contains_four = true;
            Row bits = weight==4 ? word : word^unit;
            std::array<unsigned,4> labels{};
            for (auto& label:labels) {
                label=column[std::countr_zero(bits)];
                bits &= bits-1;
            }
            const unsigned ell1=labels[0]^labels[1], ell2=labels[0]^labels[2];
            if ((ell1^labels[2]^labels[3])!=0) throw std::runtime_error("nonisotropic weight-four word");
            const unsigned coeff=index^(index>>1);
            for (unsigned normal=1; normal<size; ++normal) {
                if (!(std::popcount(normal&coeff)&1)) continue;
                join(normal,normal^ell1);
                join(normal,normal^ell2);
            }
        }
        for (unsigned i=0; i<size; ++i) leader[i]=find(i);
        if (leader[0]!=0) throw std::runtime_error("zero in nontrivial orbit");
    }

    bool reject_parent() const { return !contains_four && dual_contains_four; }
    bool represents(unsigned normal) const { return leader[normal]==normal; }
    unsigned representative(unsigned normal) const { return leader[normal]; }
};
