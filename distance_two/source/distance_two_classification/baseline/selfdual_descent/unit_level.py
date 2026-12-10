"""Produce a mass-certified complete unit-check orbit level, starting at the self-dual codes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from math import factorial, prod
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def packed(value):
    return (json.dumps(value, separators=(',', ':'))+'\n').encode()


def publish(path, data):
    if path.exists():
        if path.read_bytes()!=data:
            raise ValueError('Existing artifact differs: '+str(path))
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        temp=Path(f.name)
    temp.replace(path)


def insert(pivots, value):
    while value:
        bit=value.bit_length()-1
        if bit not in pivots:
            pivots[bit]=value
            return True
        value^=pivots[bit]
    return False


def catalogue(path, n):
    source=re.sub(r'\s','',path.read_text())
    assignments=source.split('codes:=')
    assert assignments.pop(0)=='' and assignments
    # Magma assigns to the same variable twice in the distributed length-30
    # file. Match the final assignment and independently verify its full mass.
    text=assignments[-1]
    prefix='[PowerStructure(CodeLinFld)|'
    assert text.startswith(prefix) and text.endswith('];')
    codes=text[len(prefix):-2].split('>,LinearCode<')
    output=[]
    for index,code in enumerate(codes):
        if index==0:code=code.removeprefix('LinearCode<')
        if index==len(codes)-1:code=code.removesuffix('>')
        field=f'GF(2),{n}|'
        assert code.startswith(field)
        encoded=code[len(field):]
        raw=re.findall(r'\[GF\(2\)\|([01](?:,[01])*)\]',encoded)
        assert ','.join('[GF(2)|'+row+']' for row in raw)==encoded
        rows=[]
        for row in raw:
            bits=row.split(',');assert len(bits)==n
            rows.append(sum(int(b)<<i for i,b in enumerate(bits)))
        assert len(rows)==n//2
        pivots={}
        assert all(insert(pivots,w) for w in rows)
        assert all((a&b).bit_count()%2==0 for a in rows for b in rows)
        assert not insert(pivots,(1<<n)-1)
        pivots={};insert(pivots,(1<<n)-1)
        logical=[w for w in rows if insert(pivots,w)]
        assert len(logical)==n//2-1
        output.append(logical)
    return output, len(assignments)


def full_mass(n,k):
    # Even-weight space / unit is nondegenerate symplectic of dimension n-2.
    factors=prod((1<<(n-2-j))-(1<<j) for j in range(k))
    bases=prod((1<<k)-(1<<j) for j in range(k))
    assert factors%bases==0
    return factors//bases


def materialize(rows,n):
    h=(1<<n)-1
    pivots={};insert(pivots,h)
    for x in rows:
        if x>>n or x.bit_count()%2 or not insert(pivots,x):
            raise ValueError('Invalid isotropic basis modulo the unit')
    if any((a&b).bit_count()%2 for a in rows for b in rows):
        raise ValueError('Nonisotropic logical rows')
    columns={sum(((x>>j)&1)<<i for i,x in enumerate(rows)) for j in range(n)}
    if len(columns)!=n:
        return False,0
    # Rank of U -> symmetric bilinear forms: kernel is the cubic radical.
    pairs=[a&b for i,a in enumerate(rows) for b in rows[i:]]
    pivots={}
    for x in rows:
        insert(pivots,sum((((x&p).bit_count()&1)<<i) for i,p in enumerate(pairs)))
    return True,len(pivots)


def parent_rows(args,n,k):
    if args.catalogue:
        assert k==n//2-1
        rows,count=catalogue(args.catalogue,n)
        return rows,dict(catalogue_sha256=sha(args.catalogue),assignments=count,selected_assignment=count)
    data=args.parent
    proof_path=data.with_suffix('.proof.json')
    proof=json.loads(proof_path.read_bytes())
    assert proof['n']==n and proof['k']==k+1 and proof['mass']==full_mass(n,k+1)
    assert proof['ledger_sha256']==sha(data) and proof['check_rows']==[(1<<n)-1]
    keys=set();rows=[];weight=0
    for line in data.open():
        item=json.loads(line);key=tuple(item['key']);assert key not in keys;keys.add(key)
        assert len(item['logical_rows'])==k+1 and item['automorphism_order']*item['orbit_size']==factorial(n)
        rows.append(item['logical_rows']);weight+=item['orbit_size']
    assert len(rows)==proof['orbits'] and weight==proof['mass']
    return rows,dict(parent_ledger_sha256=sha(data),parent_proof_sha256=sha(proof_path))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('n',type=int);p.add_argument('k',type=int);p.add_argument('directory',type=Path)
    src=p.add_mutually_exclusive_group(required=True)
    src.add_argument('--catalogue',type=Path);src.add_argument('--parent',type=Path)
    p.add_argument('--worker',type=Path,required=True);p.add_argument('--chunk',type=int,default=8)
    p.add_argument('--workers',type=int,default=4);p.add_argument('--seconds',type=int,default=3600)
    args=p.parse_args();n,k=args.n,args.k
    if not __debug__ or n%2 or not 4<=n<=32 or not 1<=k<n//2 or min(args.chunk,args.workers,args.seconds)<1:
        raise ValueError('Unsupported parameters')
    rows,source=parent_rows(args,n,k)
    directory=args.directory;directory.mkdir(parents=True,exist_ok=True)
    parts=directory/f'q{k:02}-parts';parts.mkdir(exist_ok=True)
    native_hash=sha(args.worker);build_path=args.worker.with_suffix('.build.json')
    assert json.loads(build_path.read_bytes())['binary_sha256']==native_hash
    mode='seed' if args.catalogue else 'down'
    domain=dict(n=n,k=k,check_rows=[(1<<n)-1],mode=mode,source=source,worker_sha256=native_hash,
                build_sha256=sha(build_path),driver_sha256=sha(Path(__file__)))
    def run(start):
        batch=rows[start:start+args.chunk]
        payload=''.join(' '.join(map(str,row))+'\n' for row in batch).encode()
        dest=parts/f'{start:08d}-{len(batch):04d}.jsonl'
        receipt=dest.with_suffix('.receipt.json')
        inputs=dict(**domain,start=start,count=len(batch),input_sha256=hashlib.sha256(payload).hexdigest())
        if receipt.exists():
            stored=json.loads(receipt.read_bytes())
            assert stored['inputs']==inputs and stored['sha256']==sha(dest)
        else:
            data=subprocess.run([str(args.worker.resolve()),mode,str(n),str(k if mode=='seed' else k+1),
                                 str((1<<n)-1)],input=payload,capture_output=True,check=True,timeout=args.seconds).stdout
            footer=json.loads(data.splitlines()[-1])
            assert footer['kind']=='complete' and footer['inputs']==len(batch) and footer['support_order']==factorial(n)
            publish(dest,data);publish(receipt,packed(dict(inputs=inputs,sha256=sha(dest))))
        return dest,receipt
    distinct={};order=factorial(n);inventory={}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for dest,receipt in pool.map(run,range(0,len(rows),args.chunk)):
            inventory[dest.name]=dict(stdout_sha256=sha(dest),receipt_sha256=sha(receipt))
            batch=dest.read_bytes().splitlines();footer=json.loads(batch.pop());assert footer['distinct']==len(batch)
            for line in batch:
                node=json.loads(line);key=tuple(node['key'])
                assert node['automorphism_order']>0 and order==node['automorphism_order']*node['orbit_size']
                if key in distinct:
                    assert distinct[key]['orbit_size']==node['orbit_size']
                else:distinct[key]=node
    orbits=[distinct[key] for key in sorted(distinct)]
    weight=sum(x['orbit_size'] for x in orbits);assert weight==full_mass(n,k),(weight,full_mass(n,k))
    raw=[];projective=weighted_projective=weighted_nonzero=0
    for orbit in orbits:
        logical=orbit['logical_rows'];assert len(logical)==k
        is_projective,intrinsic=materialize(logical,n)
        if is_projective:
            projective+=1;weighted_projective+=orbit['orbit_size']
        if intrinsic:
            weighted_nonzero+=orbit['orbit_size']
            raw.append(dict(kind='raw_candidate',n=n,k=k,r=1,intrinsic_k=intrinsic,d_Z=2,error_coefficient=n*(n-1)//2,
                            orbit_size=orbit['orbit_size'],logical_rows=logical,check_rows=[(1<<n)-1]))
    census=dict(kind='census',mode='orbits',n=n,k=k,r=1,quotient_dimension=n-2,representatives=len(orbits),
                weighted_subspaces=weight,weighted_projective=weighted_projective,weighted_nonzero=weighted_nonzero,
                projective_representatives=projective,nonzero_representatives=len(raw))
    ledger=directory/f'q{k:02}-ledger.jsonl';raw_file=directory/f'q{k:02}-raw.jsonl'
    publish(ledger,b''.join(packed(x) for x in orbits));publish(raw_file,b''.join(packed(x) for x in [*raw,census]))
    proof=dict(**domain,schema='d2-unit-descent-complete-v1',orbits=len(orbits),mass=weight,census=census,
               ledger_sha256=sha(ledger),raw_sha256=sha(raw_file),part_inventory=inventory)
    publish(ledger.with_suffix('.proof.json'),packed(proof))
    print(json.dumps(census),flush=True)


if __name__=='__main__':
    main()
