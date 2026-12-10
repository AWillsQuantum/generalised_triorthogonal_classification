"""Find length-30 realizations by extending physical representatives of two hard hyperplane forms."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import argparse
import json
import struct
import subprocess
import sys
import tempfile

from check_arrays import HERE, sha
from extension_action import D2, apply, read
from extension_classes import restrict

sys.path.insert(0,str(D2/'analysis'))
from propose_logical_pruning import basis, nullspace, reduce

LENGTH = 30
UNIT = (1 << LENGTH) - 1


def rows_for(support):
    return [sum(((v>>j)&1)<<k for k,v in enumerate(support)) for j in range(10)]


def projected_support_size(rows):
    return len({sum(((v>>k)&1)<<i for i,v in enumerate(rows)) for k in range(LENGTH)})


def matching_normals(rows, scanner, controls, entry):
    flags=controls['targets'].index(entry)
    header=' '.join(str(v) for row in controls['spectra'] for v in row)
    lines=[' '.join(map(str,[normal-1,*restrict(rows,normal)])) for normal in range(1,1024)]
    result=subprocess.check_output([str(scanner)],input='\n'.join([header,*lines])+'\n',text=True).splitlines()
    assert result.pop()=='complete 1023'
    return [normal+1 for normal,match in (map(int,line.split()) for line in result) if match&(1<<flags)]


def candidates(rows):
    space=basis([*rows,UNIT])
    assert len(space)==10 and projected_support_size(rows)==LENGTH
    assert all((x&y).bit_count()%2==0 for x in space for y in space)
    dual=nullspace(space,LENGTH)
    quotient=basis([reduce(v,space) for v in dual])
    assert len(dual)==20 and len(quotient)==10
    vectors=[0]
    for x in quotient:
        vectors.extend([v^x for v in vectors])
    assert len(set(vectors))==1024
    return vectors[1:]


def intrinsic_dimension(rows):
    pairs=list(combinations(range(10),2))
    return len(basis([sum(((v&rows[i]&rows[j]).bit_count()%2)<<p for p,(i,j) in enumerate(pairs)) for v in rows]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bounds',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    assert __debug__ and not args.output.exists()
    args.output.mkdir()
    desc=read(args.bounds/'bounds.json')
    assert desc['status']=='PASS' and desc['complete_catalog_invariant_replayed']
    for name,digest in desc['files'].items():
        assert sha(args.bounds/name)==digest
    lo=(args.bounds/'lower-bounds-u8.bin').read_bytes()
    hi=(args.bounds/'upper-bounds-u8.bin').read_bytes()
    shorter=read(args.bounds/'shorter-supports.json')
    q9=D2/'verification/alternating_catalog9'
    controls=read(q9/'controls.json')
    scanner=q9/'scan-ranks'
    worker=D2/'results/alternating10-physical28/hash-physical'
    assert sha(worker)==desc['evidence'][str(worker.relative_to(D2))]
    moments=read(D2/'results/alternating-nine-global-pareto.json')
    hits={}; receipts={}; checked=0
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        packed=Path(tmp)/'rows'; values=Path(tmp)/'hashes'
        for entry in (35,49):
            folder=D2/f'results/extension10-form{entry}-physical'
            cert=read(folder/'certificate.json')
            assert sha(folder/'classes.json')==cert['witnesses_sha256']
            assert sha(scanner)==cert['full_hyperplane_scanner_sha256']
            assert sha(q9/'controls.json')==cert['literal_classifier_controls_sha256']
            records=read(folder/'classes.json')
            index={r['catalog_hash']:r['catalog_index'] for r in records}
            assert len(index)==len(records)
            seeds={}; origins=Counter()
            def add(rows):
                key=tuple(basis([*rows,UNIT]))
                if key not in seeds:
                    seeds[key]=rows
            original,=[r for r in moments['protocols'] if r['catalog_entry']==entry]
            assert original['n']==LENGTH
            add(original['logical_rows'])
            for r in records:
                i=r['catalog_index']
                if hi[i]!=LENGTH:
                    continue
                assert lo[i]==LENGTH
                if r['upper_length']==LENGTH:
                    physical=r['physical_logical_rows']
                    normals=r['matching_normals']
                else:
                    physical=rows_for(shorter[str(i)])
                    normals=matching_normals(physical,scanner,controls,entry)
                assert normals
                for normal in normals:
                    add(restrict(physical,normal))
                origins[i]=len(normals)
            observed=Counter(); degenerate=set()
            for rows in seeds.values():
                vectors=candidates(rows)
                with packed.open('wb') as f:
                    for v in vectors:
                        f.write(struct.pack('<10I',*rows,v))
                subprocess.run([str(worker),str(packed),str(values),'0',str(len(vectors))],check=True)
                for (h,),v in zip(struct.iter_unpack('<Q',values.read_bytes()),vectors,strict=True):
                    if h not in index:
                        if h not in degenerate:
                            assert intrinsic_dimension([*rows,v])==9
                            degenerate.add(h)
                        continue
                    i=index[h];observed[i]+=1
                    assert lo[i]==LENGTH
                    if hi[i]!=LENGTH and i not in hits:
                        physical=[*rows,v]
                        assert intrinsic_dimension(physical)==10
                        hits[i]=(h,physical)
            assert len(degenerate)<=1 and set(origins)<=observed.keys()
            checked+=len(seeds)*1023
            receipts[entry]=dict(distinct_seeds=len(seeds),source_ten_inputs=len(origins),physical_lifts=len(seeds)*1023,
                intrinsic_ten_classes=len(observed),catalog_indices=sorted(observed),incidences=sum(observed.values()),
                degenerate_hashes=sorted(degenerate),marked_certificate_sha256=sha(folder/'certificate.json'))
            print(entry,len(seeds),len(observed),len(hits),flush=True)
    path=args.output/'hits.txt'
    with path.open('w') as f:
        for i,(h,rows) in sorted(hits.items()):
            print(i,h,*rows,file=f)
    report=dict(status='PASS',sample=checked,resolved=len(hits),hits_sha256=sha(path),by_hyperplane=receipts,
        input_bounds_sha256=sha(args.bounds/'bounds.json'),nine_frontier_sha256=sha(D2/'results/alternating-nine-global-pareto.json'),
        worker_sha256=sha(worker),source_sha256=sha(Path(__file__)))
    (args.output/'search.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
