// Helper prefix copied from the audited raw worker; include relocated, no main.
#include "utsp/native_core.hpp"
#include "../marked_layers/marked_code_canonical.hpp"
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

