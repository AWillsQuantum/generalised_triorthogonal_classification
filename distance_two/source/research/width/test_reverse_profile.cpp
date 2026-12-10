#include "reverse.hpp"
#include <stdexcept>

static void require(bool v) { if (!v) throw std::runtime_error("profile regression"); }

static void run(const gt_width::Matrix& m, bool distinct) {
    const gt_width::reverse::CheckProfile p(m);
    require(p.distinct_syndromes()==distinct);
    for (gt_width::Word subset=0; subset<(gt_width::Word{1}<<m.n()); ++subset) {
        gt_width::BinaryBasis direct;
        for (int j=0; j<m.n(); ++j)
            if (subset & (gt_width::Word{1}<<j)) direct.add(m.columns()[j]>>m.outputs());
        for (int limit=-1; limit<=p.rank()+1; ++limit)
            require(p.rank_at_most(subset,limit)==(direct.rank()<=limit));
    }
}

int main() {
    const gt_width::Matrix distinct({"10000000","01010101","00110011","00001111"},1);
    const gt_width::Matrix repeated({"10001000","01010100","00110010","00000001"},1);
    run(distinct,true);
    run(repeated,false);
    const gt_width::reverse::CheckProfile p(distinct);
    // Replace one check by its sum with the next check; change the output.
    const gt_width::Matrix rebased({"00000001","01100110","00110011","00001111"},1);
    require(p.matches(rebased));
    require(!p.matches(repeated));
    const gt_width::reverse::CheckProfile q(repeated);
    bool refused=false;
    try { gt_width::reverse::decide(rebased,q,3); }
    catch (const std::invalid_argument&) { refused=true; }
    require(refused);
}
