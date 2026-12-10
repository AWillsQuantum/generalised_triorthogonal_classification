#pragma once

#include "utsp/native_core.hpp"
#include "../exact_native/exact_count.hpp"

#include <cstdint>
#include <functional>
#include <span>
#include <vector>

namespace d2_projective {
using d2_exact::ExactCount;
using namespace utsp;

struct MarkedCodeCanonicalForm {
  // Exact canonical serialization of (G_0, <G_0,U>).  Equality of these
  // words is equivalent to pointed-support equivalence of U.
  std::vector<Mask> key_words;
  std::vector<std::vector<Mask>> quotient_automorphism_generators;
  ExactCount automorphism_group_order = 1;
  std::uint64_t canonical_search_nodes = 0;
  std::uint64_t selected_word_vertices = 0;
  std::uint64_t selected_incidence_edges = 0;
};

struct IsotropicOrbitLevel {
  ExactCount pruned_extension_orbit_attempts = 0;
  std::uint32_t dimension = 0;
  std::uint64_t parent_orbits = 0;
  std::uint64_t extension_vector_orbits = 0;
  std::uint64_t filtered_degenerate_children = 0;
  std::uint64_t filtered_nonprimitive_children = 0;
  std::uint64_t filtered_target_children = 0;
  std::uint64_t canonical_parent_rejections = 0;
  std::uint64_t duplicate_children = 0;
  std::uint64_t canonical_search_nodes = 0;
  ExactCount support_automorphism_group_order = 1;
  ExactCount weighted_subspace_count = 0;
  bool used_complete_primitive_target_recognizer = false;
  std::vector<std::vector<Mask>> representatives;
  std::vector<std::vector<Mask>> canonical_keys;
  std::vector<ExactCount> orbit_sizes;
};

bool marked_code_canonicalizer_available();
MarkedCodeCanonicalForm canonicalize_marked_code(const LabelSpace&, std::span<const Mask>);
IsotropicOrbitLevel enumerate_isotropic_subspace_orbits(const LabelSpace&, std::uint32_t, std::uint32_t workers = 1);
void enumerate_isotropic_subspace_orbit_levels(const LabelSpace&, std::uint32_t, const std::function<void(const IsotropicOrbitLevel&)>&, std::uint32_t workers = 1);
} // namespace d2_projective
