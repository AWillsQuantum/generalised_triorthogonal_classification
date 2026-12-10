#define main prefix_prototype_cli_main
#include "../../baseline/prefix_worker.cpp"
#undef main
#include "../../baseline/exact_native/marked_code_canonical.hpp"
#include <map>
#include <sstream>
#include <string>

using Signature = std::map<std::vector<Mask>, std::string>;

template<class Level>
Signature signature(const utsp::LabelSpace& space, const Level& level) {
    if (level.representatives.size() != level.canonical_keys.size() ||
        level.representatives.size() != level.orbit_sizes.size())
        throw std::runtime_error("Misaligned level serialization");
    Signature result;
    d2_exact::ExactCount sum;
    for (unsigned i=0; i<level.representatives.size(); ++i) {
        const auto& rows=level.representatives[i];
        if (rows.size()!=level.dimension || utsp::gf2_rank(rows)!=rows.size())
            throw std::runtime_error("Invalid logical representative dimension");
        std::vector<Mask> labels;
        for (auto row:rows) labels.push_back(utsp::linear_combination(row,space.quotient_basis));
        for (auto h:space.stabilizer_basis)
            for (auto a:labels) for (auto b:labels)
                if (std::popcount(h&a&b)%2)
                    throw std::runtime_error("Representative is not common-isotropic");
        std::ostringstream value;value<<level.orbit_sizes[i];
        if (!result.emplace(level.canonical_keys[i],value.str()).second)
            throw std::runtime_error("Duplicate canonical orbit key");
        sum+=level.orbit_sizes[i];
    }
    if (sum!=level.weighted_subspace_count)
        throw std::runtime_error("Orbit sum differs from weighted census");
    return result;
}

int main() {
    try {
        struct Case {unsigned n,maximum_q,workers;std::vector<Mask> checks;};
        const std::vector<Case> cases{
            {8,6,1,{255}},
            {10,5,1,{1023}},
            {12,5,1,{3855,4080}},
            {16,5,1,{61455,61680,65280}},
            {16,4,3,{52239,61680,65280}},
            {20,4,3,{577344,314559,153336,103879,16191}},
            {22,3,1,{4194303}},
            {22,3,3,{2461263,1398451,842556,246768,16368}},
        };
        unsigned levels=0,orbits=0,empty=0;
        for (const auto& test:cases) {
            auto space=label_space(test.n,test.checks);
            unsigned visited=0;
            d2_prefix::enumerate_isotropic_subspace_orbit_levels(
                space,test.maximum_q,[&](const d2_prefix::IsotropicOrbitLevel& level) {
                    if (level.dimension!=++visited)
                        throw std::runtime_error("Missing or reordered callback level");
                    // A nested exact restart probes that callback serialization
                    // has not mutated the prefix state for the next level.
                    auto exact=d2_exact::enumerate_isotropic_subspace_orbits(
                        space,level.dimension,2);
                    if (signature(space,level)!=signature(space,exact) ||
                        level.support_automorphism_group_order!=exact.support_automorphism_group_order ||
                        level.weighted_subspace_count!=exact.weighted_subspace_count)
                        throw std::runtime_error("Prefix canonical orbit set or weights differ");
                    if (level.filtered_degenerate_children || level.filtered_nonprimitive_children ||
                        level.filtered_target_children || level.used_complete_primitive_target_recognizer)
                        throw std::runtime_error("Unexpected filtered branch");
                    ++levels;orbits+=level.representatives.size();
                    empty+=level.representatives.empty();
                },test.workers);
            if (visited!=test.maximum_q)
                throw std::runtime_error("Missing terminal callbacks");
            std::cerr<<"checked n="<<test.n<<" r="<<test.checks.size()
                     <<" through q="<<test.maximum_q<<" workers="<<test.workers<<'\n';
        }
        std::cout<<"{\"status\":\"PASS\",\"check_spaces\":"<<cases.size()
                 <<",\"levels\":"<<levels<<",\"canonical_orbits_compared\":"<<orbits
                 <<",\"empty_levels\":"<<empty<<"}\n";
    } catch (const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
