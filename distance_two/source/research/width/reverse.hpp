#pragma once

#include "width.hpp"

#include <array>
#include <cstdint>
#include <stdexcept>

namespace gt_width::reverse {

struct Limits {
    std::size_t max_states = 1000000;
    Word max_hyperplanes = 10000000;
    double cpu_seconds = 0;  // process CPU seconds, zero disables this limit
};

struct Decision {
    Result result;
    Word hyperplanes_examined = 0;
    Word trace = UINT64_C(0xcbf29ce484222325);
};

namespace detail {
struct Forms {
    ColumnArray words{};
    int rank = 0;
};

// Forms are column masks (row words), ordered by increasing rightmost pivot.
inline Forms independent_restrictions(const Forms& input, Word mask) {
    ColumnArray pivots{};
    for (int i = 0; i < input.rank; ++i) {
        Word x = input.words[i] & mask;
        while (x) {
            int j = highest_bit(x);
            if (!pivots[j]) { pivots[j] = x; break; }
            x ^= pivots[j];
        }
    }
    Forms out;
    for (Word x : pivots) if (x) out.words[out.rank++] = x;
    return out;
}

inline Forms row_words(const Matrix& m, int first) {
    Forms forms;
    forms.rank = m.rows() - first;
    for (int j = 0; j < m.n(); ++j) {
        for (Word v = m.columns()[j] >> first; v; v &= v-1)
            forms.words[first_bit(v)] |= Word{1} << j;
    }
    return forms;
}

// Canonical basis for comparing check spaces, including row-basis changes.
inline Forms canonical(Forms forms) {
    forms = independent_restrictions(forms, ~Word{0});
    for (int i = 0; i < forms.rank; ++i) {
        const Word pivot = Word{1} << highest_bit(forms.words[i]);
        for (int j = i+1; j < forms.rank; ++j)
            if (forms.words[j] & pivot) forms.words[j] ^= forms.words[i];
    }
    return forms;
}

inline void append_indices(std::vector<int>& order, Word mask) {
    for (; mask; mask &= mask-1) order.push_back(first_bit(mask));
}

struct HyperplaneLimit {};
}  // namespace detail

// Immutable and reusable across all logical flags with this coordinate-ordered
// check space. Run decides from multiple threads with independent search state.
class CheckProfile {
    static constexpr int block_bits = 6;
    static constexpr int blocks = (max_columns + block_bits - 1) / block_bits;
    static constexpr unsigned block_size = 1u << block_bits;
    int n_;
    detail::Forms checks_;
    Word nonzero_syndromes_ = 0;
    bool distinct_;
    std::array<std::array<std::uint8_t, block_size>, blocks> block_ranks_{};

public:
    explicit CheckProfile(const Matrix& m)
        : n_(m.n()), checks_(detail::canonical(detail::row_words(m, m.outputs()))),
          distinct_(true) {
        ColumnArray syndromes{};
        for (int j = 0; j < n_; ++j) {
            syndromes[j] = m.columns()[j] >> m.outputs();
            if (syndromes[j]) nonzero_syndromes_ |= Word{1} << j;
        }
        ColumnArray sorted = syndromes;
        std::sort(sorted.begin(), sorted.begin()+n_);
        distinct_ = std::adjacent_find(sorted.begin(), sorted.begin()+n_) == sorted.begin()+n_;

        for (int block = 0; block*block_bits < n_; ++block) {
            const int length = std::min(block_bits, n_ - block*block_bits);
            for (unsigned bits = 1; bits < (1u << length); ++bits) {
                BinaryBasis b;
                for (unsigned rest = bits; rest; rest &= rest-1)
                    b.add(syndromes[block*block_bits + first_bit(rest)]);
                block_ranks_[block][bits] = static_cast<std::uint8_t>(b.rank());
            }
        }
    }

    int rank() const { return checks_.rank; }
    bool distinct_syndromes() const { return distinct_; }
    bool matches(const Matrix& m) const {
        if (m.n() != n_ || m.checks() != rank()) return false;
        return detail::canonical(detail::row_words(m, m.outputs())).words == checks_.words;
    }

