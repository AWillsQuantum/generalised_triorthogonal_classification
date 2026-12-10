#include "marked_code_canonical.hpp"

#include "utsp/tensor_canonical.hpp"
#include "utsp/tensor_primitives.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <bit>
#include <cmath>
#include <cstdlib>
#include <functional>
#include <iostream>
#include <limits>
#include <map>
#include <iterator>
#include <optional>
#include <set>
#include <stdexcept>
#include <thread>
#include <unordered_map>
#include <unordered_set>
#include <utility>

#ifdef UTSP_HAVE_BLISS
#include <bliss/graph.hh>
#include <bliss/stats.hh>
#endif

namespace d2_projective {
using namespace utsp;
namespace {

[[nodiscard]] std::uint32_t pivot_of(Mask value) {
  if (value == 0) throw std::invalid_argument("zero vector has no pivot");
  return 63U - static_cast<std::uint32_t>(std::countl_zero(value));
}

[[nodiscard]] std::optional<Mask> coordinates_in_basis(
    Mask vector, std::span<const Mask> basis) {
  if (basis.size() > 64) {
    throw std::invalid_argument("coordinate basis exceeds 64 vectors");
  }
  std::array<Mask, 64> pivot_rows{};
  std::array<Mask, 64> pivot_coordinates{};
  for (std::size_t index = 0; index < basis.size(); ++index) {
    Mask row = basis[index];
    Mask coordinates = Mask{1} << index;
    while (row != 0) {
      const auto pivot = pivot_of(row);
      if (pivot_rows[pivot] != 0) {
        row ^= pivot_rows[pivot];
        coordinates ^= pivot_coordinates[pivot];
        continue;
      }
      pivot_rows[pivot] = row;
      pivot_coordinates[pivot] = coordinates;
      break;
    }
    if (row == 0) {
      throw std::invalid_argument("coordinate basis is linearly dependent");
    }
  }
  Mask coordinates = 0;
  while (vector != 0) {
    const auto pivot = pivot_of(vector);
    if (pivot_rows[pivot] == 0) return std::nullopt;
    vector ^= pivot_rows[pivot];
    coordinates ^= pivot_coordinates[pivot];
  }
  return coordinates;
}

[[nodiscard]] std::vector<Mask> physical_label_rows(
    const LabelSpace& label_space,
    std::span<const Mask> quotient_rows) {
  const auto canonical_rows = rref_basis(quotient_rows);
  std::vector<Mask> result;
  result.reserve(canonical_rows.size());
  for (const auto row : canonical_rows) {
    if ((row >> label_space.quotient_dimension()) != 0) {
      throw std::invalid_argument("quotient row lies outside label space");
    }
    result.push_back(linear_combination(row, label_space.quotient_basis));
  }
  return result;
}

[[nodiscard]] std::uint32_t cubic_pair_bit(
    std::uint32_t q, std::uint32_t left, std::uint32_t right) {
  if (left >= right || right >= q) {
    throw std::invalid_argument("invalid cubic pair coefficient");
  }
  std::uint32_t bit = q;
  for (std::uint32_t first = 0; first < q; ++first) {
    for (std::uint32_t second = first + 1; second < q; ++second, ++bit) {
      if (first == left && second == right) return bit;
    }
  }
  throw std::logic_error("cubic pair coefficient was not found");
}

[[nodiscard]] std::uint32_t cubic_triple_bit(
    std::uint32_t q,
    std::uint32_t first,
    std::uint32_t second,
    std::uint32_t third) {
  if (first >= second || second >= third || third >= q) {
    throw std::invalid_argument("invalid cubic triple coefficient");
  }
  std::uint32_t bit = q + q * (q - 1) / 2;
  for (std::uint32_t left = 0; left < q; ++left) {
    for (std::uint32_t middle = left + 1; middle < q; ++middle) {
      for (std::uint32_t right = middle + 1; right < q; ++right, ++bit) {
        if (left == first && middle == second && right == third) return bit;
      }
    }
  }
  throw std::logic_error("cubic triple coefficient was not found");
}

class CubicExtensionSignature {
 public:
  explicit CubicExtensionSignature(std::span<const Mask> parent_rows)
      : parent_rows_(parent_rows.begin(), parent_rows.end()),
        child_dimension_(
            static_cast<std::uint32_t>(parent_rows.size() + 1)) {
    if (child_dimension_ > 7) return;
    for (std::uint32_t first = 0; first < parent_rows_.size(); ++first) {
      if (std::popcount(parent_rows_[first]) & 1U) {
        embedded_parent_signature_ |= std::uint64_t{1} << first;
      }
    }
    for (std::uint32_t first = 0; first < parent_rows_.size(); ++first) {
      for (std::uint32_t second = first + 1;
           second < parent_rows_.size(); ++second) {
        if (std::popcount(parent_rows_[first] & parent_rows_[second]) & 1U) {
          embedded_parent_signature_ |=
              std::uint64_t{1}
              << cubic_pair_bit(child_dimension_, first, second);
        }
      }
    }
    for (std::uint32_t first = 0; first < parent_rows_.size(); ++first) {
      for (std::uint32_t second = first + 1;
           second < parent_rows_.size(); ++second) {
        for (std::uint32_t third = second + 1;
             third < parent_rows_.size(); ++third) {
          if (std::popcount(
                  parent_rows_[first] & parent_rows_[second] &
                  parent_rows_[third]) &
              1U) {
            embedded_parent_signature_ |=
                std::uint64_t{1}
                << cubic_triple_bit(
                       child_dimension_, first, second, third);
          }
        }
      }
    }
    const auto extension = child_dimension_ - 1;
    extension_pair_bits_.reserve(parent_rows_.size());
    for (std::uint32_t first = 0; first < parent_rows_.size(); ++first) {
      extension_pair_bits_.push_back(
          cubic_pair_bit(child_dimension_, first, extension));
    }
    extension_triples_.reserve(
        parent_rows_.size() * (parent_rows_.size() - 1) / 2);
    for (std::uint32_t first = 0; first < parent_rows_.size(); ++first) {
      for (std::uint32_t second = first + 1;
           second < parent_rows_.size(); ++second) {
        extension_triples_.push_back(ExtensionTriple{
            first,
            second,
            cubic_triple_bit(
                child_dimension_, first, second, extension),
        });
      }
    }
  }

  [[nodiscard]] bool available() const { return child_dimension_ <= 7; }

  [[nodiscard]] std::uint64_t extend(Mask extension_row) const {
    if (!available()) {
      throw std::logic_error("packed cubic extension exceeds q=7");
    }
    auto signature = embedded_parent_signature_;
    const auto extension = child_dimension_ - 1;
    if (std::popcount(extension_row) & 1U) {
      signature |= std::uint64_t{1} << extension;
    }
    for (std::uint32_t first = 0; first < parent_rows_.size(); ++first) {
      if (std::popcount(parent_rows_[first] & extension_row) & 1U) {
        signature |= std::uint64_t{1}
                     << extension_pair_bits_[first];
      }
    }
    for (const auto& triple : extension_triples_) {
      if (std::popcount(
              parent_rows_[triple.first] & parent_rows_[triple.second] &
              extension_row) &
          1U) {
        signature |= std::uint64_t{1} << triple.bit;
      }
    }
    return signature;
  }

