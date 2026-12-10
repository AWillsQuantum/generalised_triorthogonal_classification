"""Independent source delta and GF(2) membership audit of the all-ranks profile."""
import hashlib,json,random
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def reduced(value,pivots):
    while value:
        row=pivots.get(value.bit_length()-1,0)
        if not row:break
        value^=row
    return value
def test_span(rows,width):
    pivots={}
    for row in rows:
        r=reduced(row,pivots)
        if r:pivots[r.bit_length()-1]=r
    actual={0}
    for row in rows:actual|={v^row for v in tuple(actual)}
    assert all((reduced(v,pivots)==0)==(v in actual) for v in range(1<<width))
wide=D2/'baseline/projective_wide';build=wide/'build-local';parent=D2/'baseline/projective_intervals/build-local'
raw=(parent/'raw.cpp').read_text().replace('n > 31','n > 33').replace('checks.size()<2 || checks.size()>4','checks.size()<2').replace('Supported check ranks are two through four','At least two check rows are required')
assert raw==(build/'raw.cpp').read_text()
fragment=(wide/'high_rank.inc').read_text()
assert (parent/'feasible.hpp').read_text().replace('    Mask span[16]={0};',fragment+'\n    Mask span[16]={0};')==(build/'feasible.hpp').read_text()
for name in ('marked.cpp','marked_code_canonical.hpp'):
    assert (build/name).read_bytes()==(parent/name).read_bytes()
assert raw.index('checks.size()>n/2')<raw.index('const auto space=label_space')
record=json.loads((build/'raw-projective-wide.build.json').read_bytes())
assert record['binary_sha256']==sha(build/'raw-projective-wide')
assert all(sha(build/name)==digest for name,digest in record['inputs']['sources'].items())
assert record['inputs']['builder_sha256']==sha(wide/'build.py')
assert record['inputs']['span_fragment_sha256']==sha(wide/'high_rank.inc')
control=json.loads((wide/'controls-v1.json').read_bytes());assert control['status']=='PASS'
assert all(sha(D2/name)==digest for name,digest in control['sources'].items())
assert control['workers']['raw-projective-wide']==record['binary_sha256']
rng=random.Random(20261209);count=0
for width in range(1,11):
    for rank in range(0,17):
        for trial in range(12):
            test_span([rng.randrange(1<<width) for _ in range(rank)],width);count+=1
result=dict(schema='d2-projective-wide-independent-source-review-v1',status='PASS',
 sources={str(p.relative_to(D2)):sha(p) for p in (Path(__file__),wide/'build.py',wide/'high_rank.inc',wide/'controls-v1.json',build/'raw-projective-wide.build.json')},
 binary_sha256=sha(build/'raw-projective-wide'),fresh_membership_tests=count,
 native_controls=dict(check_spaces=control['check_spaces'],levels=control['levels'],positive_orbits=control['positive_orbits']),
 findings=[
 'The only native deltas from the reviewed parent are the length cap 31 to 33, removal of check-rank<=4 restriction, and an exact upper-pivot GF(2) membership branch for rank>4.',
 'The physical rank guard checks.size()+maximum_q<=floor(n/2) precedes label_space. Thus r<=15 for accepted n<=33 and q>=1: unsigned syndrome shifts and all physical uint64_t masks are safe.',
 'Distinct upper pivots form a basis of the contraction span. Repeated elimination of the highest bit returns zero exactly for span members; rows need not be fully reduced. The branch handles dependencies and zero rows.',
 'Coordinate/basis invariant common-orthogonal collision obstruction and fixed-target capacity arguments are unchanged. Every ancestor of a projective target passes these necessary tests, preserving canonical-parent accessibility.',
 'The rank<=4 branch is byte-identical. All marked canonicalizer sources are byte-identical. Projective census is exact; visited prefixes are target-dependent and never asserted to be the full isotropic census.',
 'The builder re-invokes the pinned parent builder, checks linked source/object/library/header provenance there, then binds its fragment, generated source files, compiler, command, parent receipt and binary.'],
 scope='Certified triorthogonal input domains n<=33, r>=2, physical logical k<=14 and total physical rank<=floor(n/2).')
out=Path(__file__).with_name('wide-independent-source-review.json');assert not out.exists();out.write_text(json.dumps(result,indent=2)+'\n');print(out)
