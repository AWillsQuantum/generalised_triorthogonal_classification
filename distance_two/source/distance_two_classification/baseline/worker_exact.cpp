#include "utsp/native_core.hpp"
#include "tensor_graph_extended.hpp"
#include "exact_native/marked_code_canonical.hpp"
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
        if (argc < 5) throw std::runtime_error("Usage: worker n logical_dimension orbits|raw|count check_rows...");
        const unsigned n = std::stoul(argv[1]), q = std::stoul(argv[2]);
        const std::string mode = argv[3];
        if (n > 63 || n < 1 || q < 1 || q > 11 || (mode != "orbits" && mode != "raw" && mode != "count")) throw std::runtime_error("Outside implemented row-mask or output-dimension range");
        std::vector<Mask> checks;
        for (int i = 4; i < argc; ++i) checks.push_back(std::stoull(argv[i]));
        const auto space = label_space(n, checks);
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
            if (mode == "count") return;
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
            const auto canonical = intrinsic.size() <= 6 ? utsp::canonicalize_cubic_tensor_from_labels(intrinsic) : tensor_graph_canonical(intrinsic);
            std::cout << "{\"kind\":\"candidate\",\"n\":" << n << ",\"k\":" << q << ",\"r\":" << checks.size()
                      << ",\"intrinsic_k\":" << intrinsic.size() << ",\"d_Z\":2,\"error_coefficient\":" << error_coefficient
                      << ",\"canonicalization\":\"" << (intrinsic.size() <= 6 ? "lexicographic" : "pairing-product-graph-v1") << "\",\"orbit_size\":" << orbit_size << ",\"output_words\":";
            list(canonical.canonical_key_words);
            std::cout << ",\"logical_rows\":"; list(labels);
            std::cout << ",\"check_rows\":"; list(checks);
            std::cout << "}\n";
        };
        d2_exact::ExactCount weighted = 0;
        if (q > space.quotient_dimension()) {
            weighted = 0;
        } else if (mode == "orbits") {
            const auto level = d2_exact::enumerate_isotropic_subspace_orbits(space, q);
            weighted = level.weighted_subspace_count;
            for (unsigned i = 0; i < level.representatives.size(); ++i) visit(level.representatives[i], level.orbit_sizes[i]);
        } else {
            (void)utsp::enumerate_totally_isotropic_subspaces(space, q,
                [&](std::span<const Mask> coefficients, std::span<const Mask>) { visit(coefficients, 1); });
            weighted = seen;
        }
        std::cout << "{\"kind\":\"census\",\"mode\":\"" << mode << "\",\"n\":" << n << ",\"k\":" << q
                  << ",\"r\":" << checks.size() << ",\"quotient_dimension\":" << space.quotient_dimension()
                  << ",\"representatives\":" << seen << ",\"weighted_subspaces\":" << weighted
                  << ",\"weighted_projective\":" << weighted_projective << ",\"weighted_nonzero\":" << weighted_nonzero
                  << ",\"projective_representatives\":" << projective << ",\"nonzero_representatives\":" << nonzero << "}\n";
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n'; return 1;
    }
}
