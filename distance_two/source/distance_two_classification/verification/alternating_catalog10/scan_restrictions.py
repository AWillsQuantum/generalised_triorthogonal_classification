"""Scan a registered interval of eleven-row parent flags with bounded, restartable blocks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import struct
import time


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('package',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--workers',type=int,required=True)
    args=p.parse_args();root=args.package;out=args.output;start_time=time.monotonic()
    assert __debug__ and args.workers>0
    if hasattr(os,'sched_getaffinity'):assert len(os.sched_getaffinity(0))>=args.workers
    meta=json.loads((root/'manifest.json').read_bytes());fingerprint=sha(root/'manifest.json')
    for name,h in meta['files'].items():assert sha(root/name)==h
    assert sha(Path(__file__))==meta['files']['scan_restrictions.py']
    src=root/'parents-u32be.bin';targets=root/'targets.bin'
    expected=meta['end']-meta['first']
    assert src.stat().st_size==44*meta['parents'] and 0<=meta['first']<meta['end']<=meta['parents']
    out.mkdir(parents=True,exist_ok=True)
    lock=out/'run.lock'
    import fcntl
    with lock.open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        selected=meta.get('four_word_selection', False)
        save_observed=meta.get('save_all_hashes', False)
        fields=6 if selected else 5
        exe=out/('restrict-selected' if selected else 'restrict-hyperplanes')
        name='restrict_selected.cpp' if selected else 'restrict_hyperplanes.cpp'
        if meta.get('parent_normal_orbits'):
            assert selected
            name='restrict_normal_orbits.cpp'
            exe=out/'restrict-normal-orbits'
        compiler='/opt/cray/pe/gcc-native/14/bin/g++' if meta['site']=='perlmutter' else 'c++'
        cmd=[compiler,'-std=c++20','-O3','-I'+str(root),str(root/name),'-o',str(exe)]
        if meta['site']=='perlmutter':cmd+=['-static-libstdc++','-static-libgcc']
        subprocess.run(cmd,check=True)
        identity=dict(package_sha256=fingerprint,native_sha256=sha(exe),parent_file_sha256=sha(src),target_sha256=sha(targets))
        def process(first):
            length=min(meta['block'],meta['end']-first);file=out/f'hits-{first:08}.txt';receipt=file.with_suffix('.json')
            observed=out/f'observed-{first:08}.bin'
            if receipt.exists():
                doc=json.loads(receipt.read_bytes())
                assert doc['identity']==identity and doc['first']==first and len(doc['counts'])==fields and doc['counts'][:2]==[length,length*2047] and doc['sha256']==sha(file)
                if save_observed:assert doc['observed_sha256']==sha(observed)
                return file,doc
            temp=file.with_suffix('.writing');t=time.monotonic()
            numbers=list(map(int,subprocess.check_output([str(exe),str(meta['n']),str(src),str(first),str(length),
                                str(targets),str(temp),str(observed) if save_observed else '-'],text=True,timeout=1200).split()))
            assert len(numbers)==fields and numbers[:2]==[length,length*2047] and numbers[1:]==sorted(numbers[1:],reverse=True) and numbers[-1]>=0
            temp.replace(file);doc=dict(identity=identity,first=first,counts=numbers,sha256=sha(file),seconds=time.monotonic()-t)
            if save_observed:doc['observed_sha256']=sha(observed)
            rec=receipt.with_suffix('.writing');rec.write_text(json.dumps(doc)+'\n');rec.replace(receipt)
            return file,doc
        totals=[0]*fields;seen=set();proofs={};merged=out/'hits.merging';observed_keys=set()
        with ThreadPoolExecutor(max_workers=args.workers) as pool,merged.open('wb') as target:
            for f,r in pool.map(process,range(meta['first'],meta['end'],meta['block'])):
                totals=[a+b for a,b in zip(totals,r['counts'],strict=True)];ids=set()
                for line in f.open('rb'):
                    idx,key,*rows=map(int,line.split());assert len(rows)==10 and idx not in ids and all(0<v<1<<meta['n'] for v in rows)
                    ids.add(idx)
                    if idx not in seen:target.write(line);seen.add(idx)
                assert len(ids)==r['counts'][-1];proofs[str(r['first'])]=sha(f.with_suffix('.json'))
                if save_observed:
                    binary=out/f"observed-{r['first']:08}.bin"
                    keys=[k for (k,) in struct.iter_unpack('<Q',binary.read_bytes())]
                    assert len(keys)<=r['counts'][-2] and keys==sorted(set(keys))
                    observed_keys.update(keys)
        assert totals[:2]==[expected,expected*2047];dest=out/'hits.txt';merged.replace(dest)
        report=dict(status='PASS',scope=meta['scope'],n=meta['n'],first_parent=meta['first'],end_parent=meta['end'],
                    hyperplanes=totals[1],projective_hyperplanes=totals[2],intrinsic10_hyperplanes=totals[-2],
                    sample=expected,resolved=len(seen),identity=identity,source_sha256=sha(root/name),
                    parts=proofs,hits_sha256=sha(dest),catalog_basis=False,seconds=time.monotonic()-start_time,
                    workers=args.workers,bounds_sha256=meta['bounds_sha256'])
        if selected:report['selected_projective_hyperplanes']=totals[3]
        if meta.get('parent_normal_orbits'):report['parent_normal_orbits']=True
        if save_observed:
            all_keys=out/'observed.bin'
            with all_keys.open('wb') as output:
                for k in sorted(observed_keys):output.write(struct.pack('<Q',k))
            report.update(observed_classes=len(observed_keys),observed_sha256=sha(all_keys))
        rec=out/'search.json';tmp=rec.with_suffix('.writing');tmp.write_text(json.dumps(report)+'\n');tmp.replace(rec)
        print(totals,len(seen),report['seconds'],flush=True)


if __name__=='__main__':main()
