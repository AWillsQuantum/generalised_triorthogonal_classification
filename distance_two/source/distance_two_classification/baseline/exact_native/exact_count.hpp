#pragma once

#include <gmp.h>
#include <cstdint>
#include <ostream>
#include <stdexcept>
#include <vector>

namespace d2_exact {

// Exact nonnegative census arithmetic using the GMP already required by Bliss.
// No conversion to a fixed-width integer or floating-point number is provided.
class ExactCount {
  mpz_t value_;
public:
  ExactCount(std::uint64_t value = 0) {
    mpz_init(value_);
    mpz_import(value_, 1, 1, sizeof(value), 0, 0, &value);
  }
  ExactCount(const ExactCount& other) { mpz_init_set(value_, other.value_); }
  ExactCount(ExactCount&& other) noexcept {
    mpz_init(value_);
    mpz_swap(value_, other.value_);
  }
  ~ExactCount() { mpz_clear(value_); }
  ExactCount& operator=(const ExactCount& other) {
    mpz_set(value_, other.value_);
    return *this;
  }
  ExactCount& operator=(ExactCount&& other) noexcept {
    mpz_swap(value_, other.value_);
    return *this;
  }
  mpz_t& raw() { return value_; }
  ExactCount& operator+=(const ExactCount& other) {
    mpz_add(value_, value_, other.value_);
    return *this;
  }
  ExactCount& operator++() {
    mpz_add_ui(value_, value_, 1);
    return *this;
  }
  friend bool operator==(const ExactCount& a, const ExactCount& b) {
    return mpz_cmp(a.value_, b.value_) == 0;
  }
  friend bool operator!=(const ExactCount& a, const ExactCount& b) { return !(a == b); }
  friend ExactCount operator*(const ExactCount& a, const ExactCount& b) {
    ExactCount result;
    mpz_mul(result.value_, a.value_, b.value_);
    return result;
  }
  friend ExactCount operator/(const ExactCount& a, const ExactCount& b) {
    if (b == 0) throw std::logic_error("ExactCount division by zero");
    ExactCount result;
    mpz_tdiv_q(result.value_, a.value_, b.value_);
    return result;
  }
  friend ExactCount operator%(const ExactCount& a, const ExactCount& b) {
    if (b == 0) throw std::logic_error("ExactCount remainder by zero");
    ExactCount result;
    mpz_tdiv_r(result.value_, a.value_, b.value_);
    return result;
  }
  friend std::ostream& operator<<(std::ostream& stream, const ExactCount& value) {
    std::vector<char> digits(mpz_sizeinbase(value.value_, 10) + 2);
    mpz_get_str(digits.data(), 10, value.value_);
    return stream << digits.data();
  }
};

} // namespace d2_exact
