"""Independent elementary checks for explicit exact-distance-two witnesses."""
from collections import Counter
from itertools import combinations_with_replacement

FIELDS = ("output_id", "intrinsic_k", "d_Z", "n", "N", "w", "r", "k")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def rank(rows):
    pivots = {}
    for value in rows:
        while value:
            bit = value.bit_length() - 1
            if bit in pivots:
                value ^= pivots[bit]
            else:
                pivots[bit] = value
                break
    return len(pivots)

def validate_cost(row):
    require(isinstance(row.get("output_id"), str) and bool(row["output_id"]), "Missing output ID")
    for name in FIELDS[1:]:
        require(type(row.get(name)) is int, "Noninteger cost: " + name)
    q, n, k, r = (row[x] for x in ("intrinsic_k", "n", "k", "r"))
    require(row["d_Z"] == 2 and 1 <= n <= 30, "Outside the certified distance/length scope")
    require(1 <= q <= k and r >= 1 and row["N"] == k + r <= n, "Inconsistent dimensions")
    require(q + 1 <= row["w"] <= row["N"], "Inconsistent footprint")

def verify_explicit(row):
    """Verify physical validity and an attained width, not search exhaustion."""
    validate_cost(row)
    n, k, r = (row[x] for x in ("n", "k", "r"))
    logical, checks = row["logical_rows"], row["check_rows"]
    require(len(logical) == k and len(checks) == r, "Wrong number of matrix rows")
    full = logical + checks
    require(all(type(x) is int and 0 <= x < (1 << n) for x in full), "Invalid physical row")
    require(rank(full) == k + r, "Dependent physical rows")
    columns = [sum(((x >> j) & 1) << i for i, x in enumerate(full)) for j in range(n)]
    hcols = [sum(((x >> j) & 1) << i for i, x in enumerate(checks)) for j in range(n)]
    require(len(set(columns)) == n, "Repeated full column")
    require(all(hcols), "A nonzero logical column with zero check syndrome has distance one")
    for h in checks:
        for x, y in combinations_with_replacement(full, 2):
            require((h & x & y).bit_count() % 2 == 0, "Mixed trilinear check failed")
    coefficient = sum(v * (v - 1) // 2 for v in Counter(hcols).values())
    require(coefficient > 0, "No distance-two logical error")
    require(row.get("error_coefficient", coefficient) == coefficient, "Wrong distance-two coefficient")
    contractions = []
    pairs = list(combinations_with_replacement(logical, 2))
    for x in logical:
        contractions.append(sum(((x & y & z).bit_count() & 1) << i for i, (y, z) in enumerate(pairs)))
    require(rank(contractions) == row["intrinsic_k"], "Wrong intrinsic output dimension")
    if "generator_matrix_rows" in row:
        strings = ["".join(str((x >> j) & 1) for j in range(n)) for x in full]
        require(strings == row["generator_matrix_rows"], "Matrix string/bit-mask disagreement")
    schedule = row.get("schedule", {})
    order = schedule.get("order_1based", row.get("column_order_1based", row.get("rotation_order_1based")))
    require(isinstance(order, list) and sorted(order) == list(range(1, n + 1)), "Invalid rotation permutation")
    profile = []
    for j in range(n):
        prefix = sum(1 << (b - 1) for b in order[:j + 1])
        suffix = sum(1 << (b - 1) for b in order[j:])
        profile.append(rank([x & prefix for x in full]) + rank([x & suffix for x in checks]) - r)
    require(max(profile) == row["w"], "Order does not attain the recorded width")
    if "rows_in_execution_order" in schedule:
        texts = schedule["rows_in_execution_order"]
        require(len(texts) == k + r and all(len(x) == n and set(x) <= {"0", "1"} for x in texts), "Invalid execution rows")
        execution = [sum((c == "1") << j for j, c in enumerate(x)) for x in texts]
        permuted = [sum(((x >> (b - 1)) & 1) << j for j, b in enumerate(order)) for x in full]
        require(rank(execution) == k + r == rank(execution + permuted), "Execution rows change the full row space")
        require(rank(execution[k:]) == r == rank(execution[k:] + permuted[k:]), "Execution rows change the check space")
        live = []
        for j in range(n):
            live.append(sum(x.index("1") <= j <= (n - 1 if i < k else x.rindex("1")) for i, x in enumerate(texts)))
        require(live == schedule.get("live_rows") and max(live) == row["w"], "Literal live-qubit schedule differs")
    return dict(output_id=row["output_id"], n=n, N=k + r, w=row["w"], exact_distance=2,
                error_coefficient=coefficient, intrinsic_k=row["intrinsic_k"],
                width_attained=True, optimal_by_universal_lower_bound=row["w"] == row["intrinsic_k"] + 1,
                output_identity="Retained certified ID; this elementary check does not rerun tensor canonicalization.")
