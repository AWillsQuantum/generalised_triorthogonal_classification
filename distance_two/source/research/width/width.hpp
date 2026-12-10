#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <ctime>
#include <limits>
#include <new>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>

namespace gt_width {

using Word = std::uint64_t;
constexpr int max_columns = 54;
using ColumnArray = std::array<Word, max_columns>;

inline int first_bit(Word x) { return __builtin_ctzll(x); }       // x must be nonzero
inline int highest_bit(Word x) { return 63 - __builtin_clzll(x); }

class BinaryBasis {
    ColumnArray pivots_{};
    int rank_ = 0;
public:
    void add(Word x) {
        while (x) {
            const int p = highest_bit(x);
            if (!pivots_[p]) {
                pivots_[p] = x;
                ++rank_;
                return;
            }
            x ^= pivots_[p];
        }
    }

    int rank() const { return rank_; }
};

// Bit i of a column is row i. The first k rows are outputs.
// No CSS/triorthogonality assumptions are needed to compute width.
class Matrix {
    int n_, rows_, k_;
    ColumnArray columns_{};
public:
    Matrix(const std::vector<std::string>& rows, int outputs)
        : n_(0), rows_(0), k_(outputs) {
        if (rows.empty() || rows.size() > max_columns ||
            rows.front().empty() || rows.front().size() > max_columns)
            throw std::invalid_argument("expected 1 to 54 rows and 1 to 54 columns");
        n_ = static_cast<int>(rows.front().size());
        rows_ = static_cast<int>(rows.size());
        if (k_ < 0 || k_ > rows_)
            throw std::invalid_argument("output count must be between zero and the row count");
        for (int i = 0; i < rows_; ++i) {
            if (rows[i].size() != static_cast<std::size_t>(n_))
                throw std::invalid_argument("rows have different lengths");
            for (int j = 0; j < n_; ++j) {
                const char bit = rows[i][j];
                if (bit != '0' && bit != '1')
                    throw std::invalid_argument("matrix entries must be 0 or 1");
                if (bit == '1') columns_[j] |= Word{1} << i;
            }
        }
        BinaryBasis basis;
        for (int j = 0; j < n_; ++j) basis.add(columns_[j]);
        if (basis.rank() != rows_)
            throw std::invalid_argument("the matrix must have full row rank");
    }

    int n() const { return n_; }
    int rows() const { return rows_; }
    int outputs() const { return k_; }
    int checks() const { return rows_ - k_; }
    const ColumnArray& columns() const { return columns_; }

    // Minimum width over all permitted generator bases for this fixed order.
    int width_of_order(const std::vector<int>& order) const {
        if (order.size() != static_cast<std::size_t>(n_))
            throw std::invalid_argument("column order has the wrong length");
        std::array<int, max_columns> suffix_rank{};
        Word seen = 0;
        BinaryBasis checks;
        for (int j = n_ - 1; j >= 0; --j) {
            const int col = order[j];
            if (col < 0 || col >= n_ || (seen & (Word{1} << col)))
                throw std::invalid_argument("column order is not a permutation");
            seen |= Word{1} << col;
            checks.add(columns_[col] >> k_);
            suffix_rank[j] = checks.rank();
        }
        BinaryBasis prefix;
        int width = 0;
        for (int j = 0; j < n_; ++j) {
            prefix.add(columns_[order[j]]);
            width = std::max(width, prefix.rank() + suffix_rank[j] - this->checks());
        }
        return width;
    }
};

struct Limits {
    std::size_t max_states = 1000000;
    double cpu_seconds = 0;  // zero disables the time limit
};

enum class Status { yes, no, unknown };
struct Result {
    Status status = Status::unknown;
    std::string limit;
    std::vector<int> order;  // zero-based, populated only on success
    int width_of_order = -1;
    std::size_t visited_states = 0;
    double cpu_seconds = 0;
};

namespace detail {
struct StateLimit {};
struct TimeLimit {};

// Every key is a nonempty remaining-column mask. Zero is the empty bucket.
class SeenFlats {
    std::vector<Word> table_ = std::vector<Word>(256);
    std::size_t size_ = 0;
    std::size_t limit_;

