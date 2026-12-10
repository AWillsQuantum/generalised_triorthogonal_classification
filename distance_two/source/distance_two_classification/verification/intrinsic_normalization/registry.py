"""Test a complete historical output-ID translation with independently replayed bases."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

from test_normalize import HERE, combine, extend, intrinsic, pack


def abstract_image(q, words, basis):
    """Pull the symmetric tensor back along a basis, starting from its coefficients."""
    bits=[(w>>j)&1 for w in words for j in range(64)]
    entries={}
    offset=0
    for c in range(q):
        entries[c,c,c]=bits[offset];offset+=1
        for a in range(c):
            entries[a,a,c]=entries[a,c,c]=bits[offset];offset+=1
        for a in range(c):
            for b in range(a+1,c):
                entries[a,b,c]=bits[offset];offset+=1
    product=[[sum(entries[tuple(sorted((a,b,c)))]<<c for c in range(q)) for b in range(q)] for a in range(q)]
    coordinates=[[j for j in range(q) if mask>>j&1] for mask in basis]
    pairs=[]
    for i,x in enumerate(coordinates):
        covectors=[]
        for y in coordinates[:i+1]:
            val=0
            for a in x:
                for b in y:val^=product[a][b]
            covectors.append(val)
        pairs.append(covectors)
    terms=[]
    for c,w in enumerate(basis):
        terms.append((pairs[c][c]&w).bit_count()&1)
        terms.extend((pairs[a][a]&w).bit_count()&1 for a in range(c))
        terms.extend((pairs[b][a]&w).bit_count()&1 for a in range(c) for b in range(a+1,c))
    return [sum(x<<j for j,x in enumerate(terms[start:start+64])) for start in range(0,len(terms),64)]


def check_basis(q, basis):
    pivots={}
    assert len(basis)==q and all(0<w<1<<q and extend(pivots,w) for w in basis)


def native(batch):
    data=''.join(' '.join(map(str,[q,*words]))+'\n' for q,words in batch)
    answer=subprocess.run([str(HERE/'normalize')],input=data,capture_output=True,text=True,check=True,timeout=600)
    result=[json.loads(line) for line in answer.stdout.splitlines()]
    assert len(result)==len(batch)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('frontier',type=Path)
    p.add_argument('output',type=Path);p.add_argument('--workers',type=int,default=2);a=p.parse_args()
    data=json.loads(a.frontier.read_bytes())
    assert data['schema']=='d2-certified-frontier-view-v1' and data['complete_within_scope'] and data['exact_distance']==2
    cert_path=a.frontier.with_name(f'through{data["maximum_length"]}-certification.json')
    cert=json.loads(cert_path.read_bytes())
    assert cert['complete_within_scope'] and cert['protocols']==len(data['protocols']) and cert['evidence']['results/'+a.frontier.name]==hashlib.sha256(a.frontier.read_bytes()).hexdigest()
    rows={}
    for row in data['protocols']:
        name=row['output_id'];d=row['intrinsic_k']
        prefix='Q' if row['canonicalization']=='lexicographic' else 'GQ'
        assert name==prefix+str(d)+'_'+''.join(f'{word:016x}' for word in row['output_words'])
        rows.setdefault(name,row)
    assert len(rows)==cert['intrinsic_output_classes']
    names=sorted(rows)
    def resolve(chunk):
        inputs=[];systems=[]
        for name in chunk:
            row=rows[name]
            bits=[int(w[::-1],2) for w in row['generator_matrix_rows'][:row['k']]]
            assert row.get('logical_rows',bits)==bits
            physical=intrinsic(dict(row,logical_rows=bits));q=len(physical)
            systems.append(physical)
            inputs.extend([(q,row['output_words']),(q,pack(physical))])
        outputs=native(inputs);answers={}
        for i,name in enumerate(chunk):
            row=rows[name];q=row['intrinsic_k'];left,right=outputs[2*i:2*i+2]
            assert left['bounded']==right['bounded'] and left['primal_points']==right['primal_points'] and left['refinements']==right['refinements']
            if left['bounded']:
                for answer in [left,right]:check_basis(q,answer['basis'])
                assert left['words']==right['words']==abstract_image(q,row['output_words'],left['basis'])
                assert right['words']==pack([combine(systems[i],w) for w in right['basis']])
                answers[name]=dict(branch='bounded',words=left['words'],q=q,legacy_basis=left['basis'],
                                   physical_complement_basis=right['basis'],primal_points=left['primal_points'])
            else:
                answers[name]=dict(branch='canonical legacy fallback',words=row['output_words'],q=q)
        return answers
    result={}
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for chunk in pool.map(resolve,[names[i:i+12] for i in range(0,len(names),12)]):result.update(chunk)
    inverse={}
    for key,out in result.items():
        ident=(out['q'],tuple(out['words']))
        if ident in inverse:raise ValueError(f'Historical classes merged: {key} and {inverse[ident]}')
        inverse[ident]=key
    assert len(result)==len(rows)
    body=dict(status='PASS',scope='Every historical intrinsic class in the supplied complete Pareto frontier',
              old_class_count=len(result),bounded=sum(v['branch']=='bounded' for v in result.values()),source_frontier=str(a.frontier),
              source_sha256=hashlib.sha256(a.frontier.read_bytes()).hexdigest(),worker_sha256=hashlib.sha256((HERE/'normalize').read_bytes()).hexdigest(),
              verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),classes=result)
    if a.output.exists():raise ValueError('Existing registry')
    a.output.write_text(json.dumps(body,separators=(',',':'))+'\n')
    print(len(result),'distinct historical classes;',body['bounded'],'with two independently replayed spanning-graph bases')
if __name__=='__main__':main()