 private:
  struct ExtensionTriple {
    std::uint32_t first;
    std::uint32_t second;
    std::uint32_t bit;
  };

  std::vector<Mask> parent_rows_;
  std::vector<std::uint32_t> extension_pair_bits_;
  std::vector<ExtensionTriple> extension_triples_;
  std::uint32_t child_dimension_ = 0;
  std::uint64_t embedded_parent_signature_ = 0;
};

#ifdef UTSP_HAVE_BLISS

[[nodiscard]] Mask permute_row(
    Mask row, std::span<const std::uint32_t> coordinate_images) {
  Mask image = 0;
  while (row != 0) {
    const auto coordinate = static_cast<std::size_t>(std::countr_zero(row));
    if (coordinate >= coordinate_images.size()) {
      throw std::invalid_argument("row lies outside coordinate permutation");
    }
    image |= Mask{1} << coordinate_images[coordinate];
    row &= row - 1;
  }
  return image;
}

[[nodiscard]] std::vector<Mask> induce_quotient_map(
    const LabelSpace& label_space,
    std::span<const std::uint32_t> coordinate_images) {
  if (coordinate_images.size() != label_space.points.size()) {
    throw std::invalid_argument("coordinate automorphism has the wrong degree");
  }
  std::vector<Mask> full_basis = label_space.stabilizer_basis;
  full_basis.insert(
      full_basis.end(),
      label_space.quotient_basis.begin(),
      label_space.quotient_basis.end());
  const auto stabilizer_dimension = label_space.stabilizer_basis.size();
  for (const auto row : label_space.stabilizer_basis) {
    const auto coordinates = coordinates_in_basis(
        permute_row(row, coordinate_images), full_basis);
    if (!coordinates || (*coordinates >> stabilizer_dimension) != 0) {
      throw std::logic_error(
          "marked-code automorphism did not preserve the stabilizer subcode");
    }
  }
  std::vector<Mask> quotient_images;
  quotient_images.reserve(label_space.quotient_dimension());
  for (const auto row : label_space.quotient_basis) {
    const auto coordinates = coordinates_in_basis(
        permute_row(row, coordinate_images), full_basis);
    if (!coordinates) {
      throw std::logic_error(
          "marked-code automorphism did not preserve the label space");
    }
    quotient_images.push_back(*coordinates >> stabilizer_dimension);
  }
  if (gf2_rank(quotient_images) != label_space.quotient_dimension()) {
    throw std::logic_error("induced quotient automorphism is singular");
  }
  return quotient_images;
}

#endif

[[nodiscard]] std::vector<Mask> all_codewords(
    std::span<const Mask> basis) {
  if (basis.size() >= 24) {
    throw std::invalid_argument(
        "marked-code graph is limited to code dimension below 24");
  }
  const auto count = std::size_t{1} << basis.size();
  std::vector<Mask> result;
  result.reserve(count);
  for (std::size_t coefficients = 0; coefficients < count; ++coefficients) {
    result.push_back(linear_combination(coefficients, basis));
  }
  return result;
}

[[nodiscard]] std::vector<Mask> marked_code_invariant(
    const LabelSpace& label_space,
    std::span<const Mask> quotient_rows) {
  const auto logical_rows = physical_label_rows(label_space, quotient_rows);
  const auto stabilizer_words = all_codewords(label_space.stabilizer_basis);
  if (logical_rows.size() >= 20) {
    throw std::invalid_argument("marked-code invariant requires q < 20");
  }
  std::vector<std::vector<Mask>> coset_profiles;
  const auto logical_count = std::size_t{1} << logical_rows.size();
  coset_profiles.reserve(logical_count - 1);
  for (std::size_t coefficients = 1; coefficients < logical_count;
       ++coefficients) {
    const auto representative = linear_combination(coefficients, logical_rows);
    std::vector<Mask> profile(label_space.points.size() + 1, 0);
    for (const auto stabilizer : stabilizer_words) {
      ++profile[std::popcount(representative ^ stabilizer)];
    }
    // At the first weight where two histograms differ, the expanded sorted
    // profile with more entries at that weight is lexicographically smaller.
    // Complementing each count preserves the exact old ordering compactly.
    for (auto& count : profile) {
      count = stabilizer_words.size() - count;
    }
    coset_profiles.push_back(std::move(profile));
  }
  std::sort(coset_profiles.begin(), coset_profiles.end());
  std::vector<Mask> result;
  result.reserve(
      1 + (logical_count - 1) * (label_space.points.size() + 1));
  result.push_back(
      static_cast<Mask>(label_space.points.size()) |
      (static_cast<Mask>(label_space.stabilizer_basis.size()) << 8U) |
      (static_cast<Mask>(logical_rows.size()) << 16U));
  for (const auto& profile : coset_profiles) {
    result.insert(result.end(), profile.begin(), profile.end());
  }
  return result;
}

class HyperplaneInvariantCache {
 public:
  HyperplaneInvariantCache(
      const LabelSpace& label_space,
      std::span<const Mask> child_rows,
      const std::vector<Mask>& parent_invariant)
      : physical_words_(all_codewords(child_rows)),
        stabilizer_words_(all_codewords(label_space.stabilizer_basis)),
        profiles_(physical_words_.size()),
        parent_invariant_(parent_invariant),
        profile_size_(label_space.points.size() + 1) {
    // Functional coefficients refer to the caller's basis, not its RREF.
    for (auto& word : physical_words_) {
      if ((word >> label_space.quotient_dimension()) != 0) {
        throw std::invalid_argument("quotient row lies outside label space");
      }
      word = linear_combination(word, label_space.quotient_basis);
    }
    const auto header = static_cast<Mask>(label_space.points.size()) |
        (static_cast<Mask>(label_space.stabilizer_basis.size()) << 8U) |
        (static_cast<Mask>(child_rows.size() - 1) << 16U);
    if (parent_invariant_.size() !=
            1 + (physical_words_.size() / 2 - 1) * profile_size_ ||
        parent_invariant_.front() != header) {
      throw std::logic_error("hyperplane invariant has inconsistent dimensions");
    }
  }

  [[nodiscard]] bool smaller(Mask functional) {
    std::vector<Mask> indices;
    indices.reserve(physical_words_.size() / 2 - 1);
    for (Mask coefficients = 1; coefficients < physical_words_.size();
         ++coefficients) {
      if ((std::popcount(coefficients & functional) & 1U) != 0) continue;
      auto& profile = profiles_[coefficients];
      // Different hyperplanes share cosets of the fixed stabiliser space.
      if (profile.empty()) {
        profile.assign(profile_size_, 0);
        for (const auto stabilizer : stabilizer_words_) {
          ++profile[std::popcount(physical_words_[coefficients] ^ stabilizer)];
        }
        for (auto& count : profile) count = stabilizer_words_.size() - count;
      }
      indices.push_back(coefficients);
    }
    std::sort(indices.begin(), indices.end(), [&](Mask left, Mask right) {
      return profiles_[left] < profiles_[right];
    });
    std::size_t offset = 1;
    for (const auto index : indices) {
      for (const auto count : profiles_[index]) {
        const auto previous = parent_invariant_[offset++];
        if (count != previous) return count < previous;
      }
    }
    return false;
  }

