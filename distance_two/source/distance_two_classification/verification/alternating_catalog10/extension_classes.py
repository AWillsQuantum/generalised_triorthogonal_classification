"""Verify marked hyperplane extensions against original ten-variable physical catalog representatives."""
from array import array
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import argparse
import json
import struct
import subprocess
import sys

from check_arrays import HERE, LAYOUT, direct_support, file_row, header, sha
from extension_action import D2, PAIRS, TRIPLES, read, rref


def packed_words(triples):
    result=0;bit=0
    for k in range(10):
        bit+=1+k
        for i,j in combinations(range(k),2):
            result|=((i,j,k) in triples)<<bit
            bit+=1
    assert bit==175
    return result


def restrict(rows,normal):
    pivot=normal.bit_length()-1
    return [v^(rows[pivot] if normal>>j&1 else 0) for j,v in enumerate(rows) if j!=pivot]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extension',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    assert __debug__ and sys.byteorder=='little'
    args.output.mkdir()
    action=read(args.extension/'action.json');audit=read(args.extension/'orbit-audit.json')
    assert audit['status']=='PASS' and sha(args.extension/'orbits.txt')==audit['orbits_sha256']
    assert sha(args.extension/'action.json')==audit['action_sha256'] and audit['covered']==1<<27
    g={t for bit,t in zip(action['triple_bits'],TRIPLES,strict=True) if bit}
    orbit=[tuple(map(int,x.split())) for x in (args.extension/'orbits.txt').read_text().splitlines()]
    assert orbit[0]==(0,1);orbit=orbit[1:]
    pack=args.output/'marked-words.bin';values=args.output/'marked-hashes.bin'
    with pack.open('wb') as f:
        for index,_ in orbit:
            cross={(*PAIRS[pos],9) for j,pos in enumerate(action['free_pair_indices']) if index>>j&1}
            f.write(packed_words(g|cross).to_bytes(24,'little'))
    native=D2/'results/alternating10-unit28-key-check/hash-words'
    subprocess.run([str(native),str(pack),str(values)],check=True)
    marked=defaultdict(list)
    for (v,count),(alt,h) in zip(orbit,struct.iter_unpack('<QQ',values.read_bytes()),strict=True):
        assert alt==1
        marked[h].append((v,count))
    source=read(HERE/'source.json');offsets={};files={}
    for name in ('forms','hashes','dims','corrections_rm6','stabilizers'):
        p=HERE/'source'/(name+'.npy');files[name]=p
        assert sha(p)==source['files'][p.name]['sha256']
        offsets[name]=header(p,LAYOUT[name])
    hashes=array('Q')
    with files['hashes'].open('rb') as f:
        f.seek(offsets['hashes']);hashes.fromfile(f,LAYOUT['hashes'][1][0])
    found={h:i for i,h in enumerate(hashes) if h in marked}
    assert set(found)==set(marked)
    def field(name,i):
        return file_row(files[name],offsets[name],{'forms':16,'corrections_rm6':112,'dims':1,'stabilizers':8}[name],i)
    q9=D2/'verification/alternating_catalog9'
    # Literal contractions of original physical catalog matrices are independent of the extension invariant.
    # The controls include the full set of 317 nondegenerate nine-variable forms.
    sys.path.insert(0,str(q9))
    from controls import spectrum
    controls=read(q9/'controls.json');entry=action['catalog_entry']
    assert controls['catalog_sha256']==action['nine_catalog_sha256']
    position=controls['targets'].index(entry)
    assert controls['classes_with_identical_spectrum'][str(entry)]==[entry]
    target=controls['spectra'][position]
    assert spectrum(action['restricted_physical_basis'])==target
    scanner=q9/'scan-ranks';records=[];sums=Fraction(0)
    for h,i in sorted(found.items(),key=lambda p:p[1]):
        assert field('dims',i)==10
        support=direct_support(field('forms',i),field('corrections_rm6',i))
        assert action['hyperplane_minimum']<=len(support)<=32
        rows=[sum(((v>>j)&1)<<k for k,v in enumerate(support)) for j in range(10)]
        assert len(rref([*rows,(1<<len(support))-1]))==11
        assert all((x&y).bit_count()%2==0 for x in rows for y in rows)
        coeff=sum(((rows[x]&rows[y]&rows[z]).bit_count()%2)<<k for k,(x,y,z) in enumerate(combinations(range(10),3)))
        assert coeff==field('forms',i)
        inputs=[' '.join(map(str,(normal-1,*restrict(rows,normal)))) for normal in range(1,1024)]
        header_line=' '.join(str(x) for v in controls['spectra'] for x in v)
        response=subprocess.check_output([str(scanner)],input=header_line+'\n'+'\n'.join(inputs)+'\n',text=True).splitlines()
        assert response.pop()=='complete 1023'
        normals=[j+1 for j,mask in (map(int,line.split()) for line in response) if mask&(1<<position)]
        assert normals and len(set(normals))==len(normals)
        chosen=normals[0]
        assert spectrum(restrict(rows,chosen))==target
        aut=field('stabilizers',i)
        predicted=sum(Fraction(aut*count,action['group_order']) for _,count in marked[h])
        assert predicted==len(normals)
        sums+=Fraction(len(normals)*action['group_order'],aut)
        records.append(dict(catalog_index=i,catalog_hash=h,physical_logical_rows=rows,upper_length=len(support),
                            restriction_normal=chosen,matching_normals=normals,stabilizer_order=aut,marked_orbits=marked[h]))
    assert sums==2**27-1
    table=args.output/'classes.json'
    table.write_text(json.dumps(records,separators=(',',':'))+'\n')
    cert=dict(status='PASS',hyperplane_catalog_entry=entry,hyperplane_minimum=action['hyperplane_minimum'],
              marked_orbits=len(orbit),unmarked_intrinsic_ten_classes=len(records),verified_marked_mass=int(sums),
              independently_verified_catalog_hyperplanes=sum(len(r['matching_normals']) for r in records),
              witnesses_sha256=sha(table),action_sha256=sha(args.extension/'action.json'),orbit_audit_sha256=sha(args.extension/'orbit-audit.json'),
              source_catalog_sha256=sha(HERE/'source.json'),nine_frontier_sha256=action['nine_frontier_sha256'],
              literal_classifier_sha256=sha(q9/'controls.py'),literal_classifier_controls_sha256=sha(q9/'controls.json'),
              abstract_hash_sha256=sha(native),full_hyperplane_scanner_sha256=sha(scanner),source_sha256=sha(Path(__file__)))
    (args.output/'certificate.json').write_text(json.dumps(cert,indent=2)+'\n')
    print(len(orbit),len(records),cert['independently_verified_catalog_hyperplanes'],flush=True)


if __name__=='__main__':main()
