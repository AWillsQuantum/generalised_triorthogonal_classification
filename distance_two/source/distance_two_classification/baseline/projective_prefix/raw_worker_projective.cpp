#include "utsp/native_core.hpp"
#include "marked_code_canonical.hpp"
#include "utsp/tensor_canonical.hpp"
#include <algorithm>
#include <bit>
#include <cstdlib>
#include <iostream>
#include <set>
#include <sstream>
#include <stdexcept>
#include <vector>

using utsp::Mask;

utsp::LabelSpace label_space(unsigned n, const std::vector<Mask>& checks) {
    utsp::LabelSpace result;
    result.ambient_dimension = checks.size();
    result.coordinate_masks = checks;
    result.stabilizer_basis = utsp::rref_basis(checks);
    if (result.stabilizer_basis.size() != checks.size()) throw std::runtime_error("Dependent checks");
    for (unsigned j = 0; j < n; ++j) {
        unsigned point = 0;
        for (unsigned i = 0; i < checks.size(); ++i) point |= ((checks[i] >> j) & 1) << i;
        if (!point) throw std::runtime_error("Zero syndrome omitted from baseline domain");
        result.points.push_back(point);
    }
    std::vector<Mask> equations = checks;
    for (unsigned i = 0; i < checks.size(); ++i) {
        if (std::popcount(checks[i]) % 2) throw std::runtime_error("Odd check");
        for (unsigned j = i + 1; j < checks.size(); ++j) {
            equations.push_back(checks[i] & checks[j]);
            if (std::popcount(checks[i] & checks[j]) % 2) throw std::runtime_error("Odd check pair");
            for (unsigned k = j + 1; k < checks.size(); ++k)
                if (std::popcount(checks[i] & checks[j] & checks[k]) % 2) throw std::runtime_error("Odd check triple");
        }
    }
    auto span = result.stabilizer_basis;
    for (auto row : utsp::nullspace_basis(equations, n)) {
        if (auto reduced = utsp::reduce_vector(row, span)) {
            result.quotient_basis.push_back(reduced);
            span.push_back(reduced);
            span = utsp::rref_basis(span);
        }
    }
    for (auto check : checks) {
        std::vector<Mask> form;
        for (auto a : result.quotient_basis) {
            Mask row = 0;
            for (unsigned j = 0; j < result.quotient_dimension(); ++j)
                row |= Mask(std::popcount(a & result.quotient_basis[j] & check) % 2) << j;
            form.push_back(row);
        }
        result.bilinear_form_rows.push_back(form);
    }
    return result;
}

void list(std::span<const Mask> values) {
    std::cout << '[';
    for (unsigned i = 0; i < values.size(); ++i) std::cout << (i ? "," : "") << values[i];
    std::cout << ']';
}