 private:
  std::vector<Mask> physical_words_;
  std::vector<Mask> stabilizer_words_;
  std::vector<std::vector<Mask>> profiles_;
  const std::vector<Mask>& parent_invariant_;
  std::size_t profile_size_;
};

[[nodiscard]] bool has_smaller_hyperplane_invariant(
    const LabelSpace& label_space,
    std::span<const Mask> child_rows,
    const std::vector<Mask>& parent_invariant,
    bool nondegenerate_only,
    std::uint32_t nondegenerate_seed_dimension = 0) {
  const auto dimension = static_cast<std::uint32_t>(child_rows.size());
  if (dimension <= 1) return false;
  HyperplaneInvariantCache invariant_cache(label_space, child_rows, parent_invariant);
  const auto functional_count = Mask{1} << dimension;
  for (Mask functional = 1; functional < functional_count; ++functional) {
    const std::array<Mask, 1> constraint{functional};
    const auto kernel = nullspace_basis(constraint, dimension);
    std::vector<Mask> hyperplane;
    hyperplane.reserve(kernel.size());
    for (const auto coefficients : kernel) {
      hyperplane.push_back(linear_combination(coefficients, child_rows));
    }
    if (nondegenerate_only &&
        !tensor_radical_basis(
             physical_label_rows(label_space, hyperplane)).empty()) {
      continue;
    }
    if (!invariant_cache.smaller(functional)) {
      continue;
    }
    // Intermediate parents must retain the seed used to reach this level.
    if (nondegenerate_seed_dimension != 0 &&
        !has_nondegenerate_tensor_restriction(
            dimension - 1,
            cubic_tensor_word(physical_label_rows(label_space, hyperplane)),
            nondegenerate_seed_dimension)) {
      continue;
    }
    return true;
  }
  return false;
}

enum class Q5ParentDomain : std::uint8_t {
  unrestricted,
  q3_chain_cover,
  q4_hitting_set,
};

[[nodiscard]] const std::array<bool, 128>& q5_chain_q3_targets() {
  static const std::array<bool, 128> membership = [] {
    std::array<bool, 128> result{};
    const auto d3_03 =
        canonicalize_cubic_tensor_direct(3, 0x18ULL).canonical_key_words;
    const auto d3_05 =
        canonicalize_cubic_tensor_direct(3, 0x41ULL).canonical_key_words;
    for (std::uint64_t signature = 0; signature < result.size(); ++signature) {
      const auto key =
          canonicalize_cubic_tensor_direct(3, signature).canonical_key_words;
      result[signature] = key == d3_03 || key == d3_05;
    }
    return result;
  }();
  return membership;
}

[[nodiscard]] const std::array<bool, 1U << 14U>&
q5_chain_q4_contains_target() {
  static const std::array<bool, 1U << 14U> membership = [] {
    std::array<bool, 1U << 14U> result{};
    const auto& q3_targets = q5_chain_q3_targets();
    for (std::uint64_t signature = 0; signature < result.size(); ++signature) {
      for (Mask functional = 1; functional < (Mask{1} << 4U); ++functional) {
        const std::array<Mask, 1> constraint{functional};
        const auto kernel = nullspace_basis(constraint, 4);
        std::vector<std::uint32_t> basis;
        basis.reserve(kernel.size());
        for (const auto vector : kernel) {
          basis.push_back(static_cast<std::uint32_t>(vector));
        }
        const auto restricted =
            restrict_cubic_tensor_signature(4, signature, basis);
        if (q3_targets[restricted]) {
          result[signature] = true;
          break;
        }
      }
    }
    return result;
  }();
  return membership;
}

[[nodiscard]] bool q5_chain_parent_is_eligible(
    const LabelSpace& label_space,
    std::span<const Mask> quotient_rows) {
  const auto dimension = quotient_rows.size();
  if (dimension != 3 && dimension != 4) {
    throw std::logic_error("q5 chain parent has unexpected dimension");
  }
  const auto label_rows = physical_label_rows(label_space, quotient_rows);
  const auto signature = cubic_tensor_word(label_rows);
  if (dimension == 3) return q5_chain_q3_targets()[signature];
  return cubic_tensor_radical_basis_from_signature(4, signature).empty() &&
         q5_chain_q4_contains_target()[signature];
}

[[nodiscard]] bool has_smaller_q5_chain_hyperplane_invariant(
    const LabelSpace& label_space,
    std::span<const Mask> child_rows,
    const std::vector<Mask>& parent_invariant) {
  const auto dimension = static_cast<std::uint32_t>(child_rows.size());
  if (dimension != 4 && dimension != 5) {
    throw std::logic_error("q5 chain child has unexpected dimension");
  }
  const auto functional_count = Mask{1} << dimension;
  for (Mask functional = 1; functional < functional_count; ++functional) {
    const std::array<Mask, 1> constraint{functional};
    const auto kernel = nullspace_basis(constraint, dimension);
    std::vector<Mask> hyperplane;
    hyperplane.reserve(kernel.size());
    for (const auto coefficients : kernel) {
      hyperplane.push_back(linear_combination(coefficients, child_rows));
    }
    if (!q5_chain_parent_is_eligible(label_space, hyperplane)) continue;
    if (marked_code_invariant(label_space, hyperplane) < parent_invariant) {
      return true;
    }
  }
  return false;
}

[[nodiscard]] const std::array<bool, 1U << 14U>&
q5_q4_hitting_set_targets() {
  static const std::array<bool, 1U << 14U> membership = [] {
    constexpr std::array<std::uint64_t, 7> representatives{
        0x000fULL,
        0x0070ULL,
        0x0071ULL,
        0x00bfULL,
        0x00c0ULL,
        0x00f6ULL,
        0x0408ULL,
    };
    std::array<bool, 1U << 14U> result{};
    std::vector<std::uint64_t> queue;
    for (const auto representative : representatives) {
      if (result[representative]) {
        throw std::logic_error("q5 q4 hitting-set targets are not distinct");
      }
      queue.clear();
      queue.push_back(representative);
      result[representative] = true;
      for (std::size_t head = 0; head < queue.size(); ++head) {
        const auto signature = queue[head];
        for (std::uint32_t target = 0; target < 4; ++target) {
          for (std::uint32_t source = 0; source < 4; ++source) {
            if (target == source) continue;
            std::array<std::uint32_t, 4> basis{
                1U, 2U, 4U, 8U};
            basis[target] ^= basis[source];
            const auto image =
                transform_cubic_tensor_signature(4, signature, basis);
            if (!result[image]) {
              result[image] = true;
              queue.push_back(image);
            }
          }
        }
      }
    }
    return result;
  }();
  return membership;
}

[[nodiscard]] bool has_smaller_q5_q4_hitting_hyperplane_invariant(
    const LabelSpace& label_space,
    std::span<const Mask> child_rows,
    const std::vector<Mask>& parent_invariant) {
  const auto dimension = static_cast<std::uint32_t>(child_rows.size());
  if (dimension != 5) {
    throw std::logic_error("q5 q4-hitting child has unexpected dimension");
  }
  const auto& targets = q5_q4_hitting_set_targets();
  const auto functional_count = Mask{1} << dimension;
  for (Mask functional = 1; functional < functional_count; ++functional) {
    const std::array<Mask, 1> constraint{functional};
    const auto kernel = nullspace_basis(constraint, dimension);
    std::vector<Mask> hyperplane;
    hyperplane.reserve(kernel.size());
    for (const auto coefficients : kernel) {
      hyperplane.push_back(linear_combination(coefficients, child_rows));
    }
    const auto signature =
        cubic_tensor_word(physical_label_rows(label_space, hyperplane));
    if (!targets[signature]) continue;
    if (marked_code_invariant(label_space, hyperplane) < parent_invariant) {
      return true;
    }
  }
  return false;
}

#ifdef UTSP_HAVE_BLISS

[[nodiscard]] std::vector<Mask> canonical_key(
    std::span<const Mask> stabilizer_basis,
    std::span<const Mask> full_basis,
    std::span<const unsigned int> canonical_label,
    std::size_t coordinate_count,
    std::size_t stabilizer_dimension,
    std::size_t logical_dimension) {
  std::vector<std::pair<unsigned int, std::uint32_t>> ordered_coordinates;
  ordered_coordinates.reserve(coordinate_count);
  for (std::uint32_t coordinate = 0; coordinate < coordinate_count;
       ++coordinate) {
    ordered_coordinates.emplace_back(canonical_label[coordinate], coordinate);
  }
  std::sort(ordered_coordinates.begin(), ordered_coordinates.end());
  std::vector<std::uint32_t> coordinate_images(coordinate_count);
  for (std::uint32_t image = 0; image < ordered_coordinates.size(); ++image) {
    coordinate_images[ordered_coordinates[image].second] = image;
  }

  std::vector<Mask> canonical_stabilizer;
  canonical_stabilizer.reserve(stabilizer_basis.size());
  for (const auto row : stabilizer_basis) {
    canonical_stabilizer.push_back(permute_row(row, coordinate_images));
  }
  canonical_stabilizer = rref_basis(canonical_stabilizer);
  std::vector<Mask> canonical_full;
  canonical_full.reserve(full_basis.size());
  for (const auto row : full_basis) {
    canonical_full.push_back(permute_row(row, coordinate_images));
  }
  canonical_full = rref_basis(canonical_full);

  std::vector<Mask> key;
  key.reserve(
      1 + canonical_stabilizer.size() + canonical_full.size());
  key.push_back(
      static_cast<Mask>(coordinate_count) |
      (static_cast<Mask>(stabilizer_dimension) << 8U) |
      (static_cast<Mask>(logical_dimension) << 16U));
  key.insert(
      key.end(), canonical_stabilizer.begin(), canonical_stabilizer.end());
  key.insert(
      key.end(),
      canonical_full.begin(),
      canonical_full.end());
  return key;
}

#endif

struct ExtensionQuotient {
  std::vector<Mask> lifts;
  std::vector<std::vector<Mask>> generator_images;
};

[[nodiscard]] ExtensionQuotient build_extension_quotient(
    const LabelSpace& label_space,
    std::span<const Mask> quotient_rows,
    std::span<const std::vector<Mask>> automorphism_generators) {
  const auto rows = rref_basis(quotient_rows);
  const auto width = label_space.quotient_dimension();
  std::vector<Mask> constraints;
  constraints.reserve(
      rows.size() * label_space.bilinear_form_rows.size());
  for (const auto row : rows) {
    for (const auto& form : label_space.bilinear_form_rows) {
      constraints.push_back(linear_combination(row, form));
    }
  }
  const auto orthogonal_basis = nullspace_basis(constraints, width);

  ExtensionQuotient result;
  std::vector<Mask> span_basis = rows;
  for (const auto vector : orthogonal_basis) {
    const auto residual = reduce_vector(vector, span_basis);
    if (residual == 0) continue;
    result.lifts.push_back(residual);
    span_basis.push_back(residual);
    span_basis = rref_basis(span_basis);
  }
  std::vector<Mask> coordinate_basis = rows;
  coordinate_basis.insert(
      coordinate_basis.end(), result.lifts.begin(), result.lifts.end());
  result.generator_images.reserve(automorphism_generators.size());
  for (const auto& generator : automorphism_generators) {
    if (generator.size() != width) {
      throw std::logic_error("quotient automorphism has the wrong dimension");
    }
    std::vector<Mask> induced;
    induced.reserve(result.lifts.size());
    for (const auto lift : result.lifts) {
      const auto image = linear_combination(lift, generator);
      const auto coordinates = coordinates_in_basis(image, coordinate_basis);
      if (!coordinates) {
        throw std::logic_error(
            "subspace automorphism did not preserve its common orthogonal");
      }
      induced.push_back(*coordinates >> rows.size());
    }
    if (gf2_rank(induced) != result.lifts.size()) {
      throw std::logic_error("extension-quotient automorphism is singular");
    }
    result.generator_images.push_back(std::move(induced));
  }
  return result;
}

[[nodiscard]] std::vector<Mask> vector_orbit_representatives(
    std::uint32_t dimension,
    std::span<const std::vector<Mask>> generators) {
  if (dimension >= 31) {
    throw std::invalid_argument("explicit extension orbits require dimension <31");
  }
  const auto count = std::uint32_t{1} << dimension;
  std::vector<bool> seen(count, false);
  std::vector<Mask> queue;
  std::vector<Mask> representatives;
  seen[0] = true;
  for (Mask seed = 1; seed < count; ++seed) {
    if (seen[seed]) continue;
    representatives.push_back(seed);
    queue.clear();
    queue.push_back(seed);
    seen[seed] = true;
    for (std::size_t next = 0; next < queue.size(); ++next) {
      for (const auto& generator : generators) {
        const auto image = linear_combination(queue[next], generator);
        if (seen[image]) continue;
        seen[image] = true;
        queue.push_back(image);
      }
    }
  }
  return representatives;
}

struct VectorHash {
  [[nodiscard]] std::size_t operator()(
      const std::vector<Mask>& values) const noexcept {
    std::size_t state = 1469598103934665603ULL;
    for (const auto value : values) {
      state ^= static_cast<std::size_t>(value);
      state *= 1099511628211ULL;
    }
    return state;
  }
};

struct CanonicalOrbitNode {
  std::vector<Mask> rows;
  MarkedCodeCanonicalForm canonical;
};

// Local orbit keys are valid only for this fixed support. Public keys still
// come from Bliss, after the final level has been reached.
struct FixedSupportOrbitNode {
  std::vector<Mask> rows;
  MarkedCodeCanonicalForm canonical;
  std::vector<Mask> local_key;
  Mask small_stabilizer_mask = 0;
  std::vector<std::uint32_t> stabilizer_indices;
  // Full enumeration processes parents in this order in a serial run. Keeping
  // the earliest parent makes duplicate representative choice thread-invariant.
  std::uint64_t generation_parent_index = 0;
};

class SmallQuotientGroup {
 public:
  [[nodiscard]] static std::optional<SmallQuotientGroup> build(
      const MarkedCodeCanonicalForm& root,
      std::uint32_t width,
      std::size_t maximum_order = 4096) {
    if (maximum_order == 0) return std::nullopt;
    if (maximum_order > 4096) {
      throw std::invalid_argument("explicit quotient group cap exceeds 4096 elements");
    }
    SmallQuotientGroup result;
    std::vector<Mask> identity;
    for (std::uint32_t bit = 0; bit < width; ++bit) {
      identity.push_back(Mask{1} << bit);
    }
    result.elements_.push_back(identity);
    std::set<std::vector<Mask>> seen{identity};
    for (std::size_t index = 0; index < result.elements_.size(); ++index) {
      for (const auto& generator : root.quotient_automorphism_generators) {
        if (generator.size() != width) {
          throw std::logic_error("support quotient generator has the wrong width");
        }
        std::vector<Mask> product;
        product.reserve(width);
        for (const auto image : result.elements_[index]) {
          product.push_back(linear_combination(image, generator));
        }
        if (!seen.insert(product).second) continue;
        if (result.elements_.size() == maximum_order) return std::nullopt;
        result.elements_.push_back(std::move(product));
      }
    }
    if (root.automorphism_group_order == 0 ||
        root.automorphism_group_order % result.elements_.size() != 0) {
      throw std::logic_error("quotient group image order does not divide support group");
    }
    result.kernel_order_ = root.automorphism_group_order / result.elements_.size();
    return result;
  }