    bool rank_at_most(Word mask, int bound) const {
        if (bound < 0) return false;
        if (bound >= rank()) return true;
        if (distinct_ && static_cast<Word>(__builtin_popcountll(mask & nonzero_syndromes_)) >= (Word{1} << bound))
            return false;  // at most 2^bound - 1 nonzero distinct vectors
        if (__builtin_popcountll(mask) <= bound) return true;
        if (bound < block_bits) {
            Word remaining = mask;
            for (int b=0; remaining; ++b, remaining >>= block_bits)
                if (block_ranks_[b][remaining & (block_size-1)] > bound) return false;
        }
        BinaryBasis basis;
        for (int i=0; i<rank(); ++i) {
            basis.add(checks_.words[i] & mask);
            if (basis.rank() > bound) return false;
        }
        return true;
    }
};

namespace detail {
class Search {
    const Matrix& m_;
    const CheckProfile& checks_;
    int threshold_;
    const Limits& limits_;
    gt_width::detail::SeenFlats seen_;
    Word universe_;
    double started_;
    Decision decision_;

    double elapsed() const {
        return static_cast<double>(std::clock()) / CLOCKS_PER_SEC - started_;
    }

    bool visit(Word flat, const Forms& forms, std::vector<int>& order) {
        const int d = forms.rank;
        if (d <= threshold_) {
            // All earlier prefix ranks are <= d and every check suffix rank <= r.
            append_indices(order, flat);
            return true;
        }
        // A visited flat that can be reached twice has already failed. Ranks
        // decrease strictly, and a success or limit aborts the entire search.
        if (!seen_.insert(flat)) return false;
        decision_.trace = (decision_.trace ^ flat) * UINT64_C(0x100000001b3);
        const int bound = threshold_ + checks_.rank() - d;
        const Word outside = universe_ ^ flat;
        if (!checks_.rank_at_most(outside, bound)) return false;

        Word removed = 0;
        for (Word i=1; i < (Word{1} << d); ++i) {
            if (decision_.hyperplanes_examined == limits_.max_hyperplanes)
                throw HyperplaneLimit{};
            if (limits_.cpu_seconds > 0 && (decision_.hyperplanes_examined % 1024 == 0) &&
                elapsed() >= limits_.cpu_seconds) throw gt_width::detail::TimeLimit{};
            ++decision_.hyperplanes_examined;
            // Nonzero linear forms on span(flat), enumerated in Gray order.
            removed ^= forms.words[first_bit(i)];
            const Word preceding = flat ^ removed;
            if (!checks_.rank_at_most(outside | removed, bound)) continue;
            if (__builtin_popcountll(preceding) < d-1) continue;
            const Forms child = independent_restrictions(forms, preceding);
            if (child.rank != d-1) continue;
            if (visit(preceding, child, order)) {
                append_indices(order, removed);
                return true;
            }
        }
        return false;
    }

public:
    Search(const Matrix& m, const CheckProfile& checks, int threshold, const Limits& limits)
        : m_(m), checks_(checks), threshold_(threshold), limits_(limits), seen_(limits.max_states),
          universe_((Word{1} << m.n())-1), started_(static_cast<double>(std::clock()) / CLOCKS_PER_SEC) {}

    Decision run() {
        auto& result = decision_.result;
        std::vector<int> order(m_.n());
        std::iota(order.begin(), order.end(), 0);
        if (threshold_ < m_.outputs()) result.status = Status::no;
        else if (m_.width_of_order(order) <= threshold_) result.status = Status::yes;
        else {
            order.clear();
            const Forms full = independent_restrictions(row_words(m_,0),universe_);
            try {
                result.status = visit(universe_,full,order) ? Status::yes : Status::no;
            } catch (const gt_width::detail::StateLimit&) {
                result.limit = "state_limit";
            } catch (const HyperplaneLimit&) {
                result.limit = "hyperplane_limit";
            } catch (const gt_width::detail::TimeLimit&) {
                result.limit = "time_limit";
            } catch (const std::bad_alloc&) {
                result.limit = "memory";
            }
        }
        if (result.status == Status::yes) {
            result.order = std::move(order);
            result.width_of_order = m_.width_of_order(result.order);
            if (result.width_of_order > threshold_)
                throw std::logic_error("internal error: reverse order exceeds threshold");
        }
        result.visited_states = seen_.size();
        result.cpu_seconds = elapsed();
        return std::move(decision_);
    }
};
}  // namespace detail

inline Decision decide(const Matrix& matrix, const CheckProfile& checks, int threshold,
                       const Limits& limits = {}) {
    if (!checks.matches(matrix)) throw std::invalid_argument("check profile differs from the matrix");
    if (threshold < 0) throw std::invalid_argument("threshold must be nonnegative");
    if (limits.max_states == 0 || limits.max_hyperplanes == 0 ||
        limits.cpu_seconds < 0 || !std::isfinite(limits.cpu_seconds))
        throw std::invalid_argument("invalid search budget");
    return detail::Search(matrix, checks, threshold, limits).run();
}
}  // namespace gt_width::reverse
