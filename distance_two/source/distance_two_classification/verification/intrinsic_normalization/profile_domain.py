"""Partition a complete physical corpus by necessary intrinsic invariants."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import random
import subprocess

from test_normalize import HERE,pack
from batch import physical_words,sha


def run(rows):
    data=''.join(' '.join(map(str,[len(row),*physical_words(row)]))+'\n' for row in rows)
    proc=subprocess.run([str(HERE/'descriptor')],input=data,text=True,capture_output=True,check=True,timeout=180)
    result=[json.loads(line) for line in proc.stdout.splitlines()]
    assert len(rows)==len(result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('corpus',type=Path)
    p.add_argument('out',type=Path);p.add_argument('--workers',type=int,default=2);a=p.parse_args()
    corpus=json.loads((a.corpus/'corpus.json').read_bytes());path=a.corpus/'inputs.jsonl'
    assert sha(path)==corpus['inputs_sha256'];rows=[json.loads(line) for line in path.open()]
    assert len(rows)==corpus['inputs'] and all(row['index']==i and row['words']==pack(row['intrinsic_physical_rows']) for i,row in enumerate(rows))
    pending=list(range(len(rows)));bucket=defaultdict(list);profiles={};bounded=Counter()
    def calculate(indices):
        items=[rows[i]['intrinsic_physical_rows'] for i in indices]
        return list(zip(indices,run(items),strict=True))
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for group in pool.map(calculate,[pending[i:i+12] for i in range(0,len(pending),12)]):
            for idx,report in group:
                if report['bounded']:
                    bounded[report['q']]+=1;continue
                rng=random.Random(10000+idx);reference=rows[idx]['intrinsic_physical_rows'];other=reference.copy()
                for _ in range(3*len(other)):
                    i,j=rng.sample(range(len(other)),2);other[i]^=other[j]
                assert run([other])[0]==report
                # Group using complete numerical arrays. The digest names the
                # descriptor in the file; digest collisions are explicitly checked.
                exact=json.dumps([report['q'],report['descriptor']],separators=(',',':'))
                label=hashlib.sha256(exact.encode()).hexdigest()
                if label in profiles:assert profiles[label]==report['descriptor']
                profiles[label]=report['descriptor']
                bucket[(report['q'],exact)].append(idx)
    groups=[dict(q=q,indices=ids,descriptor_sha256=hashlib.sha256(exact.encode()).hexdigest()) for (q,exact),ids in sorted(bucket.items())]
    a.out.write_text(json.dumps(dict(scope='Complete corpus: equality of descriptors is only a necessary condition. Distinct descriptor arrays distinguish tensors.',
        corpus_sha256=sha(a.corpus/'corpus.json'),inputs_sha256=sha(path),binary_sha256=sha(HERE/'descriptor'),verifier_sha256=sha(Path(__file__)),
        records=len(rows),bounded_by_q=bounded,unbounded_groups=groups,descriptors=profiles),separators=(',',':'))+'\n')
    print('bounded',dict(bounded),'unbounded bucket sizes',dict(Counter(len(g['indices']) for g in groups)),flush=True)


if __name__=='__main__':main()