  [[nodiscard]] const std::vector<std::vector<Mask>>& elements() const {
    return elements_;
  }

  [[nodiscard]] bool accepts_line_parent(
      Mask parent, std::span<const Mask> child,
      std::span<const Mask> canonical_child) const {
    if (child.size() != 2 || canonical_child.size() != 2 || parent == 0) {
      throw std::invalid_argument("line-parent selector requires an incident line and two-space");
    }
    if (parent != child[0] && parent != child[1] && parent != (child[0] ^ child[1])) {
      throw std::invalid_argument("line parent is not contained in the two-space");
    }
    const auto least_line = std::min({canonical_child[0], canonical_child[1],
                                     canonical_child[0] ^ canonical_child[1]});
    for (const auto& element : elements_) {
      if (linear_combination(parent, element) != least_line) continue;
      const std::array<Mask, 2> image{linear_combination(child[0], element),
                                    linear_combination(child[1], element)};
      const auto reduced = rref_basis(image);
      if (std::equal(reduced.begin(), reduced.end(), canonical_child.begin(), canonical_child.end())) {
        return true;
      }
    }
    return false;
  }

  [[nodiscard]] std::vector<std::vector<Mask>> stabilizer_generators(
      Mask membership) const {
    if (elements_.size() > 64 || (membership & 1U) == 0 ||
        (elements_.size() < 64 && (membership >> elements_.size()) != 0)) {
      throw std::logic_error("invalid small quotient stabilizer membership");
    }
    std::vector<std::vector<Mask>> generators;
    generators.reserve(std::popcount(membership) - 1);
    membership &= ~Mask{1};
    while (membership != 0) {
      const auto index = static_cast<std::size_t>(std::countr_zero(membership));
      generators.push_back(elements_[index]);
      membership &= membership - 1;
    }
    return generators;
  }