int main(int argc, char** argv) {
    try {
        if (argc < 4) throw std::runtime_error("Usage: raw-prefix-worker-q13 n maximum_logical_dimension check_rows...");
        const unsigned n=std::stoul(argv[1]),maximum_q=std::stoul(argv[2]);
        if (n < 8 || n > 28 || n%2 || maximum_q < 1 || maximum_q > 13)
            throw std::runtime_error("Outside implemented row-mask or output-dimension range");
        const std::string mode="orbits";
        unsigned augmentation_threads=1;
        if (const char* setting=std::getenv("D2_PREFIX_THREADS")) {
            std::size_t consumed=0;
            const auto parsed=std::stoul(setting,&consumed);
            if (consumed!=std::string(setting).size() || parsed<1 || parsed>256)
                throw std::runtime_error("D2_PREFIX_THREADS must be an integer in 1..256");
            augmentation_threads=parsed;
        }
        std::vector<Mask> checks;
        for (int i=3;i<argc;++i) checks.push_back(std::stoull(argv[i]));
        if (checks.size()!=1 || checks.front()!=(Mask{1}<<n)-1)
            throw std::runtime_error("Projective-feasibility prototype supports unit-check H only");
        const auto space=label_space(n,checks);
        d2_exact::ExactCount last_pruned_count=0;
        auto visit_level=[&](const d2_projective::IsotropicOrbitLevel& level) {
        const unsigned q=level.dimension;
        last_pruned_count=level.pruned_extension_orbit_attempts;
        d2_exact::ExactCount seen = 0, projective = 0, nonzero = 0;
        d2_exact::ExactCount weighted_projective = 0, weighted_nonzero = 0;
        auto visit = [&](std::span<const Mask> coefficients, const d2_exact::ExactCount& orbit_size) {
            ++seen;
            std::vector<Mask> labels;
            for (auto row : coefficients) labels.push_back(utsp::linear_combination(row, space.quotient_basis));
            std::set<Mask> columns;
            std::vector<Mask> logical_columns;
            for (unsigned j = 0; j < n; ++j) {
                Mask logical = 0;
                for (unsigned i = 0; i < labels.size(); ++i) logical |= ((labels[i] >> j) & 1) << i;
                logical_columns.push_back(logical);
                columns.insert(logical | (Mask(space.points[j]) << q));
            }
            if (columns.size() != n) return;
            ++projective;
            weighted_projective += orbit_size;
            unsigned error_coefficient = 0;
            for (unsigned i = 0; i < n; ++i)
                for (unsigned j = i + 1; j < n; ++j)
                    error_coefficient += space.points[i] == space.points[j] && logical_columns[i] != logical_columns[j];
            if (!error_coefficient) return;
            const auto tensor = utsp::cubic_tensor_words(labels);
            if (std::all_of(tensor.begin(), tensor.end(), [](Mask word) { return word == 0; })) return;
            ++nonzero;
            weighted_nonzero += orbit_size;

            auto complement = utsp::tensor_radical_basis(labels);
            std::vector<Mask> intrinsic;
            for (unsigned i = 0; i < q; ++i) {
                auto extended = complement;
                extended.push_back(Mask(1) << i);
                if (utsp::gf2_rank(complement) == utsp::gf2_rank(extended)) continue;
                complement = extended;
                intrinsic.push_back(labels[i]);
            }
            if (intrinsic.empty()) return;
            std::cout << "{\"kind\":\"raw_candidate\",\"n\":" << n << ",\"k\":" << q << ",\"r\":" << checks.size()
                      << ",\"intrinsic_k\":" << intrinsic.size() << ",\"d_Z\":2,\"error_coefficient\":" << error_coefficient
                      << ",\"orbit_size\":" << orbit_size;
            std::cout << ",\"logical_rows\":"; list(labels);
            std::cout << ",\"check_rows\":"; list(checks);
            std::cout << "}\n";
        };

        for (unsigned i=0;i<level.representatives.size();++i)
            visit(level.representatives[i],level.orbit_sizes[i]);
        // Full weighted counts are a separate analytic symplectic fact, not
        // counts from this pruned traversal. No full orbit count is claimed.
        const unsigned m=(n-2)/2;
        d2_exact::ExactCount analytic=0;
        if (q<=m) {
            d2_exact::ExactCount numerator=1,denominator=1;
            for (unsigned i=0;i<q;++i) {
                numerator=numerator*d2_exact::ExactCount((Mask{1}<<(2*m-i))-(Mask{1}<<i));
                denominator=denominator*d2_exact::ExactCount((Mask{1}<<q)-(Mask{1}<<i));
            }
            if (numerator%denominator!=0) throw std::logic_error("Nonintegral symplectic formula");
            analytic=numerator/denominator;
        }
        std::cout << "{\"kind\":\"projective_census\",\"schema\":\"d2-projective-feasible-census-v1\",\"mode\":\"projective-orbits\",\"n\":" << n << ",\"k\":" << q
                  << ",\"r\":" << checks.size() << ",\"quotient_dimension\":" << space.quotient_dimension()
                  << ",\"retained_predicate\":\"R contains no weight-two word\",\"projective_domain_complete\":true"
                  << ",\"retained_representatives\":" << seen << ",\"weighted_retained_subspaces\":" << level.weighted_subspace_count
                  << ",\"pruned_extension_orbit_attempts_cumulative\":" << level.pruned_extension_orbit_attempts
                  << ",\"full_isotropic_orbit_count\":null,\"analytic_full_weighted_isotropic_subspaces\":" << analytic
                  << ",\"weighted_projective\":" << weighted_projective << ",\"weighted_nonzero\":" << weighted_nonzero
                  << ",\"projective_representatives\":" << projective << ",\"nonzero_representatives\":" << nonzero << "}\n" << std::flush;

        };
        if (space.quotient_dimension())
            d2_projective::enumerate_isotropic_subspace_orbit_levels(
                space,std::min(maximum_q,space.quotient_dimension()),visit_level,augmentation_threads);
        for (unsigned q=space.quotient_dimension()+1;q<=maximum_q;++q) {
            d2_projective::IsotropicOrbitLevel empty;
            empty.dimension=q;
            empty.pruned_extension_orbit_attempts=last_pruned_count;
            visit_level(empty);
        }
    } catch (const std::exception& e) {
        std::cerr<<e.what()<<'\n';return 1;
    }
}
