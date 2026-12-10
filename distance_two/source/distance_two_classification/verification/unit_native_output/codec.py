"""Strict fixed-record reader; independent GF(2) physical/basis replay."""
import pathlib, struct

HEADER = struct.Struct('>8sIIQQII24s')
RECORD = struct.Struct('>QBB5H4Q11H6s')

def rank(vectors):
    pivots = {}
    for x in vectors:
        while x:
            p = x.bit_length()-1
            if p not in pivots:
                pivots[p] = x
                break
            x ^= pivots[p]
    return len(pivots)

def words(rows):
    bits = []
    for c, z in enumerate(rows):
        bits.append(z.bit_count() & 1)
        bits.extend((rows[a] & z).bit_count() & 1 for a in range(c))
        bits.extend((rows[a] & rows[b] & z).bit_count() & 1
                    for a in range(c) for b in range(a+1, c))
    return [sum(x << j for j, x in enumerate(bits[i:i+64]))
            for i in range(0, len(bits), 64)]

def intrinsic(rows):
    return rank([sum(((v & a & b).bit_count() & 1) << p
                     for p, (a,b) in enumerate((a,b) for i,a in enumerate(rows) for b in rows[i:]))
                 for v in rows])

def transform(rows, basis):
    result = []
    for b in basis:
        x = 0
        for j,r in enumerate(rows):
            if b >> j & 1: x ^= r
        result.append(x)
    return result

def read(path, expected=None):
    path = pathlib.Path(path)
    with path.open('rb') as f:
        magic,n,k,first,count,version,size,padding = HEADER.unpack(f.read(HEADER.size))
        assert magic == b'D2UNO11\0' and version == 1 and size == 80 and not any(padding)
        assert 8 <= n <= 30 and n % 2 == 0 and 1 <= k <= min(11,n//2-1)
        assert path.stat().st_size == HEADER.size + count*size
        if expected is not None: assert (n,k,first,count) == tuple(expected)
        for index in range(first,first+count):
            row = RECORD.unpack(f.read(size))
            ordinal,status,q,initial,points,colors,rounds,reserved = row[:8]
            key = list(row[8:12]); basis = list(row[12:23]); padding = row[23]
            assert ordinal == index and status in (0,1,2) and 0 <= q <= k and reserved == 0 and not any(padding)
            assert rounds <= 3 and points <= (1<<k)-1 and initial <= (1<<k)-1 and colors <= (1<<k)-1
            if status == 0:
                assert q < k and not any([initial,points,colors,rounds,*key,*basis])
            else:
                assert q == k and initial >= k and points >= k and colors >= 1
                if status == 1:
                    assert points <= 1024 and not any(basis[k:])
                    basis = basis[:k]
                    assert all(0 < b < 1<<k for b in basis) and rank(basis) == k
                    bits=k+k*(k-1)//2+k*(k-1)*(k-2)//6
                    used=(bits+63)//64
                    assert not any(key[used:]) and (bits%64 == 0 or key[used-1] >> (bits%64) == 0)
                    key=key[:used]
                    assert any(key)
                else:
                    assert points > 1024 and not any(key+basis)
            yield dict(index=index,status=status,intrinsic=q,initial_points=initial,
                       primal_points=points,colors=colors,refinements=rounds,words=key,basis=basis)

def replay(n,k,rows,record):
    assert len(rows)==k and all(0 < r < 1<<n for r in rows)
    full=rows+[(1<<n)-1]
    assert rank(full)==k+1
    assert all((a&b).bit_count()%2==0 for a in full for b in full)
    assert len({sum(((r>>j)&1)<<i for i,r in enumerate(rows)) for j in range(n)})==n
    assert intrinsic(rows)==record['intrinsic']
    if record['status']==1:
        assert words(transform(rows,record['basis']))==record['words']
