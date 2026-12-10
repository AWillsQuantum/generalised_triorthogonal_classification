#include "utsp/native_core.hpp"
#include "prefix_native/marked_code_canonical.hpp"
#include <algorithm>
#include <bit>
#include <cstdlib>
#include <iostream>
#include <set>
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

int main(int argc, char** argv) {
  try {
    if (argc < 4) throw std::runtime_error("Usage: prefix-worker n maximum_q checks...");
    const unsigned n = std::stoul(argv[1]), maximum_q = std::stoul(argv[2]);
    std::vector<Mask> checks;
    for (int i=3;i<argc;++i) checks.push_back(std::stoull(argv[i]));
    const auto space = label_space(n,checks);
    unsigned augmentation_threads=1;
    if (const char* setting=std::getenv("D2_PREFIX_THREADS")) {
      std::size_t consumed=0;
      const auto parsed=std::stoul(setting,&consumed);
      if (consumed!=std::string(setting).size() || parsed<1 || parsed>256)
        throw std::runtime_error("D2_PREFIX_THREADS must be an integer in 1..256");
      augmentation_threads=parsed;
    }
    const bool repeated_syndromes=std::set<unsigned>(space.points.begin(),space.points.end()).size()<space.points.size();
    auto visit_level = [&](const d2_prefix::IsotropicOrbitLevel& level) {
      d2_exact::ExactCount weighted_projective=0,weighted_nonzero=0;
      unsigned projective=0,nonzero=0;
      const unsigned q=level.dimension;
      for (unsigned index=0;index<level.representatives.size();++index) {
        const auto& coefficients=level.representatives[index];
        std::vector<Mask> labels;
        for (auto row: coefficients) labels.push_back(utsp::linear_combination(row,space.quotient_basis));
        std::set<Mask> columns;
        for (unsigned j=0;j<n;++j) {
          Mask column=Mask(space.points[j])<<q;
          for (unsigned i=0;i<q;++i) column|=((labels[i]>>j)&1)<<i;
          columns.insert(column);
        }
        if (columns.size()!=n) continue;
        ++projective;
        weighted_projective+=level.orbit_sizes[index];
        if (!repeated_syndromes) continue;
        const auto tensor=utsp::cubic_tensor_words(labels);
        if (std::all_of(tensor.begin(),tensor.end(),[](auto x){return x==0;})) continue;
        ++nonzero;
        weighted_nonzero+=level.orbit_sizes[index];
      }
      std::cout<<"{\"n\":"<<n<<",\"r\":"<<checks.size()<<",\"k\":"<<q
               <<",\"representatives\":"<<level.representatives.size()
               <<",\"weighted_subspaces\":"<<level.weighted_subspace_count
               <<",\"projective_representatives\":"<<projective
               <<",\"nonzero_representatives\":"<<nonzero
               <<",\"weighted_projective\":"<<weighted_projective
               <<",\"weighted_nonzero\":"<<weighted_nonzero<<"}\n"<<std::flush;
    };
    if (space.quotient_dimension()) {
      const unsigned limit=std::min(maximum_q,space.quotient_dimension());
      if (std::getenv("D2_PREFIX_SINGLE")) {
        for (unsigned q=1;q<=limit;++q)
          visit_level(d2_prefix::enumerate_isotropic_subspace_orbits(space,q,augmentation_threads));
      } else {
        d2_prefix::enumerate_isotropic_subspace_orbit_levels(space,limit,visit_level,augmentation_threads);
      }
    }
    for (unsigned q=space.quotient_dimension()+1;q<=maximum_q;++q) {
      d2_prefix::IsotropicOrbitLevel empty;
      empty.dimension=q;
      visit_level(empty);
    }
  } catch (const std::exception& e) {
    std::cerr<<e.what()<<'\n';return 1;
  }
}