  [[nodiscard]] std::vector<std::vector<Mask>> stabilizer_generators(
      const FixedSupportOrbitNode& node) const {
    if (elements_.size() <= 64) return stabilizer_generators(node.small_stabilizer_mask);
    if (node.stabilizer_indices.empty() || node.stabilizer_indices.front() != 0) {
      throw std::logic_error("explicit quotient stabilizer is missing the identity");
    }
    std::vector<std::vector<Mask>> generators;
    generators.reserve(node.stabilizer_indices.size() - 1);
    for (std::size_t index = 1; index < node.stabilizer_indices.size(); ++index) {
      generators.push_back(elements_.at(node.stabilizer_indices[index]));
    }
    return generators;
  }

  [[nodiscard]] FixedSupportOrbitNode classify(
      std::span<const Mask> rows) const {
    FixedSupportOrbitNode result{rref_basis(rows), {}, {}, 0, {}};
    result.local_key = result.rows;
    std::uint64_t stabilizer_order = 0;
    for (std::size_t index = 0; index < elements_.size(); ++index) {
      std::vector<Mask> image;
      image.reserve(result.rows.size());
      for (const auto row : result.rows) {
        image.push_back(linear_combination(row, elements_[index]));
      }
      image = rref_basis(image);
      if (image < result.local_key) result.local_key = image;
      if (image != result.rows) continue;
      ++stabilizer_order;
      if (elements_.size() <= 64) {
        result.small_stabilizer_mask |= Mask{1} << index;
      } else {
        result.stabilizer_indices.push_back(static_cast<std::uint32_t>(index));
      }
    }
    result.canonical.automorphism_group_order = kernel_order_ * stabilizer_order;
    return result;
  }

