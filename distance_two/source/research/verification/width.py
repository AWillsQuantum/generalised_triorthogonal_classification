"""Independent reverse flat search and constructive logical-width witnesses.

Row bit j denotes column j in this module. Public orders are one-based.
"""

import itertools
import time


def encode(rows):
    if not rows or not rows[0] or any(len(s) != len(rows[0]) or set(s) - {"0", "1"} for s in rows):
        raise ValueError("expected binary rows of equal positive length")
    return [int(s[::-1], 2) for s in rows]


def basis(words):
    pivots = {}
    for word in words:
        while word:
            last = word.bit_length()
            if last not in pivots:
                pivots[last] = word
                break
            word ^= pivots[last]
    return [pivots[last] for last in sorted(pivots)]


def rank(words):
    return len(basis(words))


def checked_matrix(rows, k):
    words = encode(rows)
    if not 0 <= k <= len(words) or rank(words) != len(words):
        raise ValueError("invalid logical dimension or dependent matrix rows")
    return words


def schedule(rows, k, order):
    """Construct equivalent rows and check both their literal peak and the flag ranks."""
    original = checked_matrix(rows, k)
    n = len(rows[0])
    if sorted(order) != list(range(1, n + 1)):
        raise ValueError("invalid column permutation")
    permuted = encode(["".join(row[j - 1] for j in order) for row in rows])
    # Process check generators in increasing order of last use. Cancelling
    # a leading pivot against any earlier generator leaves that last use fixed.
    checks_by_end = basis(permuted[k:])
    starts = {}
    reduced = []
    for row in itertools.chain(checks_by_end, permuted[:k]):
        while (row & -row) in starts:
            row ^= starts[row & -row]
        if not row:
            raise AssertionError("unexpected dependent generator")
        starts[row & -row] = row
        reduced.append(row)
    r = len(permuted) - k
    working = reduced[r:] + reduced[:r]
    intervals = [((p & -p).bit_length(), n if i < k else p.bit_length())
                 for i, p in enumerate(working)]
    live = [sum(a <= j <= b for a, b in intervals) for j in range(1, n + 1)]
    # Independent calculation in original column coordinates.
    prefix = 0
    suffix = (1 << n) - 1
    for j, column in enumerate(order):
        bit = 1 << (column - 1)
        prefix |= bit
        predicted = rank(p & prefix for p in original) + rank(p & suffix for p in original[k:]) - r
        if live[j] != predicted:
            raise AssertionError("row lifetimes disagree with rank prediction")
        suffix ^= bit
    if rank(working[k:] + permuted[k:]) != r or rank(working + permuted) != len(original):
        raise AssertionError("constructed schedule changed row-space flag")
    return dict(order_1based=order, rows_in_execution_order=[format(p, f"0{n}b")[::-1] for p in working],
                live_rows=live, width=max(live))


class SearchLimit(Exception):
    pass


def reverse_decision(rows, k, threshold, seconds=0, max_flats=0):
    """Remove the last rank increment by enumerating hyperplanes of the prefix.

    A saturated prefix F is closed in the full column matroid. Its penultimate
    prefix is F intersect ker(phi) for a nonzero linear form on span(F), provided
    that intersection has rank dim(F)-1. The rotation entering F has peak cost
    dim(F) + rank(checks restricted to the complement of the predecessor) - r.
    Children have lower rank, so caching a failed flat is independent of the path.
    """
    original = checked_matrix(rows, k)
    if threshold < 0 or seconds < 0 or max_flats < 0:
        raise ValueError("negative width or resource limit")
    n = len(rows[0])
    universe = (1 << n) - 1
    checks = original[k:]
    r = len(checks)
    started = time.process_time()
    bad = set()
    visits = 0
    attempts = 0

    def visit(flat):
        nonlocal visits, attempts
        if flat in bad:
            return None
        visits += 1
        if (max_flats and visits > max_flats) or (seconds and time.process_time() - started >= seconds):
            raise SearchLimit
        forms = basis(p & flat for p in original)
        d = len(forms)
        if d == 0:
            return [i + 1 for i in range(n) if flat >> i & 1]
        limit = threshold + r - d
        outside = universe ^ flat
        if limit >= 0 and rank(p & outside for p in checks) <= limit:
            # Gray code walks every nonzero restriction of a linear functional once.
            removed = 0
            for i in range(1, 1 << d):
                attempts += 1
                if attempts % 1024 == 0 and seconds and time.process_time() - started >= seconds:
                    raise SearchLimit
                removed ^= forms[(i & -i).bit_length() - 1]
                preceding = flat ^ removed
                if preceding in bad or rank(p & (removed | outside) for p in checks) > limit:
                    continue
                if rank(p & preceding for p in forms) != d - 1:
                    continue
                partial = visit(preceding)
                if partial is not None:
                    return partial + [a + 1 for a in range(n) if removed >> a & 1]
        bad.add(flat)
        return None

    try:
        order = visit(universe)
        result = {"status": "NO"} if order is None else {"status": "YES", "schedule": schedule(rows, k, order)}
        if order is not None and result["schedule"]["width"] > threshold:
            raise AssertionError("invalid positive threshold witness")
    except SearchLimit:
        result = {"status": "UNKNOWN"}
    return dict(result, threshold=threshold, visited=visits, hyperplanes=attempts, cpu_seconds=time.process_time() - started)
