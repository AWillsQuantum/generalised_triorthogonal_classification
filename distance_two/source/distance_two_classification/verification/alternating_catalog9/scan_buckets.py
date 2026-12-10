"""Check all projective bucket records against the three remaining dimension-nine output classes."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

PROOF='d91fbb08d2833088ce9d0da26c7f0fe7e0519a71757b3a24761b2b4ba15c10f5'
RAW='1cad6591a8af1a5c62590ffafe454288a2b96129c746cf051e7ae7dcadef46da'
PARTITION='f8866164a4f4e771b712d8851f22f82efeb2c9e2a8fc6c6d66e6000c0ab64fe7'


def read(path): return json.loads(path.read_bytes())
def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream,'sha256').hexdigest()


def scan(exe, spectra, rows):
    payload=''.join(' '.join(map(str,x))+'\n' for x in spectra)
    payload+=''.join(' '.join(map(str,[i,*r]))+'\n' for i,r in enumerate(rows))
    out=subprocess.check_output([str(exe)],input=payload,text=True,timeout=900).splitlines()
    assert out.pop()==f'complete {len(rows)}'
    hits={}
    for line in out:
        i,mask=map(int,line.split());assert 0<=i<len(rows) and i not in hits and 1<=mask<=7
        hits[i]=mask
    return hits


def one(item):
    number, campaign, entry, spectra, exe=item
    path=campaign/entry['file']
    assert path.name==f'bucket-{number:03}-unique.receipt.json' and sha(path)==entry['sha256']
    receipt=read(path)
    assert receipt['bucket']==number and receipt['identity']['partition_sha256']==PARTITION
    flags=path.with_name(f'bucket-{number:03}-unique.jsonl')
    rows=[];addresses=[];dims=Counter();h=hashlib.sha256();mass=0;count=0
    with flags.open('rb') as stream:
        for index,line in enumerate(stream):
            h.update(line);record=json.loads(line);q=record['intrinsic_k'];raw=record['flag']
            assert raw['kind']=='projective_orbit' and len(raw['logical_rows'])==9 and 0<=q<=9
            count+=1;mass+=raw['orbit_size'];dims[q]+=1
            if q==9:
                rows.append(raw['logical_rows']);addresses.append(index)
    assert h.hexdigest()==receipt['output_sha256'] and count==receipt['projective_orbits'] and mass==receipt['projective_mass']
    hits=scan(exe,spectra,rows)
    return dict(bucket=number,receipt_sha256=entry['sha256'],flags_sha256=h.hexdigest(),flags=count,
                mass=mass,intrinsic_dimensions=dims,hits=[dict(bucket_ordinal=addresses[i],logical_rows=rows[i],mask=m) for i,m in hits.items()])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('source','campaign','output'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--workers',type=int,required=True)
    args=parser.parse_args()
    assert __debug__ and args.workers>0
    src=args.source.resolve();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    manifest=src/'manifest.json';common=read(manifest)
    assert src.name=='catalog9-'+sha(manifest)[:16]
    for name,digest in common.items(): assert sha(src/name)==digest
    controls=read(src/'controls.json');catalog=read(src/'universe.json')
    assert controls['status']=='PASS' and controls['catalog_sha256']==sha(src/'universe.json')
    assert catalog['through28_classes_needing_physical_test']==controls['targets']==[35,49,53]
    spectra=controls['spectra']
    assert controls['scanner_source_sha256']==sha(src/'scan_ranks.cpp')
    compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0]
    exe=out/'scan-ranks';subprocess.run(['g++','-O3','-std=c++20',str(src/'scan_ranks.cpp'),'-o',str(exe)],check=True)
    rows=catalog['records'];control_hits=scan(exe,spectra,[r['protocol']['logical_rows'] for r in rows])
    expected={i:sum(1<<j for j,t in enumerate(controls['targets']) if r['catalog_entry'] in controls['classes_with_identical_spectrum'][str(t)])
              for i,r in enumerate(rows)}
    assert control_hits=={i:m for i,m in expected.items() if m}
    proofpath=args.campaign/'q09-ledger.proof.json';assert sha(proofpath)==PROOF
    proof=read(proofpath);assert proof['raw_sha256']==RAW and proof['execution_provenance']['partition_manifest_sha256']==PARTITION
    entries=proof['execution_provenance']['bucket_receipts'];assert len(entries)==64
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        receipts=list(pool.map(one,[(i,args.campaign,v,spectra,exe) for i,v in enumerate(entries)]))
    assert sum(r['flags'] for r in receipts)==proof['projective_orbits']==1399700
    assert sum(r['mass'] for r in receipts)==proof['projective_mass']
    result=dict(schema='d2-nine-dimensional-target-spectrum-scan-v1',status='PASS',records=proof['projective_orbits'],
                catalog_source_manifest_sha256=sha(manifest),compiler=compiler,binary_sha256=sha(exe),proof_sha256=PROOF,
                raw_sha256=RAW,controls_sha256=sha(src/'controls.json'),buckets=receipts,total_hits=sum(len(r['hits']) for r in receipts))
    tmp=out/f'result-{os.getpid()}.tmp';tmp.write_text(json.dumps(result,separators=(',',':'))+'\n')
    dest=out/'scan.json'
    if dest.exists():
        assert sha(dest)==sha(tmp);tmp.unlink()
    else: tmp.replace(dest)
    print(result['records'],result['total_hits'],sha(dest),flush=True)


if __name__=='__main__':
    main()
