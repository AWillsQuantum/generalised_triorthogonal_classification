"""Freeze and independently audit published indexed n32/33 staged receipts.

No legacy JSON domain is materialized. Task lookup uses the externally pinned
SQLite index and every task must occur in the independently audited selection.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1];ROOT=D2.parent
sys.path.insert(0,str(D2/'baseline/indexed_domain'))
from domain import Domain
sys.path.insert(0,str(ROOT/'code/code'));sys.path.insert(0,str(ROOT/'research/verification'))
from protocol_checks import check_matrix,exact_distance_and_coefficient
from width import schedule
sys.path.insert(0,str(D2/'cluster'))
from submit_recorded import TARGETS

SELECTION_PIN='25e3eb88a34836b86822fe5fc8bd992c8b19c5af099babb04072ea44be07def3'

def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):return json.loads(Path(path).read_bytes())
def value_hash(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def source(name):
    if name in ('pipeline.py','candidate.py','raw_stage.py','process_control.py'):return D2/'baseline/staged_production'/name
    if name=='baseline/run.py':return D2/name
    if name in ('research/verification/width.py','code/code/protocol_checks.py'):return ROOT/name
    raise ValueError('Unreviewed scientific source identity: '+name)
def relative(name,prefix=None):
    p=Path(name)
    if p.is_absolute() or '..' in p.parts or (prefix and p.parts[0]!=prefix):raise ValueError('Unsafe cache path')
    return p
def sources_match(actual,wanted):
    if set(actual)!=set(wanted):raise ValueError('Incomplete or unknown source closure')
    for name,digest in actual.items():
        if sha(source(name))!=digest:raise ValueError('Changed frozen scientific source: '+name)

def builds():
    registry={};evidence={}
    for platform,raw,tensor,parent in [
        ('local',D2/'baseline/length32_33/build-local/raw-worker-length33',D2/'baseline/length30_31/build-local/tensor-worker-length31',D2/'baseline/length30_31/build-local/raw-worker-length31'),
        ('engaging',HERE/'builds/engaging/raw-worker-length33',D2/'baseline/length30_31/build-engaging/tensor-worker-length31',D2/'baseline/length30_31/build-engaging/raw-worker-length31')]:
        record={}
        for role,binary in [('raw',raw),('tensor',tensor),('parent_raw',parent)]:
            manifest=binary.with_suffix('.build.json');data=read(manifest)
            assert sha(binary)==data['binary_sha256']
            record[role]=dict(binary_sha256=sha(binary),build_sha256=sha(manifest),binary=str(binary.relative_to(D2)),build=str(manifest.relative_to(D2)))
            if role!='raw':
                for name,digest in data['inputs']['sources'].items():assert sha(ROOT/name)==digest
            else:
                assert data['inputs']['builder_sha256']==sha(D2/'baseline/length32_33/build_raw.py')
                assert data['inputs']['derivative_source_sha256']==sha(binary.with_suffix('.cpp'))
                assert data['inputs']['parent_receipt_sha256']==sha(parent.with_suffix('.build.json'))
                assert data['inputs']['parent_binary_sha256']==sha(parent)
                assert data['inputs']['parent_sources_sha256']==read(parent.with_suffix('.build.json'))['inputs']['production_manifest_sha256']
        key=(record['raw']['binary_sha256'],record['tensor']['binary_sha256']);assert key not in registry
        registry[key]=platform;evidence[platform]=record
    return registry,evidence

def fetch(folder,names,site):
    missing=sorted(name for name in names if not (folder/name).exists())
    if not missing:return
    if site is None:raise ValueError(f'Missing {len(missing)} referenced caches in {folder}')
    config=read(D2/'cluster/config.json')['clusters'][site];sock,host=TARGETS[site]
    assert folder.resolve().parent==D2/'results'/site
    transport=['ssh','-S',str(Path.home()/'.ssh'/sock),'-o','BatchMode=yes','-o','ProxyCommand=false']
    subprocess.run(['rsync','-az','--files-from=-','-e',shlex.join(transport),host+':'+config['scratch']+'/results/'+folder.name+'/',str(folder)+'/'],input='\n'.join(missing)+'\n',text=True,check=True)
    assert all((folder/name).exists() for name in names)

def freeze(folder,destination,site):
    destination.mkdir();paths=sorted(folder.glob('task-*-orbits.json'));assert paths
    needed=set();inventory=[]
    for path in paths:
        data=read(path);assert data['schema']=='d2-logical-task-result-v1';task=data['inputs']['task'];index=task['index']
        assert path.name==f'task-{index:06d}-orbits.json'
        copy=destination/path.name;shutil.copyfile(path,copy)
        evidence=data['staged_evidence'];r=relative(evidence['raw_level_receipt'],'raw-cache');needed.add(str(r));needed.add(str(r.with_name(r.name.replace('.receipt.json','.jsonl'))))
        for bound in evidence['candidate_caches']:
            for operation in ('canonical','width'):needed.add(str(relative(bound[operation+'_path'],'candidate-cache')))
        inventory.append(dict(index=index,n=task['n'],path=path.name,sha256=sha(copy)))
    fetch(folder,needed,site)
    for name in list(needed):
        if name.endswith('.receipt.json') and name.startswith('raw-cache/'):
            receipt=read(folder/name);execution=relative(receipt['completed_execution']);assert len(execution.parts)==1
            needed.add(str(Path(name).parent/execution))
    fetch(folder,needed,site)
    # Only referenced evidence is copied, preserving completed bytes even if a
    # still-active prefix execution updates its operational status later.
    files={}
    for name in sorted(needed):
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(folder/name,target);files[name]=sha(target)
    selected=dict(receipts=inventory,evidence=files,source_folder=str(folder.resolve()))
    (destination/'selection.json').write_text(json.dumps(selected,indent=2)+'\n');return selected

def audit_task(path,folder,task,domain_hash,registry):
    actual=read(path);inputs=actual['inputs'];index=task['index'];assert actual['schema']=='d2-logical-task-result-v1'
    assert inputs['task']==task and inputs['domain_sha256']==domain_hash and inputs['mode']=='orbits'
    execution=inputs['execution'];assert execution['kind']=='independent-raw-tensor-width-stages'
    pair=(inputs['worker_sha256'],execution['tensor_worker_sha256']);assert pair in registry,'Unregistered compiled platform/binary pair'
    sources_match(inputs['source_sha256'],('pipeline.py','candidate.py','raw_stage.py','process_control.py'))
    census=actual['census'];assert census['kind']=='census' and census['mode']=='orbits'
    assert all(census[k]==task[k] for k in ('n','r','k'))
    assert 0<=census['weighted_nonzero']<=census['weighted_projective']<=census['weighted_subspaces']
    assert 0<=census['nonzero_representatives']<=census['projective_representatives']<=census['representatives']
    candidates=actual['candidates'];assert len(candidates)==census['nonzero_representatives'] and sum(c['orbit_size'] for c in candidates)==census['weighted_nonzero']
    staged=actual['staged_evidence'];rp=folder/relative(staged['raw_level_receipt'],'raw-cache');assert sha(rp)==staged['raw_level_receipt_sha256']
    raw_receipt=read(rp);assert raw_receipt['schema']=='d2-staged-raw-level-receipt-v1'
    expected=dict(schema='d2-staged-raw-level-input-v1',domain_sha256=domain_hash,worker_sha256=pair[0],**{k:task[k] for k in ('check_space_id','n','r','k','check_rows')})
    assert raw_receipt['inputs']==expected and raw_receipt['adapter_sha256']==inputs['source_sha256']['raw_stage.py']
    rawpath=rp.with_name(rp.name.replace('.receipt.json','.jsonl'));assert sha(rawpath)==raw_receipt['stdout_sha256']==actual['worker_stdout_sha256']==execution['raw_level_stdout_sha256']
    rawrecords=[json.loads(line) for line in rawpath.open()];assert rawrecords.pop()==raw_receipt['census']==census
    runpath=rp.parent/relative(raw_receipt['completed_execution']);run=read(runpath)
    assert run['schema']=='d2-staged-raw-execution-v1' and run['worker_sha256']==pair[0] and run['domain_sha256']==domain_hash
    assert run['check_space_id']==task['check_space_id'] and run['adapter_sha256']==raw_receipt['adapter_sha256']
    assert run['completed_dimensions']==list(range(1,max(run['completed_dimensions'])+1)) and task['k'] in run['completed_dimensions']
    assert run['command'][1:]==list(map(str,[task['n'],run['maximum_logical_dimension'],*task['check_rows']]))
    assert Path(run['command'][0]).name=='raw-worker-length33' and task['k']<=run['maximum_logical_dimension']<=14
    assert len(rawrecords)==len(candidates)==len(staged['candidate_caches'])
    histogram=Counter()
    for position,(candidate,raw,bound) in enumerate(zip(candidates,rawrecords,staged['candidate_caches'],strict=True)):
        assert bound['candidate_index']==position and candidate['kind']=='candidate' and raw['kind']=='raw_candidate'
        assert all(candidate[k]==v for k,v in raw.items() if k!='kind')
        assert all(raw[k]==task[k] for k in ('n','r','k','check_rows')) and raw['orbit_size']>0
        matrix=candidate['generator_matrix_rows'];assert [int(row[::-1],2) for row in matrix]==raw['logical_rows']+raw['check_rows']
        assert candidate['N']==task['k']+task['r']
        _,columns=check_matrix(matrix,task['k']);distance,coefficient=exact_distance_and_coefficient(columns,task['k'])
        assert distance==candidate['d_Z']==2 and coefficient==candidate['error_coefficient']
        rebuilt=schedule(matrix,task['k'],candidate['schedule']['order_1based']);assert rebuilt==candidate['schedule'] and rebuilt['width']==candidate['w']
        q=candidate['intrinsic_k'];assert 1<=q<=13,'Intrinsic14 canonicalization is not admitted by this auditor'
        scheme='lexicographic' if q<=6 else 'pairing-product-graph-v1' if q<=11 else 'line-product-graph-v2'
        assert candidate['canonicalization']==scheme
        words=candidate['output_words'];bits=q+q*(q-1)//2+q*(q-1)*(q-2)//6
        assert len(words)==(bits+63)//64 and any(words) and all(isinstance(w,int) and 0<=w<1<<64 for w in words)
        assert words[-1]<1<<(bits%64 or 64)
        assert candidate['output_id']==('Q' if q<=6 else 'GQ')+str(q)+'_'+''.join(f'{w:016x}' for w in words)
        for operation in ('canonical','width'):
            cachepath=folder/relative(bound[operation+'_path'],'candidate-cache');assert sha(cachepath)==bound[operation+'_sha256']
            cache=read(cachepath);assert cache['schema']==f'd2-staged-{operation}-result-v1' and cache['result_sha256']==value_hash(cache['result'])
            result_fields=('intrinsic_k','canonicalization','output_words') if operation=='canonical' else ('N','w','generator_matrix_rows','schedule')
            assert set(cache['result'])==set(result_fields) and all(candidate[k]==v for k,v in cache['result'].items())
            identity=cache['inputs'];expected_identity=dict(schema='d2-staged-candidate-input-v1',operation=operation,raw_record_sha256=value_hash(raw),
                full_matrix_sha256=value_hash({k:raw[k] for k in ('n','k','r','logical_rows','check_rows')}),raw_level_stdout_sha256=raw_receipt['stdout_sha256'],
                raw_worker_sha256=pair[0],domain_sha256=domain_hash)
            if operation=='canonical':expected_identity['tensor_worker_sha256']=pair[1]
            assert {k:v for k,v in identity.items() if k!='source_sha256'}==expected_identity
            source_names=['candidate.py','raw_stage.py','process_control.py']
            if operation=='width':source_names+=['baseline/run.py','research/verification/width.py','code/code/protocol_checks.py']
            sources_match(identity['source_sha256'],source_names)
        histogram[q]+=1
    science=value_hash(dict(census=census,candidates=candidates))
    return dict(index=index,n=task['n'],candidates=len(candidates),intrinsic_histogram=dict(histogram),platform=registry[pair],science_sha256=science,receipt_sha256=sha(path))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folders',nargs='+',type=Path);p.add_argument('--snapshot',type=Path,required=True)
    p.add_argument('--selection-audit-sha256',required=True);p.add_argument('--site',choices=TARGETS);p.add_argument('--compare-audit',type=Path)
    a=p.parse_args();assert __debug__ and not a.snapshot.exists()
    trusted=HERE/'selected32-33-audit.json';assert a.selection_audit_sha256==SELECTION_PIN==sha(trusted)
    selected_audit=read(trusted);assert selected_audit['status']=='PASS' and selected_audit['source_sha256']==sha(HERE/'selected_audit.py')
    registry,build_evidence=builds();a.snapshot.mkdir(parents=True);domains={};wanted={};sources={};results=[];unique={}
    try:
        for item in selected_audit['lengths']:
            n=item['n'];selected=D2/f'data/selected{n}-complete';assert sha(selected/'publication.json')==item['selection_publication_sha256']
            assert sha(selected/'groups.jsonl')==item['selection_groups_sha256']
            domains[n]=Domain(D2/f'data/tasks{n}-indexed',expected_index_manifest_sha256=item['index_manifest_sha256'])
            wanted[n]={packet['task']['index'] for line in (selected/'groups.jsonl').open() for packet in json.loads(line)['task_packets']}
            assert len(wanted[n])==item['retained_tasks']
            sources[str(n)]=dict(index_manifest_sha256=domains[n].index_sha256,domain_sha256=domains[n].domain_sha256,retained_selected_tasks=len(wanted[n]))
        for number,folder in enumerate(a.folders):
            destination=a.snapshot/f'{number:02}-{folder.name}';selection=freeze(folder.resolve(),destination,a.site)
            for record in selection['receipts']:
                n,index=record['n'],record['index'];assert n in (32,33) and index in wanted[n]
                task=domains[n].lookup(index);assert task['supported'] and task['r']>=2
                result=audit_task(destination/record['path'],destination,task,domains[n].domain_sha256,registry)
                key=(n,index)
                if key in unique:assert unique[key]['science_sha256']==result['science_sha256'],'Replicas disagree scientifically'
                else:unique[key]=result
                results.append(dict(result,folder=destination.name))
            print(json.dumps(dict(folder=folder.name,receipts=len(selection['receipts']))),flush=True)
        comparison=None
        if a.compare_audit:
            old=read(a.compare_audit);assert old['status']=='PASS'
            old_indices=set(map(int,old['receipts']));actual_indices={i for n,i in unique if n==33}
            assert actual_indices==old_indices and sum(v['candidates'] for (n,_),v in unique.items() if n==33)==old['candidates']
            for (n,i),value in unique.items():assert n==33 and value['receipt_sha256']==old['receipts'][str(i)]['sha256']
            comparison=dict(path=str(a.compare_audit),sha256=sha(a.compare_audit),exact_task_receipt_and_candidate_count_equality=True)
        counts=Counter();histogram=Counter()
        for (n,i),result in unique.items():counts[n]+=1;histogram.update({int(k):v for k,v in result['intrinsic_histogram'].items()})
        report=dict(schema='d2-indexed-published-physical-cache-audit-v1',status='PASS',selection_audit_sha256=sha(trusted),
            domains=sources,unique_tasks=len(unique),task_receipts=len(results),duplicate_receipts=len(results)-len(unique),
            unique_candidates=sum(v['candidates'] for v in unique.values()),tasks_by_length=dict(counts),candidates_by_intrinsic_dimension=dict(histogram),
            complete_cache_chains=True,physical_distance_and_schedules_checked=True,optimal_width_independently_reproved=False,
            whole_domain_complete=False,admitted_intrinsic_dimensions=list(range(1,14)),platform_builds=build_evidence,comparison=comparison,
            sources={str(x.relative_to(D2)):sha(x) for x in [Path(__file__),D2/'baseline/indexed_domain/domain.py',D2/'baseline/indexed_domain/json_stream.py',D2/'analysis/audit_staged_receipts.py']},
            receipts=results)
        (a.snapshot/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('platform_builds','receipts','sources','domains')}))
    finally:
        for domain in domains.values():domain.close()

if __name__=='__main__':main()
