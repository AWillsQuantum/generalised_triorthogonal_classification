"""Compare every hyperplane with the new automorphism-orbit descent on small n."""
import json
import subprocess
import time

from audit_actual import D2,ENV,HERE,full_keys,rank,read,sha
from audit import isotropic


def combine(coefficients,rows):
    word=0
    for i,v in enumerate(rows):
        if coefficients>>i&1:word^=v
    return word


def main():
    started=time.monotonic();catalogues=read(D2/'results/saturated-n28/small-catalogues.json')['classes']
    worker=D2/'baseline/selfdual_descent/build/worker';reports=[]
    for n in (8,10,12,14,16):
        h=(1<<n)-1;parents=[];k=n//2-1
        for full in catalogues[str(n)]:
            basis=[h];logical=[]
            for row in full:
                if rank(basis+[row])>len(basis):logical.append(row);basis.append(row)
            assert len(logical)==k;parents.append(logical)
        exhaustive=[]
        for logical in parents:
            for f in range(1,1<<k):
                p=(f&-f).bit_length()-1
                coefficients=[(1<<i)|(((f>>i)&1)<<p) for i in range(k) if i!=p]
                child=[combine(v,logical) for v in coefficients]
                assert rank([h]+child)==k
                exhaustive.append((n,[h],child))
        payload=''.join(' '.join(map(str,rows))+'\n' for rows in parents)
        proc=subprocess.run([str(worker),'down',str(n),str(k),str(h)],input=payload,text=True,capture_output=True,check=True,env=ENV)
        actual=[json.loads(line) for line in proc.stdout.splitlines()];footer=actual.pop()
        assert footer['inputs']==len(parents) and footer['distinct']==len(actual)
        reference=full_keys(exhaustive,HERE/f'all-hyperplanes-n{n}.json')
        observed=full_keys([(n,[h],row['logical_rows']) for row in actual],HERE/f'down-hyperplanes-n{n}.json')
        expected={tuple(row['key_words']):row['automorphism_group_order'] for row in reference}
        found={tuple(row['key_words']):row['automorphism_group_order'] for row in observed}
        assert len(found)==len(actual) and found==expected
        assert all(key['automorphism_group_order']==row['automorphism_order'] for key,row in zip(observed,actual,strict=True))
        assert sum(row['orbit_size'] for row in actual)==isotropic(n//2-1,k-1)
        reports.append(dict(n=n,parent_orbits=len(parents),all_parent_hyperplanes=len(exhaustive),
                            child_orbits=len(actual),full_mass=sum(row['orbit_size'] for row in actual)))
    output=dict(status='PASS',source_sha256=sha(HERE/'audit_down_small.py'),
                native_worker_sha256=sha(worker),cases=reports,elapsed_seconds=time.monotonic()-started)
    target=HERE/'down-small-audit.json';assert not target.exists();target.write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps(output))


if __name__=='__main__':main()
