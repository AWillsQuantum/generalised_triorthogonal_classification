"""Recompute every canonical class on the laptop and compare all platform parts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

from batch import sha, verify


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('corpus',type=Path);p.add_argument('output',type=Path);p.add_argument('parts',type=Path,nargs='+')
    a=p.parse_args();root=Path(__file__).parent;binary=root/'normalize'
    build=root/'build.json';record=json.loads(build.read_bytes());assert record['code_sha256']==sha(root/'normalize.cpp') and record['binary_sha256']==sha(binary)
    corpus=json.loads((a.corpus/'corpus.json').read_bytes());input_path=a.corpus/'inputs.jsonl';assert sha(input_path)==corpus['inputs_sha256']
    rows=[json.loads(s) for s in input_path.open()];key={}
    for part in a.parts:
        receipt=json.loads(part.with_suffix('.receipt.json').read_bytes())
        assert receipt['identity']['corpus_sha256']==sha(a.corpus/'corpus.json') and receipt['data_sha256']==sha(part)
        for row in part.open():
            i,val=json.loads(row);verify(rows[i],val)
            signature=(val['bounded'],val['q'],val.get('words'))
            if i in key:assert signature==key[i]
            key[i]=signature
    assert set(key)==set(range(len(rows))) and len(rows)==corpus['inputs']
    def replay(chunk):
        command=''.join(' '.join(map(str,[len(row['intrinsic_physical_rows']),*row['words']]))+'\n' for row in chunk)
        result=subprocess.run([str(binary.resolve())],input=command,text=True,capture_output=True,check=True,timeout=300)
        for row,value in zip(chunk,result.stdout.splitlines(),strict=True):
            recovered=json.loads(value);verify(row,recovered)
            assert (recovered['bounded'],recovered['q'],recovered.get('words'))==key[row['index']]
    with ThreadPoolExecutor(max_workers=3) as workers:
        for _ in workers.map(replay,[rows[i:i+12] for i in range(0,len(rows),12)]):pass
    a.output.write_text(json.dumps(dict(passed=True,records=len(rows),corpus_sha256=sha(a.corpus/'corpus.json'),
        input_sha256=sha(input_path),source_sha256=sha(root/'normalize.cpp'),local_worker_sha256=sha(binary),local_build_sha256=sha(build),
        verifier_sha256=sha(Path(__file__)),parts={part.name:sha(part) for part in a.parts}),indent=2)+'\n')
    print(len(rows),'full local replay matched',flush=True)


if __name__=='__main__':main()
