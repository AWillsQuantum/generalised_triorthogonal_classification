"""Bounded exact-normalizer throughput tranche over complete unit n28 levels."""
from collections import Counter
import json
from pathlib import Path
import os
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent;D2=HERE.parents[2];NORMAL=D2/'verification/intrinsic_normalization'
sys.path.insert(0,str(NORMAL))
from independent_audit import sha,image,rank,tensor,intrinsic
from independent_physical import physical_words

def quotient(rows):
    pairs=[(a,b) for a in range(len(rows)) for b in range(a,len(rows))];pivots={};chosen=[];basis=[]
    for i,row in enumerate(rows):
        vector=sum(((row&rows[a]&rows[b]).bit_count()%2)<<j for j,(a,b) in enumerate(pairs))
        while vector:
            bit=(vector&-vector).bit_length()-1
            if bit not in pivots:pivots[bit]=vector;chosen.append(row);basis.append(1<<i);break
            vector^=pivots[bit]
    return chosen,basis

def solve(records,chunk):
    outputs=[];begun=time.monotonic();binary=NORMAL/'normalize'
    env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
    for start in range(0,len(records),chunk):
        part=records[start:start+chunk];payload=''.join(' '.join(map(str,[r['q'],*r['words']]))+'\n' for r in part)
        completed=subprocess.run([str(binary)],input=payload,text=True,capture_output=True,check=True,timeout=300,env=env)
        values=[json.loads(line) for line in completed.stdout.splitlines()];assert len(values)==len(part)
        for row,value in zip(part,values,strict=True):
            assert value['q']==row['q']
            if value['bounded']:assert image(row['q'],row['words'],value['basis'])==value['words']
            else:assert 'basis' not in value and 'words' not in value
        outputs.extend(values)
    return outputs,time.monotonic()-begun

def main():
    output=HERE/'tranche1';assert not output.exists();output.mkdir()
    build=json.loads((NORMAL/'normalize.build.json').read_bytes());assert build['code_sha256']==sha(NORMAL/'normalize.cpp') and build['binary_sha256']==sha(NORMAL/'normalize')
    directory=D2/'results/engaging/projective-descent-6dd9531222dd5d1c-n28';sizes={10:835370,11:96825,12:4366};counts={10:512,11:128,12:128};measurements=[]
    old=json.loads((NORMAL/'through27-translation.json').read_bytes())['classes'];known={(v['q'],tuple(v['words'])) for v in old.values() if v['branch']=='bounded'}
    for k in (10,11,12):
        rawpath=directory/f'q{k:02}-raw.jsonl';indices={i*(sizes[k]-1)//(counts[k]-1) for i in range(counts[k])};records=[];seen=set();hist=Counter();begun=time.monotonic()
        with rawpath.open() as stream:
            for i,line in enumerate(stream):
                raw=json.loads(line)
                if raw['kind']=='projective_census':census=raw;break
                assert raw['n']==28 and raw['k']==k and raw['check_rows']==[(1<<28)-1]
                q=raw['intrinsic_k'];hist[q]+=1
                if i in indices or q not in seen:
                    chosen,basis=quotient(raw['logical_rows']);assert len(chosen)==q and rank(basis)==q
                    words=physical_words(chosen);assert intrinsic(tensor(q,words))==q
                    records.append(dict(index=i,raw=raw,q=q,intrinsic_physical_rows=chosen,quotient_basis_in_logical_rows=basis,words=words))
                seen.add(q)
        assert i==sizes[k] and i==census['nonzero_representatives']
        packing_seconds=time.monotonic()-begun
        (output/f'q{k:02}-inputs.jsonl').write_text(''.join(json.dumps(r,separators=(',',':'))+'\n' for r in records))
        answers,elapsed=solve(records,64)
        (output/f'q{k:02}-answers.jsonl').write_text(''.join(json.dumps([r['index'],v],separators=(',',':'))+'\n' for r,v in zip(records,answers,strict=True)))
        bounded=[v for v in answers if v['bounded']];keys={(v['q'],tuple(v['words'])) for v in bounded}
        measurement=dict(k=k,complete_raw_candidates=i,raw_sha256=sha(rawpath),raw_census=census,intrinsic_histogram=dict(hist),sample_candidates=len(records),
            sample_bounded=len(bounded),sample_unbounded=len(answers)-len(bounded),sample_distinct_bounded_classes=len(keys),
            sample_known_legacy_classes=len(keys&known),sample_new_bounded_classes=len(keys-known),packing_seconds=packing_seconds,
            batched_seconds=elapsed,candidates_per_second=len(records)/elapsed,linear_one_core_projection_seconds=elapsed/len(records)*i)
        if k==10:
            comparison,individual=solve(records[:64],1)
            for x,y in zip(comparison,answers[:64],strict=True):assert {f:v for f,v in x.items() if f!='checked_bliss_peak_words'}=={f:v for f,v in y.items() if f!='checked_bliss_peak_words'}
            _,batched64=solve(records[:64],64);measurement['process_overhead_control']=dict(candidates=64,individual_seconds=individual,batched_seconds=batched64,ratio=individual/batched64)
        measurements.append(measurement);print(json.dumps(measurement),flush=True)
    result=dict(status='PASS',scope='Measured deterministic spread and every encountered intrinsic dimension; extrapolations are estimates, not completed processing.',
        source_sha256=sha(Path(__file__)),normalizer_sha256=sha(NORMAL/'normalize'),normalizer_source_sha256=sha(NORMAL/'normalize.cpp'),
        build_sha256=sha(NORMAL/'normalize.build.json'),legacy_registry_sha256=sha(NORMAL/'through27-translation.json'),measurements=measurements,
        files={p.name:sha(p) for p in output.iterdir() if p.is_file()})
    (output/'benchmark.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
