"""Hostile checks for the isolated finite-sector receipt/merge interface."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(HERE))
from verify import verify,sha
from prepare import prepare

def write(path,value):
    path.write_text(json.dumps(value,sort_keys=True)+'\n');return path

def main():
    source=D2/'results/unit-high28-v1';domain=D2/'baseline/tasks27-28.json'
    identity=json.loads((source/'identity.json').read_bytes());receipt=json.loads((source/'unit-high-task-001101.json').read_bytes())
    output=D2/'verification/unit_high';output.mkdir(exist_ok=True)
    results=[]
    with tempfile.TemporaryDirectory(prefix='hostile-',dir=output) as temp:
        root=Path(temp)
        def case(name,alter_identity=None,alter_receipt=None,alter_domain=None,wrong_pin=False):
            folder=root/name;folder.mkdir();i=copy.deepcopy(identity);r=copy.deepcopy(receipt);d=json.loads(domain.read_bytes())
            if alter_identity:alter_identity(i)
            if alter_receipt:alter_receipt(r)
            if alter_domain:alter_domain(d)
            ip=write(folder/'identity.json',i);rp=write(folder/'receipt.json',r);dp=write(folder/'domain.json',d) if alter_domain else domain
            if alter_identity:
                r['identity_sha256']=sha(ip);r['inputs']['execution']['identity_sha256']=sha(ip);write(rp,r)
            try:verify(ip,rp,dp,'0'*64 if wrong_pin else sha(ip))
            except (AssertionError,ValueError,KeyError,IndexError):results.append(dict(case=name,status='rejected'));return
            raise AssertionError('Invalid evidence accepted: '+name)
        case('wrong_trusted_pin',wrong_pin=True)
        case('scope_30',alter_identity=lambda x:x.update(maximum_input_length=30))
        case('domain_30',alter_domain=lambda x:x.update(maximum_length=30))
        case('missing_class',alter_identity=lambda x:x['classes'].pop(next(iter(x['classes']))))
        case('missing_candidate',alter_receipt=lambda x:x['candidates'].pop())
        case('changed_basis',alter_receipt=lambda x:x['basis_witnesses']['0'].__setitem__(0,0))
        case('changed_width',alter_receipt=lambda x:x['candidates'][0].update(w=13))
        case('changed_physical_rank',alter_receipt=lambda x:x['candidates'][0].update(k=12))
        case('changed_census',alter_receipt=lambda x:x['census'].update(weighted_nonzero=x['census']['weighted_nonzero']+1))
        case('changed_output_id',alter_receipt=lambda x:x['candidates'][0].update(output_id='GQ13_fake'))
        case('invented_alias',alter_identity=lambda x:next(iter(x['classes'].values()))['legacy_aliases'].update(fake=dict(words=[1],witnesses=[0])))
        # Revisions retain all primary identifiers and are explicitly parent-bound.
        revised=root/'revision';prepare(revised,source/'identity.json')
        certificate=verify(revised/'identity.json',revised/'unit-high-task-001101.json',domain,sha(revised/'identity.json'),source/'identity.json')
        revision=json.loads((revised/'identity.json').read_bytes())
        assert all(revision['classes'][key]['output_id']==value['output_id'] for key,value in identity['classes'].items())
        results.append(dict(case='parent_bound_revision',status='PASS',classes=certificate['intrinsic13_classes']))
        try:verify(revised/'identity.json',revised/'unit-high-task-001101.json',domain,sha(revised/'identity.json'))
        except AssertionError:results.append(dict(case='missing_parent_pin',status='rejected'))
        else:raise AssertionError('Unpinned revision accepted')
        # Base merger's discovery never reads the scoped filename.
        sys.path.insert(0,str(HERE.parent))
        spec=importlib.util.spec_from_file_location('unit_high_test_base_merge',HERE.parent/'merge.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        _,found,_=module.read_tasks(domain,[source]);assert not found
        results.append(dict(case='ordinary_discovery_ignores_scoped_receipt',status='PASS'))
        duplicate=root/'duplicate';duplicate.mkdir();write(duplicate/'task-001101-orbits.json',receipt)
        args=[sys.executable,'-B',str(HERE/'merge.py'),'--identity',str(source/'identity.json'),'--identity-sha256',sha(source/'identity.json'),
              '--unit-receipt',str(source/'unit-high-task-001101.json'),'--',str(domain),str(duplicate),'--output',str(root/'forbidden.json')]
        result=subprocess.run(args,capture_output=True,text=True)
        assert result.returncode and 'Duplicate unit28/k13 ordinary receipt' in result.stderr and not (root/'forbidden.json').exists()
        results.append(dict(case='ordinary_duplicate_unit_rejected',status='PASS'))
        smoke=json.loads((source/'frontier-unit-only.json').read_bytes())
        assert smoke['schema']=='d2-scoped-output-task-frontier-v1' and not smoke['complete']
        assert sum(x['counted_tasks'] for x in smoke['coverage'].values())==1
        results.append(dict(case='scope_and_incomplete_coverage_preserved',status='PASS'))
    artifact=dict(status='PASS',tests=results,sources={p.name:sha(p) for p in [HERE/'prepare.py',HERE/'verify.py',HERE/'merge.py',Path(__file__)]},
        identity_sha256=sha(source/'identity.json'),receipt_sha256=sha(source/'unit-high-task-001101.json'))
    write(output/'hostile-audit.json',artifact);print(json.dumps(dict(status='PASS',tests=len(results))))

if __name__=='__main__':main()