 private:
  std::vector<std::vector<Mask>> elements_;
  ExactCount kernel_order_ = 0;
};

}  // namespace

bool marked_code_canonicalizer_available() {
#ifdef UTSP_HAVE_BLISS
  return true;
#else
  return false;
#endif
}

MarkedCodeCanonicalForm canonicalize_marked_code(
    const LabelSpace& label_space,
    std::span<const Mask> quotient_rows) {
#ifndef UTSP_HAVE_BLISS
  (void)label_space;
  (void)quotient_rows;
  throw std::runtime_error(
      "marked-code canonicalization requires a Bliss-enabled build");
#else
  const auto canonical_rows = rref_basis(quotient_rows);
  if (canonical_rows.size() != quotient_rows.size()) {
    throw std::invalid_argument("logical quotient rows are linearly dependent");
  }
  const auto logical_rows = physical_label_rows(label_space, canonical_rows);
  std::vector<Mask> full_basis = label_space.stabilizer_basis;
  full_basis.insert(full_basis.end(), logical_rows.begin(), logical_rows.end());
  if (gf2_rank(full_basis) != full_basis.size()) {
    throw std::logic_error("marked code basis unexpectedly lost rank");
  }
  if (full_basis.size() >= 24) {
    throw std::invalid_argument(
        "marked-code graph is limited to code dimension below 24");
  }

  const auto codewords = all_codewords(full_basis);
  const auto stabilizer_count =
      std::size_t{1} << label_space.stabilizer_basis.size();
  // Include complete positive-weight layers, stopping only after a whole
  // layer has been processed and its accumulated span has the target rank.
  // This selection is invariant under every coordinate permutation.
  auto spanning_layers = [&](std::span<const Mask> words, unsigned target_rank) {
    std::vector<bool> chosen(words.size(), false);
    std::array<Mask, 64> pivots{};
    unsigned rank = 0;
    for (unsigned weight = 1; rank < target_rank && weight <= label_space.points.size(); ++weight) {
      for (std::size_t i = 0; i < words.size(); ++i) {
        if (std::popcount(words[i]) != weight) continue;
        chosen[i] = true;
        Mask value = words[i];
        while (value) {
          const unsigned pivot = 63U - std::countl_zero(value);
          if (pivots[pivot]) value ^= pivots[pivot];
          else { pivots[pivot] = value; ++rank; break; }
        }
      }
    }
    if (rank != target_rank) throw std::logic_error("Selected layers did not span the code");
    return chosen;
  };
  const auto selected_h = spanning_layers(
      std::span<const Mask>(codewords).first(stabilizer_count),
      label_space.stabilizer_basis.size());
  const auto selected_r = spanning_layers(codewords, full_basis.size());
  std::vector<Mask> stabilizer_words, nonstabilizer_words;
  for (std::size_t i = 0; i < codewords.size(); ++i) {
    if (!selected_r[i] && !(i < stabilizer_count && selected_h[i])) continue;
    (i < stabilizer_count ? stabilizer_words : nonstabilizer_words).push_back(codewords[i]);
  }

  bliss::Graph graph;
  const auto coordinate_count = label_space.points.size();
  for (std::size_t coordinate = 0; coordinate < coordinate_count; ++coordinate) {
    graph.add_vertex(0);
  }
  std::vector<unsigned int> stabilizer_vertices;
  stabilizer_vertices.reserve(stabilizer_words.size());
  for (std::size_t index = 0; index < stabilizer_words.size(); ++index) {
    stabilizer_vertices.push_back(graph.add_vertex(1));
  }
  std::vector<unsigned int> nonstabilizer_vertices;
  nonstabilizer_vertices.reserve(nonstabilizer_words.size());
  for (std::size_t index = 0; index < nonstabilizer_words.size(); ++index) {
    nonstabilizer_vertices.push_back(graph.add_vertex(2));
  }
  auto add_incidence_edges = [&](std::span<const Mask> words,
                                 std::span<const unsigned int> vertices) {
    for (std::size_t index = 0; index < words.size(); ++index) {
      Mask word = words[index];
      while (word != 0) {
        const auto coordinate = static_cast<unsigned int>(
            std::countr_zero(word));
        graph.add_edge(vertices[index], coordinate);
        word &= word - 1;
      }
    }
  };
  add_incidence_edges(stabilizer_words, stabilizer_vertices);
  add_incidence_edges(nonstabilizer_words, nonstabilizer_vertices);
  graph.set_splitting_heuristic(bliss::Graph::shs_fsm);

  MarkedCodeCanonicalForm result;
  std::set<std::vector<Mask>> generator_set;
  bliss::Stats statistics;
  const auto* labeling = graph.canonical_form(
      statistics,
      [&](unsigned int vertex_count, const unsigned int* automorphism) {
        if (vertex_count < coordinate_count) {
          throw std::logic_error("Bliss automorphism has the wrong degree");
        }
        std::vector<std::uint32_t> coordinate_images(coordinate_count);
        bool identity = true;
        for (std::uint32_t coordinate = 0; coordinate < coordinate_count;
             ++coordinate) {
          if (automorphism[coordinate] >= coordinate_count) {
            throw std::logic_error(
                "Bliss automorphism did not preserve coordinate color");
          }
          coordinate_images[coordinate] = automorphism[coordinate];
          identity &= coordinate_images[coordinate] == coordinate;
        }
        if (identity) return;
        generator_set.insert(induce_quotient_map(
            label_space, coordinate_images));
      });
  if (labeling == nullptr) {
    throw std::runtime_error("Bliss did not return a canonical labeling");
  }
  result.key_words = canonical_key(
      label_space.stabilizer_basis,
      full_basis,
      std::span<const unsigned int>(labeling, graph.get_nof_vertices()),
      coordinate_count,
      label_space.stabilizer_basis.size(),
      canonical_rows.size());
  result.quotient_automorphism_generators.assign(
      generator_set.begin(), generator_set.end());
  // Read Bliss's exact GMP integer. Floating-point group orders lose low bits.
  statistics.get_group_size().get(result.automorphism_group_order.raw());
  if (result.automorphism_group_order == 0) {
    throw std::logic_error("Zero marked-code automorphism group order");
  }
  result.canonical_search_nodes = statistics.get_nof_nodes();
  result.selected_word_vertices = stabilizer_words.size() + nonstabilizer_words.size();
  for (auto word : stabilizer_words) result.selected_incidence_edges += std::popcount(word);
  for (auto word : nonstabilizer_words) result.selected_incidence_edges += std::popcount(word);
  return result;
#endif
}

[[nodiscard]] IsotropicOrbitLevel enumerate_orbits_impl(
    const LabelSpace& label_space,
    std::uint32_t dimension,
    std::uint32_t minimum_nondegenerate_dimension,
    bool primitive_at_final_dimension,
    const TensorRestrictionProfile* target_profile,
    std::uint32_t target_filter_from_dimension,
    std::uint32_t exact_nondegenerate_dimension,
    std::uint32_t requested_workers,
    Q5ParentDomain q5_parent_domain = Q5ParentDomain::unrestricted,
    std::set<std::vector<Mask>>* final_tensor_keys = nullptr,
    bool use_small_quotient_group = true,
    bool use_fused_pair_seed = true,
    const std::function<void(const IsotropicOrbitLevel&)>& level_callback = {}) {
  if (!marked_code_canonicalizer_available()) {
    throw std::runtime_error(
        "isotropic orbit enumeration requires a Bliss-enabled build");
  }
  if (dimension == 0 || dimension > label_space.quotient_dimension()) {
    throw std::invalid_argument("logical dimension is outside label quotient");
  }

  if (label_space.stabilizer_basis.size()!=1 ||
      label_space.stabilizer_basis.front() != (Mask{1} << label_space.points.size())-1)
    throw std::invalid_argument("Projective-feasibility prototype requires the unit check");
  IsotropicOrbitLevel result;
  result.dimension = dimension;
  result.used_complete_primitive_target_recognizer =
      target_profile != nullptr &&
      target_profile->covers_all_primitive_orbits;
  std::vector<FixedSupportOrbitNode> current;
  current.push_back(FixedSupportOrbitNode{
      {}, canonicalize_marked_code(label_space, {}), {}, 0, {}});
  result.support_automorphism_group_order =
      current.front().canonical.automorphism_group_order;
  result.canonical_search_nodes +=
      current.front().canonical.canonical_search_nodes;
  const auto small_group = use_small_quotient_group
      ? SmallQuotientGroup::build(current.front().canonical,
                                 label_space.quotient_dimension())
      : std::nullopt;
  if (small_group) {
    auto root_stabilizer = small_group->classify({});
    current.front().small_stabilizer_mask = root_stabilizer.small_stabilizer_mask;
    current.front().stabilizer_indices = std::move(root_stabilizer.stabilizer_indices);
  }
  if (std::getenv("UTSP_ORBIT_PROGRESS") != nullptr) {
    std::cerr << "explicit_quotient_image_order="
              << (small_group ? small_group->elements().size() : 0) << '\n';
  }
  auto collect_level = [&](std::uint32_t logical_dimension) {
    // Serialization copies the current orbit nodes. It cannot change the
    // augmentation state reused at the next logical dimension.
    auto snapshot = current;
    auto collected = result;
    collected.dimension = logical_dimension;
  if (small_group) {
    for (auto& node : snapshot) {
      auto canonical = canonicalize_marked_code(label_space, node.rows);
      if (canonical.automorphism_group_order !=
          node.canonical.automorphism_group_order) {
        throw std::logic_error("explicit quotient stabilizer disagrees with Bliss");
      }
      collected.canonical_search_nodes += canonical.canonical_search_nodes;
      node.canonical = std::move(canonical);
    }
    std::sort(snapshot.begin(), snapshot.end(), [](const auto& left, const auto& right) {
      return left.canonical.key_words < right.canonical.key_words;
    });
  }
  collected.representatives.reserve(snapshot.size());
  collected.canonical_keys.reserve(snapshot.size());
  for (auto& node : snapshot) {
    if (node.canonical.automorphism_group_order == 0 ||
        collected.support_automorphism_group_order %
                node.canonical.automorphism_group_order !=
            0) {
      throw std::logic_error(
          "marked-code automorphism order does not divide support group");
    }
    const auto orbit_size = collected.support_automorphism_group_order /
                            node.canonical.automorphism_group_order;
    collected.weighted_subspace_count += orbit_size;
    collected.orbit_sizes.push_back(orbit_size);
    collected.canonical_keys.push_back(node.canonical.key_words);
    collected.representatives.push_back(std::move(node.rows));
  }
    return collected;
  };
  IsotropicOrbitLevel last_level;
  for (std::uint32_t level = 0; level < dimension; ++level) {
    if (std::getenv("UTSP_ORBIT_PROGRESS") != nullptr) {
      std::cerr << "orbit_level=" << level << " parents=" << current.size()
                << " quotient_dimension=" << label_space.quotient_dimension() << '\n';
    }
    const bool fuse_pairs = use_fused_pair_seed && small_group && level == 1 &&
        dimension >= 3 && exact_nondegenerate_dimension == 3 &&
        minimum_nondegenerate_dimension == 0 && target_profile != nullptr &&
        target_filter_from_dimension == 1;
    result.parent_orbits += current.size();
    struct WorkerResult {
      ExactCount pruned_extension_orbit_attempts = 0;
      std::uint64_t streamed_pair_parents = 0;
      std::uint64_t extension_vector_orbits = 0;
      std::uint64_t filtered_degenerate_children = 0;
      std::uint64_t filtered_nonprimitive_children = 0;
      std::uint64_t filtered_target_children = 0;
      std::uint64_t canonical_parent_rejections = 0;
      std::uint64_t duplicate_children = 0;
      std::uint64_t canonical_search_nodes = 0;
      std::set<std::vector<Mask>> final_tensor_keys;
      std::vector<FixedSupportOrbitNode> children;
      std::exception_ptr error;
    };
    const auto worker_count = std::max<std::uint32_t>(
        1, std::min<std::uint32_t>(requested_workers, current.size()));
    std::atomic<std::size_t> next_parent{0};
    std::vector<WorkerResult> worker_results(worker_count);
    std::vector<std::thread> threads;
    threads.reserve(worker_count);
    for (std::uint32_t worker = 0; worker < worker_count; ++worker) {
      threads.emplace_back([&, worker] {
        auto& local = worker_results[worker];
        std::unordered_map<std::vector<Mask>, std::size_t, VectorHash> seen;
        std::uint64_t generation_parent_index = 0;
        try {
          std::function<void(const FixedSupportOrbitNode&, std::uint32_t)> process_parent;
          process_parent = [&](const FixedSupportOrbitNode& parent, std::uint32_t parent_level) {
            const auto level = parent_level;
            const auto child_dimension = level + 1;
            const bool extending_past_target = target_profile != nullptr &&
                dimension > target_profile->target_dimension;
            const bool filter_child =
                (minimum_nondegenerate_dimension != 0 && child_dimension >= minimum_nondegenerate_dimension) ||
                child_dimension == exact_nondegenerate_dimension ||
                (extending_past_target && child_dimension > target_profile->target_dimension);
            const bool filter_target = target_profile != nullptr &&
                child_dimension >= target_filter_from_dimension &&
                child_dimension <= target_profile->target_dimension;
            const bool filtered_parent_domain =
                (minimum_nondegenerate_dimension != 0 && level >= minimum_nondegenerate_dimension) ||
                level == exact_nondegenerate_dimension ||
                (extending_past_target && level >= target_profile->target_dimension);
            if (fuse_pairs && level == 2) ++local.streamed_pair_parents;
            const auto parent_invariant = marked_code_invariant(
                label_space, parent.rows);
            const auto parent_label_rows =
                physical_label_rows(label_space, parent.rows);
            // A child can first acquire a weight-two word only from its new
            // coset modulo the full parent R. For an admissible extension,
            // such a pair must already have identical parent columns.
            auto full_parent = label_space.stabilizer_basis;
            full_parent.insert(full_parent.end(), parent_label_rows.begin(), parent_label_rows.end());
            full_parent = rref_basis(full_parent);
            std::vector<Mask> columns(label_space.points.size(), 0);
            for (unsigned j=0;j<columns.size();++j)
              for (unsigned i=0;i<parent_label_rows.size();++i)
                columns[j] |= ((parent_label_rows[i] >> j) & 1) << i;
            std::unordered_set<Mask> forbidden_cosets;
            for (unsigned i=0;i<columns.size();++i)
              for (unsigned j=i+1;j<columns.size();++j) {
                if (columns[i]!=columns[j]) continue;
                const auto reduced=reduce_vector((Mask{1}<<i)^(Mask{1}<<j),full_parent);
                if (!reduced) throw std::logic_error("A retained parent contains a weight-two word");
                forbidden_cosets.insert(reduced);
              }
            const CubicExtensionSignature extension_signature(
                parent_label_rows);
            // The root already carries a short generating set from Bliss.
            const bool explicit_stabilizer = small_group && level != 0;
            const auto small_generators = explicit_stabilizer
                ? small_group->stabilizer_generators(parent)
                : std::vector<std::vector<Mask>>{};
            const auto extension = build_extension_quotient(
                label_space,
                parent.rows,
                explicit_stabilizer ? small_generators
                            : parent.canonical.quotient_automorphism_generators);
            std::vector<Mask> extension_label_lifts;
            extension_label_lifts.reserve(extension.lifts.size());
            for (const auto lift : extension.lifts) {
              extension_label_lifts.push_back(linear_combination(
                  lift, label_space.quotient_basis));
            }
            const auto vector_representatives = vector_orbit_representatives(
                static_cast<std::uint32_t>(extension.lifts.size()),
                extension.generator_images);
            local.extension_vector_orbits += vector_representatives.size();
            for (const auto representative : vector_representatives) {
              if (!forbidden_cosets.empty()) {
                const auto physical_extension=linear_combination(representative,extension_label_lifts);
                if (forbidden_cosets.contains(reduce_vector(physical_extension,full_parent))) {
                  ++local.pruned_extension_orbit_attempts;
                  continue;
                }
              }
              std::vector<Mask> label_rows;
              bool label_rows_ready = false;
              Mask extension_label = 0;
              std::optional<std::uint64_t> packed_signature;
              if (filter_child || filter_target) {
                extension_label = linear_combination(
                    representative, extension_label_lifts);
                if (extension_signature.available()) {
                  packed_signature = extension_signature.extend(
                      extension_label);
                } else {
                  label_rows = parent_label_rows;
                  label_rows.push_back(extension_label);
                  label_rows_ready = true;
                }
              }
              const auto ensure_label_rows = [&]()
                  -> const std::vector<Mask>& {
                if (!label_rows_ready) {
                  label_rows = parent_label_rows;
                  label_rows.push_back(extension_label);
                  label_rows_ready = true;
                }
                return label_rows;
              };
              if (filter_child) {
                const auto degenerate = packed_signature
                                            ? !cubic_tensor_radical_basis_from_signature(
                                                   child_dimension,
                                                   *packed_signature)
                                                   .empty()
                                            : !tensor_radical_basis(
                                                   ensure_label_rows())
                                                   .empty();
                if (degenerate) {
                  ++local.filtered_degenerate_children;
                  continue;
                }
                if (primitive_at_final_dimension &&
                    child_dimension == dimension &&
                    (packed_signature
                         ? nondegenerate_tensor_hyperplane_count_from_signature(
                               child_dimension, *packed_signature)
                         : nondegenerate_tensor_hyperplane_count(
                               ensure_label_rows())) !=
                        0) {
                  ++local.filtered_nonprimitive_children;
                  continue;
                }
              }
              if (filter_target) {
                bool allowed = false;
                if (child_dimension == target_profile->target_dimension &&
                    target_profile->covers_all_primitive_orbits) {
                  allowed = is_primitive_exceptional_tensor(
                      ensure_label_rows());
                } else if (
                    target_profile->uses_q7_primitive_family_recognizer) {
                  allowed = target_profile->allows_standard_signature(
                      child_dimension,
                      packed_signature ? *packed_signature
                                       : cubic_tensor_word(label_rows));
                } else {
                  const auto tensor = packed_signature
                                          ? canonicalize_cubic_tensor_direct(
                                                child_dimension,
                                                *packed_signature)
                                          : canonicalize_cubic_tensor_from_labels(
                                                ensure_label_rows());
                  allowed = target_profile->allows(
                      child_dimension, tensor.canonical_key_words);
                }
                if (!allowed) {
                  ++local.filtered_target_children;
                  continue;
                }
              }
              if (final_tensor_keys != nullptr &&
                  child_dimension == dimension) {
                const auto tensor = packed_signature
                                        ? canonicalize_cubic_tensor_direct(
                                              child_dimension,
                                              *packed_signature)
                                        : canonicalize_cubic_tensor_from_labels(
                                              ensure_label_rows());
                local.final_tensor_keys.insert(tensor.canonical_key_words);
                continue;
              }
              const auto extension_row =
                  linear_combination(representative, extension.lifts);
              auto child = parent.rows;
              child.push_back(extension_row);
              bool has_smaller_parent = false;
              const bool use_q5_parent_domain =
                  q5_parent_domain != Q5ParentDomain::unrestricted &&
                  extending_past_target &&
                  level >= target_profile->target_dimension;
              if (fuse_pairs && level == 1) {
                // The exact incidence-orbit selector replaces the old invariant parent rule.
              } else if (!use_q5_parent_domain) {
                has_smaller_parent = has_smaller_hyperplane_invariant(
                    label_space,
                    child,
                    parent_invariant,
                    filtered_parent_domain,
                    target_profile != nullptr &&
                            level > exact_nondegenerate_dimension &&
                            level < target_profile->target_dimension
                        ? exact_nondegenerate_dimension
                        : 0);
              } else if (q5_parent_domain == Q5ParentDomain::q3_chain_cover) {
                has_smaller_parent = has_smaller_q5_chain_hyperplane_invariant(
                    label_space, child, parent_invariant);
              } else {
                has_smaller_parent =
                    has_smaller_q5_q4_hitting_hyperplane_invariant(
                        label_space, child, parent_invariant);
              }
              if (has_smaller_parent) {
                ++local.canonical_parent_rejections;
                continue;
              }
              child = rref_basis(child);
              FixedSupportOrbitNode child_node;
              if (small_group) {
                child_node = small_group->classify(child);
              } else {
                child_node.rows = std::move(child);
                child_node.canonical = canonicalize_marked_code(
                    label_space, child_node.rows);
                child_node.local_key = child_node.canonical.key_words;
              }
              child_node.generation_parent_index = generation_parent_index;
              local.canonical_search_nodes +=
                  child_node.canonical.canonical_search_nodes;
              if (fuse_pairs && level == 1) {
                if (!small_group->accepts_line_parent(
                        parent.rows.front(), child_node.rows, child_node.local_key)) {
                  ++local.canonical_parent_rejections;
                  continue;
                }
                process_parent(child_node, 2);
                continue;
              }
              const auto [found, inserted] = seen.emplace(
                  child_node.local_key, local.children.size());
              (void)found;
              if (!inserted) {
                ++local.duplicate_children;
                continue;
              }
              local.children.push_back(std::move(child_node));
            }
          };
          while (true) {
            const auto parent_index = next_parent.fetch_add(1);
            if (parent_index >= current.size()) break;
            generation_parent_index = parent_index;
            process_parent(current[parent_index], level);
          }
        } catch (...) {
          local.error = std::current_exception();
        }
      });
    }
    for (auto& thread : threads) thread.join();

    std::vector<FixedSupportOrbitNode> children;
    for (auto& local : worker_results) {
      if (local.error) std::rethrow_exception(local.error);
      result.pruned_extension_orbit_attempts += local.pruned_extension_orbit_attempts;
      result.parent_orbits += local.streamed_pair_parents;
      result.extension_vector_orbits += local.extension_vector_orbits;
      result.filtered_degenerate_children +=
          local.filtered_degenerate_children;
      result.filtered_nonprimitive_children +=
          local.filtered_nonprimitive_children;
      result.filtered_target_children += local.filtered_target_children;
      result.canonical_parent_rejections +=
          local.canonical_parent_rejections;
      result.duplicate_children += local.duplicate_children;
      result.canonical_search_nodes += local.canonical_search_nodes;
      if (final_tensor_keys != nullptr) {
        final_tensor_keys->insert(
            std::make_move_iterator(local.final_tensor_keys.begin()),
            std::make_move_iterator(local.final_tensor_keys.end()));
      }
      children.insert(
          children.end(),
          std::make_move_iterator(local.children.begin()),
          std::make_move_iterator(local.children.end()));
    }
    std::sort(
        children.begin(), children.end(),
        [](const auto& left, const auto& right) {
          if (left.local_key != right.local_key) {
            return left.local_key < right.local_key;
          }
          if (left.generation_parent_index != right.generation_parent_index) {
            return left.generation_parent_index < right.generation_parent_index;
          }
          return left.rows < right.rows;
        });
    auto retained = children.begin();
    for (auto candidate = children.begin(); candidate != children.end();
         ++candidate) {
      if (retained != children.begin() &&
          (retained - 1)->local_key == candidate->local_key) {
        ++result.duplicate_children;
        continue;
      }
      if (retained != candidate) *retained = std::move(*candidate);
      ++retained;
    }
    children.erase(retained, children.end());
    current = std::move(children);
    if (fuse_pairs) {
      if (std::getenv("UTSP_ORBIT_PROGRESS") != nullptr) {
        std::uint64_t streamed = 0;
        for (const auto& local : worker_results) streamed += local.streamed_pair_parents;
        std::cerr << "streamed_pair_parents=" << streamed << '\n';
      }
      ++level;
    }
    if (level_callback) {
      last_level = collect_level(level + 1);
      level_callback(last_level);
    }
  }
  if (level_callback) return last_level;
  return collect_level(dimension);
}

IsotropicOrbitLevel enumerate_isotropic_subspace_orbits(
    const LabelSpace& label_space,
    std::uint32_t dimension,
    std::uint32_t workers) {
  return enumerate_orbits_impl(
      label_space, dimension, 0, false, nullptr, 0, 0, workers);
}

void enumerate_isotropic_subspace_orbit_levels(
    const LabelSpace& space, std::uint32_t dimension,
    const std::function<void(const IsotropicOrbitLevel&)>& callback,
    std::uint32_t workers) {
  if (!callback) throw std::invalid_argument("A level callback is required");
  (void)enumerate_orbits_impl(space, dimension, 0, false, nullptr, 0, 0,
                             workers, Q5ParentDomain::unrestricted, nullptr,
                             true, true, callback);
}
} // namespace d2_projective
