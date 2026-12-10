"""Bind the published nine-variable MinRank lower bound to the project's output ID."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from verify_catalog import D2, HERE, image, physical_rows, physical_words, sha, tensor, intrinsic


def canonical(words, worker):
    payload=' '.join(map(str,[9,*words]))+'\n'
    data=json.loads(subprocess.check_output([str(worker)], input=payload,text=True))
    assert data['bounded'] and image(9,words,data['basis'])==data['words']
    return data['words'],data['basis']


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    args=p.parse_args();assert __debug__ and not args.output.exists()
    source=HERE/'source/lb_lvl6.cpp'
    triples=re.search(r'CUBIC\{\{(.*?)\}\};',source.read_text(),re.S).group(1)
    monomials=[tuple(map(int,t)) for t in re.findall(r'\{(\d+), (\d+), (\d+)\}',triples)]
    assert len(monomials)==len(set(monomials))==12 and all(0<=a<b<c<9 for a,b,c in monomials)
    complements=[511 ^ sum(1<<i for i in t) for t in monomials]
    support=[v for v in range(512) if sum(v&m==m for m in complements)%2]
    assert len(support)%2==0
    supplied=physical_rows(support)
    assert all((a&b).bit_count()%2==0 for a in supplied for b in supplied)
    raw=physical_words(supplied);assert intrinsic(tensor(9,raw))==9
    catalog_path=HERE/'universe.json';catalog=json.loads(catalog_path.read_bytes())
    representative=next(r for r in catalog['records'] if r['catalog_entry']==53)
    worker=D2/'verification/intrinsic_normalization/normalize'
    left,l_basis=canonical(raw,worker);right,r_basis=canonical(representative['cubic_words'],worker)
    assert left==right
    src_protocol=representative['protocol'];assert src_protocol['n']==32
    executable=HERE/'lb-lvl6'
    result=subprocess.check_output([str(executable)],text=True,timeout=600)
    assert re.fullmatch(r'\s*m\s+LB\s+time, s\s+--\s+--\s+-+\s+9\s+32\s+[0-9]+\.[0-9]+\s*',result)
    doc=dict(status='PASS',catalog_entry=53,output_id=src_protocol['output_id'],witness_length=32,
             coset_weight_lower_bound=32,coefficient_indices=monomials,proof_tensor=raw,protocol_tensor=representative['cubic_words'],
             proof_to_common_basis=l_basis,protocol_to_common_basis=r_basis,common_words=left,
             source_commit='27825355eb9b8e6f1a5553b98fc063f29a8f47e1',minrank_source_sha256=sha(source),
             minrank_executable_sha256=sha(executable),minrank_stdout=result,worker_sha256=sha(worker),
             catalog_sha256=sha(catalog_path),verifier_sha256=sha(Path(__file__)))
    args.output.write_text(json.dumps(doc,indent=2)+'\n');print(doc['output_id'],32,flush=True)


if __name__=='__main__':main()
