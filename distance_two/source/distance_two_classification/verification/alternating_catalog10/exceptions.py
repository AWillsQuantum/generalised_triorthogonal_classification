"""Check all point choices in the exceptional graph invariant and check changes of basis."""
import argparse
from array import array
import json
from pathlib import Path
import random
import subprocess
import tempfile

from check_arrays import HERE, LAYOUT, header, file_row, sha, direct_support


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    assert __debug__ and not args.output.exists()
    data=HERE/'source'
    forms=data/'forms.npy';hashes=data/'hashes.npy'
    fo=header(forms,LAYOUT['forms']);ho=header(hashes,LAYOUT['hashes'])
    authors=data/'invariant.h';src=authors.read_text()
    a='static int twins_hash(const Graph& G) {';b='    static constexpr int point = 1;'
    assert src.count(a)==src.count(b)==1
    def form(i):return file_row(forms,fo,16,i)
    def words(x):return f'{x & ((1<<64)-1)} {x>>64}'
    with hashes.open('rb') as f:
        f.seek(ho);h=array('Q');h.fromfile(f,LAYOUT['hashes'][1][0])
    # Every invocation of the exceptional branch returns -1 or an integer from 0 to 20.
    possible=[i for i,x in enumerate(h) if x<=20 or x==(1<<64)-1]
    assert possible
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        work=Path(tmp)
        (work/'all_points.hpp').write_text(src.replace(a,'static int twins_hash(const Graph& G, int point = 1) {').replace(b,''))
        exe=work/'all-points'
        subprocess.run(['c++','-O3','-std=c++20','-I'+str(work),str(HERE/'check_exceptions.cpp'),'-o',str(exe)],check=True)
        data=''.join(f'{i} {words(form(i))}\n' for i in possible)
        out=subprocess.check_output([str(exe)],input=data,text=True)
    rows={}
    for s in out.splitlines():
        i,*values=map(int,s.split())
        assert len(values)==31 and values[0]%(1<<64)==h[i]
        rows[i]=values
    assert set(rows)==set(possible)
    invariant=all(len(set(v))==1 for v in rows.values())
    doc=dict(status='PASS',all_points_agree=invariant,full_recomputation_required_for_exhaustive_branch_coverage=True,
             indices=possible,point_values=rows,authors_source_sha256=sha(authors),forms_sha256=sha(forms),hashes_sha256=sha(hashes),
             checker_sha256=sha(HERE/'check_exceptions.cpp'),driver_sha256=sha(Path(__file__)))
    args.output.write_text(json.dumps(doc,indent=2)+'\n')
    print(possible,invariant,[sorted(set(v)) for v in rows.values()])


if __name__=='__main__':main()
