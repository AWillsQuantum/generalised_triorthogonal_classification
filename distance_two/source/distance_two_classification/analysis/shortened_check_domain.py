"""Recover a complete check rank by extending shortened parents from the preceding length."""
import argparse
from collections import Counter
from functools import reduce
import hashlib
from itertools import combinations
import json
from operator import or_
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def read(path):return json.loads(path.read_bytes())


def xor_span(rows):
    result=[0]
    for row in rows:result.extend([v^row for v in result])
    return result


def null_basis(equations,n):
    pivots={}
    for row in equations:
        for j in sorted(pivots,reverse=True):
            if row>>j&1:row^=pivots[j]
        if row:
            j=row.bit_length()-1
            for k,v in pivots.items():
                if v>>j&1:pivots[k]^=row
            pivots[j]=row
    return [(1<<i)|sum(((row>>i)&1)<<j for j,row in pivots.items()) for i in range(n) if i not in pivots]


def extensions(parents,n,canonical):
    outputs=set()
    stats=Counter()
    for rows in parents:
        # Input bases are already in RREF. Setting each old pivot bit to zero
        # selects one representative per possible extension coset.
        pivots=[r.bit_length()-1 for r in rows]
        assert len(set(pivots))==len(rows)
        assert all(sum((r>>j)&1 for r in rows)==1 for j in pivots)
        eq=[(1<<n)-1,*rows,*(a&b for a,b in combinations(rows,2)),*(1<<j for j in pivots)]
        generators=null_basis(eq,n)
        assert all((v&e).bit_count()%2==0 for v in generators for e in eq)
        parent=xor_span(rows)
        assert len(parent)==len(set(parent)) and all(v.bit_count()>=8 for v in parent[1:])
        valid=[]
        for word in xor_span(generators):
            if not word>>(n-1):continue
            stats['marked_cosets']+=1
            if all((word^v).bit_count()>=8 for v in parent):
                valid.append(word)
        stats['admissible_cosets']+=len(valid)
        if valid:
            packet=''.join(' '.join(map(str,[n,len(rows)+1,*rows,v]))+'\n' for v in valid)
            answers=subprocess.check_output([str(canonical)],input=packet,text=True).splitlines()
            assert len(answers)==len(valid)
            outputs.update(tuple(json.loads(line)) for line in answers)
    return outputs,stats


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('n',type=int)
    parser.add_argument('rank',type=int)
    parser.add_argument('output',type=Path)
    parser.add_argument('--compare-to-existing',action='store_true')
    parser.add_argument('--native-control',action='store_true')
    args=parser.parse_args()
    n=args.n;r=args.rank
    assert __debug__ and r>=1 and n>=9 and not args.output.exists()
    previous=ROOT/'results/engaging'/f'check-domain-n{n-1}'
    source_audit=ROOT/'analysis'/f'check-domain-n{n-1}-audit.json'
    bound=read(source_audit)
    assert bound['passed'] and bound['length']==n-1
    rel=f'rank-{r:02d}/parents.txt'
    path=previous/rel
    assert sha(path)==bound['receipt_sha256_inventory'][rel]
    header,*lines=path.read_text().splitlines()
    token,old,min_weight,tri,old_rank,declared=header.split()
    assert token=='D2CHECK1' and list(map(int,(old,min_weight,tri,old_rank,declared)))==[n-1,8,1,r-1,len(lines)]
    parents=[tuple(map(int,line.split())) for line in lines]
    assert all(len(p)==r-1 and all(0<v<1<<(n-1) for v in p) for p in parents)
    canonical=ROOT/'analysis/canonical-code'
    out=args.output
    out.mkdir()
    outputs,stats=extensions(parents,n,canonical)
    proof={}
    if args.native_control:
        native=ROOT/'analysis/sweep-build/check-domain-step'
        build=native.with_suffix('.build.json')
        assert sha(native) in read(build)['sha256'].values()
        padded=out/'padded-parents.txt'
        padded.write_text(' '.join([token,str(n),min_weight,tri,old_rank,declared])+'\n'+''.join(x+'\n' for x in lines))
        raw=out/'unrestricted.jsonl'
        with raw.open('wb') as log:subprocess.run([str(native),str(padded),'0',declared],stdout=log,check=True)
        *children,footer=[json.loads(line) for line in raw.open()]
        independent={tuple(row['check_rows']) for row in children}
        assert footer['children']==len(children)==len(independent) and independent==outputs
        proof.update(native_sha256=sha(native),native_build_sha256=sha(build),native_output_sha256=sha(raw),
                     padded_parents_sha256=sha(padded),native_summary=footer)
    if args.compare_to_existing:
        existing=ROOT/'results/engaging'/f'check-domain-n{n}'
        check=ROOT/'analysis'/f'check-domain-n{n}-audit.json'
        reference=read(check)
        expected=set()
        for raw in sorted((existing/f'rank-{r:02d}').glob('*.jsonl')):
            assert sha(raw)==reference['receipt_sha256_inventory'][str(raw.relative_to(existing))]
            for line in raw.open():
                item=json.loads(line)
                if item['kind']=='child':expected.add(tuple(item['check_rows']))
        assert expected==outputs and read(existing/f'rank-{r:02d}/census.json')['classes']==len(expected)
        proof['complete_same_length_audit_sha256']=sha(check)
    classes=out/'classes.jsonl'
    full=eligible=0
    with classes.open('w') as stream:
        for rows in sorted(outputs):
            assert len(rows)==r
            full_flag=reduce(or_,rows,0)==(1<<n)-1
            distinct=len({sum(((row>>j)&1)<<i for i,row in enumerate(rows)) for j in range(n)})
            full+=full_flag;eligible+=full_flag and distinct<n
            stream.write(json.dumps(list(rows),separators=(',',':'))+'\n')
    report=dict(status='PASS',scope='Complete check-space orbit set at the stated length and rank.',
                n=n,r=r,parents=len(parents),classes=len(outputs),full_support=full,distance_two_eligible=eligible,
                **stats,classes_sha256=sha(classes),parent_sha256=sha(path),previous_audit_sha256=sha(source_audit),
                canonicalizer_sha256=sha(canonical),source_sha256=sha(Path(__file__)),**proof)
    (out/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(n,r,len(parents),len(outputs),full,eligible,stats,flush=True)


if __name__=='__main__':main()