    static std::size_t slot(Word key, const std::vector<Word>& table) {
        Word h = key;
        h = (h ^ (h >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
        h = (h ^ (h >> 27)) * UINT64_C(0x94d049bb133111eb);
        h ^= h >> 31;
        const std::size_t mask = table.size() - 1;
        auto i = static_cast<std::size_t>(h) & mask;
        while (table[i] && table[i] != key) i = (i + 1) & mask;
        return i;
    }
public:
    explicit SeenFlats(std::size_t limit) : limit_(limit) {}

    bool insert(Word key) {
        auto i = slot(key, table_);
        if (table_[i]) return false;
        if (size_ == limit_) throw StateLimit{};
        if (size_ >= table_.size() - table_.size() / 4) {
            if (table_.size() > table_.max_size() / 2) throw std::bad_alloc{};
            std::vector<Word> larger(2 * table_.size());
            for (Word old : table_) {
                if (old) larger[slot(old, larger)] = old;
            }
            table_.swap(larger);
            i = slot(key, table_);
        }
        table_[i] = key;
        ++size_;
        return true;
    }

    std::size_t size() const { return size_; }
};

class FlatSearch {
    const Matrix& matrix_;
    int threshold_;
    const Limits& limits_;
    SeenFlats seen_;
    std::clock_t start_;
    Word transitions_ = 0;
    ColumnArray layers_{};

    double elapsed() const {
        return static_cast<double>(std::clock() - start_) / CLOCKS_PER_SEC;
    }

    bool search(Word remaining, const ColumnArray& residuals, int prefix_rank) {
        if (!remaining) return true;
        if (!seen_.insert(remaining)) return false;
        // Before adding the next independent full column, the inclusive
        // suffix contains all columns still remaining. The inclusive prefix
        // will have rank prefix_rank+1 for any of these choices.
        BinaryBasis suffix;
        for (Word bits = remaining; bits; bits &= bits - 1) {
            const int j = first_bit(bits);
            suffix.add(matrix_.columns()[j] >> matrix_.outputs());
            if (prefix_rank + 1 + suffix.rank() - matrix_.checks() > threshold_)
                return false;
            if (suffix.rank() == matrix_.checks()) break;
        }

        Word candidates = remaining;
        while (candidates) {
            if (limits_.cpu_seconds > 0 && (transitions_++ % 1024 == 0) &&
                elapsed() >= limits_.cpu_seconds) throw TimeLimit{};
            const Word x = residuals[first_bit(candidates)];
            const Word pivot = Word{1} << highest_bit(x);
            Word next = 0;
            ColumnArray reduced{};
            for (Word bits = remaining; bits; bits &= bits - 1) {
                const int j = first_bit(bits);
                const Word y = residuals[j];
                reduced[j] = (y & pivot) ? y ^ x : y;
                if (reduced[j]) next |= Word{1} << j;
            }
            // All newly spanned columns may be consumed immediately. Each
            // of them generates the same next flat, so try the group once.
            candidates &= next;
            if (search(next, reduced, prefix_rank + 1)) {
                layers_[prefix_rank] = remaining ^ next;
                return true;
            }
        }
        return false;
    }

public:
    FlatSearch(const Matrix& matrix, int threshold, const Limits& limits)
        : matrix_(matrix), threshold_(threshold), limits_(limits),
          seen_(limits.max_states), start_(std::clock()) {}

    Result run() {
        Result result;
        std::vector<int> order(matrix_.n());
        std::iota(order.begin(), order.end(), 0);
        if (threshold_ < matrix_.outputs()) {
            result.status = Status::no;
        } else if (matrix_.width_of_order(order) <= threshold_) {
            result.status = Status::yes;
        } else {
            Word remaining = 0;
            order.clear();
            for (int j = 0; j < matrix_.n(); ++j) {
                if (matrix_.columns()[j]) remaining |= Word{1} << j;
                else order.push_back(j);  // closure of the empty prefix
            }
            try {
                result.status = search(remaining, matrix_.columns(), 0) ? Status::yes : Status::no;
            } catch (const StateLimit&) {
                result.limit = "state_limit";
            } catch (const TimeLimit&) {
                result.limit = "time_limit";
            } catch (const std::bad_alloc&) {
                result.limit = "memory";
            }
            if (result.status == Status::yes) {
                for (int d = 0; d < matrix_.rows(); ++d) {
                    for (Word bits = layers_[d]; bits; bits &= bits - 1)
                        order.push_back(first_bit(bits));
                }
            }
        }
        if (result.status == Status::yes) {
            result.order = std::move(order);
            result.width_of_order = matrix_.width_of_order(result.order);
            if (result.width_of_order > threshold_)
                throw std::logic_error("internal error: returned order exceeds threshold");
        }
        result.visited_states = seen_.size();
        result.cpu_seconds = elapsed();
        return result;
    }
};
}  // namespace detail

inline Result decide(const Matrix& matrix, int threshold, const Limits& limits = {}) {
    if (threshold < 0) throw std::invalid_argument("threshold must be nonnegative");
    if (!limits.max_states) throw std::invalid_argument("max-states must be positive");
    if (limits.cpu_seconds < 0 || !std::isfinite(limits.cpu_seconds))
        throw std::invalid_argument("seconds must be finite and nonnegative");
    return detail::FlatSearch(matrix, threshold, limits).run();
}
}  // namespace gt_width
