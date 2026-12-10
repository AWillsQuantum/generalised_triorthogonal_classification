"""Compare checked/unmodified existing fixtures and force a guard rejection."""
import hashlib
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    checked=HERE/'checked-build/benchmark-q14-checked'
    forced=HERE/'forced-overflow-build/benchmark-q14-checked'
    original=HERE.parent/'benchmark-line-graph'
    comparisons=[]
    for q,option in [(3,'--smoke-q3'),(6,'--smoke'),(8,'--smoke-q8'),(9,'--smoke-q9')]:
        before=subprocess.run([str(original),str(q),'blocks'],capture_output=True,text=True,check=True)
        after=subprocess.run([str(checked),option],capture_output=True,text=True,check=True)
        a,b=json.loads(before.stdout),json.loads(after.stdout)
        assert a['status']==b['status']=='PASS'
        assert all(a[field]==b[field] for field in ('q','vertices','edges','key'))
        comparisons.append(dict(q=q,canonical_key=b['key'],vertices=b['vertices'],edges=b['edges'],
                                max_certificate_words=b['max_certificate_words'],
                                unmodified_result=a,checked_result=b))
    failure=subprocess.run([str(forced),'--smoke'],capture_output=True,text=True)
    assert failure.returncode==1 and not failure.stdout
    assert 'D2 checked Bliss certificate limit exceeded' in failure.stderr
    no_permission=subprocess.run([str(checked)],capture_output=True,text=True)
    assert no_permission.returncode==1 and not no_permission.stdout
    result=dict(schema='d2-checked-bliss-regression-v1',status='PASS',q14_graph_executed=False,
                comparisons=comparisons,
                forced_limit=32,forced_rejection_exit_code=failure.returncode,
                forced_rejection_stderr=failure.stderr.strip(),
                explicit_high_memory_flag_required=True,
                source_sha256=sha(Path(__file__)),
                binaries={str(p):sha(p) for p in (original,checked,forced)},
                builds={str(p):sha(p) for p in [HERE/'checked-build/build.json',HERE/'forced-overflow-build/build.json']})
    (HERE/'checked-regression.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status='PASS',unchanged_fixtures=len(comparisons),
                          maximum_measured_certificate_words=max(r['max_certificate_words'] for r in comparisons),
                          forced_overflow_rejected=True,q14_executed=False)))


if __name__=='__main__':main()
