#include "fourword_selector.hpp"
#include "parent_normal_orbits.hpp"
#include <optional>

class OrbitFourWordSelector {
    ParentNormalOrbits orbits;
    std::optional<FourWordSelector> weight_rule;
public:
    OrbitFourWordSelector(const std::array<std::uint32_t,11>& rows,unsigned n) : orbits(rows,n) {
        if (!orbits.reject_parent()) weight_rule.emplace(rows,n);
    }
    bool accept(unsigned normal) {
        return weight_rule && orbits.represents(normal) && weight_rule->accept(normal);
    }
};

// Use the same input validation, physical restriction and orbit invariant
// as the unpruned control. Only the acceptance predicate changes.
#define FourWordSelector OrbitFourWordSelector
#include "restrict_selected.cpp"
