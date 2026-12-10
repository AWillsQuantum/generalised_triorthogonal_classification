"""Resolve one complete raw task with compact resumable grouping evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from common import Ledger,archive,helpers,packed,save,sha,source_hashes,value_hash
HERE=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain',type=Path);p.add_argument('campaign',type=Path);p.add_argument('--task',type=int,required=True)
    p.add_argument('--raw-worker',type=Path,required=True);p.add_argument('--tensor',type=Path,required=True);p.add_argument('--group-worker',type=Path,required=True)
    p.add_argument('--helpers-root',type=Path,default=HERE.parents[1]/'verification/spanning_tensor')
    p.add_argument('--group-workers',type=int,default=1);p.add_argument('--tensor-workers',type=int,default=1)
    p.add_argument('--cap',type=int,default=256);p.add_argument('--group-chunk-size',type=int,default=96)
    p.add_argument('--operation-seconds',type=float,default=3600);p.add_argument('--seconds',type=float,default=14400)
    a=p.parse_args()
    if min(a.group_workers,a.tensor_workers,a.cap,a.group_chunk_size,a.operation_seconds,a.seconds)<=0 or a.cap>256:raise ValueError('Invalid bounds')
    m=helpers(a.helpers_root);control=m['process_control'];control.install_handlers();started=time.monotonic()
    def remaining():
        left=a.seconds-(time.monotonic()-started)
        if left<=0:raise TimeoutError('Level deadline exceeded')
        return min(left,a.operation_seconds)
    def alarm(signum,frame):os.kill(os.getpid(),signal.SIGTERM)
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,a.seconds)
    domain=json.loads(a.domain.read_text());domain_hash=sha(a.domain)
    if not 0<=a.task<len(domain['tasks']):raise ValueError('Unknown task')
    task=domain['tasks'][a.task];checks={c['id']:c for c in domain['check_spaces']}
    if task['index']!=a.task or not task['supported'] or any(task[k]!=checks[task['check_space_id']][k] for k in ('n','r','check_rows')):raise ValueError('Task/check-space mismatch')
    a.campaign=a.campaign.resolve();level=a.campaign/'raw-cache'/task['check_space_id']/f'q{task["k"]:02}.jsonl'
    receipt,records,census=m['prove_groups'].load_level(level);source=receipt['inputs']
    if source['domain_sha256']!=domain_hash or source['worker_sha256']!=sha(a.raw_worker) or any(task[k]!=source[k] for k in ('check_space_id','n','r','k','check_rows')):raise ValueError('Raw level has different inputs')
    output=a.campaign/f'task-{a.task:06d}-orbits.json'
    if output.exists():
        old=json.loads(output.read_text())
        if old['schema']!='d2-logical-task-result-v1' or old['inputs']['task']!=task or old['inputs']['domain_sha256']!=domain_hash or old['inputs']['worker_sha256']!=source['worker_sha256'] or old['worker_stdout_sha256']!=receipt['stdout_sha256'] or old['census']!=census or len(old['candidates'])!=len(records):raise ValueError('Existing receipt belongs to other raw data')
        for raw,candidate in zip(records,old['candidates'],strict=True):
            if any(candidate[k]!=v for k,v in raw.items() if k!='kind'):raise ValueError('Existing receipt changed a raw witness')
        if 'archive_path' in old.get('grouping_evidence',{}):
            from verify import verify
            verify(a.domain,a.campaign,a.task,a.helpers_root.resolve())
        elif 'staged_evidence' in old:
            import importlib
            pipeline=importlib.import_module('pipeline')
            if Path(pipeline.__file__).resolve()!=Path(a.helpers_root).resolve().parents[1]/'baseline/staged_production/pipeline.py':raise ValueError('Incorrect staged verifier module')
            if not pipeline.assemble(task,domain_hash,a.raw_worker,a.tensor,a.campaign):raise ValueError('Original complete receipt has missing candidate evidence')
        else:raise ValueError('Existing receipt needs an independently supported evidence verifier; preserve it outside this task selection')
        print(json.dumps(dict(task=a.task,state='preserved_existing',receipt_sha256=sha(output))));return 0
    binaries={}
    for name,path in [('group',a.group_worker),('tensor',a.tensor)]:
        build_path=path.with_suffix('.build.json');build=json.loads(build_path.read_text())
        if build['binary_sha256']!=sha(path):raise ValueError('Binary/build receipt mismatch')
        binaries[name]=dict(binary_sha256=sha(path),build_sha256=sha(build_path))
    identity=dict(schema='d2-compact-grouped-level-input-v1',task=task,domain_sha256=domain_hash,raw_receipt_sha256=sha(level.with_suffix('.receipt.json')),raw_inputs=source,raw_level_sha256=receipt['stdout_sha256'],binaries=binaries,cap=a.cap,scientific_sources=source_hashes(a.helpers_root),adapter_sources={f:sha(HERE/f) for f in ['level.py','common.py','verify.py']})
    state=a.campaign/'grouped-levels'/f'task-{a.task:06d}-{value_hash(identity)[:16]}';state.mkdir(parents=True,exist_ok=True)
    lock=(state/'lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:return 75
    db=Ledger(state/'state.sqlite',identity);save(state/'inputs.json',identity)
    def progress(phase,done,total):save(state/'progress.json',dict(task=a.task,phase=phase,done=done,total=total,elapsed_seconds=time.monotonic()-started))
    def native(command,data=None):
        proc=control.start(command,stdin=subprocess.PIPE if data is not None else None,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
        try:
            out,err=proc.communicate(input=data,timeout=remaining())
            if proc.returncode:raise RuntimeError(f'Native worker failed {proc.returncode}: {err[-4000:]}')
            return out
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=.2)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
            for sig in (signal.SIGTERM,signal.SIGKILL):
                try:os.killpg(proc.pid,sig)
                except ProcessLookupError:pass
                if sig==signal.SIGTERM:time.sleep(.02)
            control.finished(proc)
    def parallel(items,workers,fn,accept):
        pool=ThreadPoolExecutor(max_workers=workers);futures=[]
        try:
            futures=[pool.submit(fn,item) for item in items]
            for future in as_completed(futures):accept(future.result())
        except BaseException:
            for future in futures:future.cancel()
            pool.shutdown(wait=False,cancel_futures=True)
            raise
        else:pool.shutdown()
    group_results=db.read('group')
    for index,value in group_results.items():
        if not 0<=index<len(records) or value['raw_sha256']!=value_hash(records[index]):raise ValueError('Grouping checkpoint belongs to another candidate')
        m['prove_groups'].replay(records[index],value['result'])
    missing=[i for i in range(len(records)) if i not in group_results]
    chunks=[missing[i:i+a.group_chunk_size] for i in range(0,len(missing),a.group_chunk_size)]
    def group(indices):
        data=''.join(' '.join(map(str,records[i]['logical_rows']))+'\n' for i in indices)
        values=[json.loads(line) for line in native([str(a.group_worker.resolve()),str(a.cap)],data).splitlines()]
        if len(values)!=len(indices):raise ValueError('Grouping result count differs')
        answer=[]
        for i,result in zip(indices,values,strict=True):
            m['prove_groups'].replay(records[i],result);answer.append((i,dict(raw_sha256=value_hash(records[i]),result=result)))
        return answer
    def accept_group(items):
        db.put_many('group',items);group_results.update(items);progress('group',len(group_results),len(records))
    parallel(chunks,a.group_workers,group,accept_group)
    anchors={};witnesses=[];covered=0
    for i,raw in enumerate(records):
        result=group_results[i]['result'];q,words,basis=m['prove_groups'].replay(raw,result)
        anchor=anchors.setdefault((q,words),i);witnesses.append([anchor,basis]);covered+=result['grouped']
    proof=dict(schema='d2-explicit-tensor-grouping-v1',level_sha256=receipt['stdout_sha256'],receipt_sha256=sha(level.with_suffix('.receipt.json')),inputs=source,worker_sha256=binaries['group']['binary_sha256'],replayer_sha256=sha(Path(a.helpers_root)/'prove_groups.py'),cap=a.cap,records=len(records),graph_grouped=covered,anchors=[dict(index=i,intrinsic_k=q,words=words) for (q,words),i in anchors.items()],anchor_and_basis_in_physical_logicals=witnesses)
    proof_path=state/'groups.json';save(proof_path,proof)
    m['resolve_level'].load_proofs(level,proof_path)
    common=dict(tensor_worker_sha256=binaries['tensor']['binary_sha256'],tensor_build_sha256=binaries['tensor']['build_sha256'],level_sha256=receipt['stdout_sha256'],groups_sha256=sha(proof_path))
    resolved=db.read('anchor');anchor_indices=sorted(anchors.values())
    def anchor_inputs(i):return dict(common,index=i,logical_rows=records[i]['logical_rows'])
    for i,value in resolved.items():
        if i not in anchor_indices or value['inputs']!=anchor_inputs(i) or value['result_sha256']!=value_hash(value['result']):raise ValueError('Anchor checkpoint changed')
        m['resolve_level'].validate_canonical(value['result'],records[i]['intrinsic_k'])
    def resolve(i):
        raw=records[i];result=json.loads(native([str(a.tensor.resolve()),str(raw['k']),*map(str,raw['logical_rows'])]));m['resolve_level'].validate_canonical(result,raw['intrinsic_k'])
        return i,dict(inputs=anchor_inputs(i),result=result,result_sha256=value_hash(result))
    def accept_anchor(item):
        db.put_many('anchor',[item]);resolved[item[0]]=item[1];progress('anchor',len(resolved),len(anchors))
    parallel([i for i in anchor_indices if i not in resolved],a.tensor_workers,resolve,accept_anchor)
    widths=db.read('width');candidates=[];pending_widths=[];last_width_commit=time.monotonic()
    for i,(raw,(anchor,basis)) in enumerate(zip(records,witnesses,strict=True)):
        n,k=raw['n'],raw['k'];rows=[format(v,f'0{n}b')[::-1] for v in raw['logical_rows']+raw['check_rows']]
        _,columns=m['resolve_level'].check_matrix(rows,k);distance,coefficient=m['resolve_level'].exact_distance_and_coefficient(columns,k)
        if len(set(columns))!=n or distance!=raw['d_Z'] or distance!=2 or coefficient!=raw['error_coefficient']:raise ValueError('Invalid physical witness')
        expected=dict(raw_sha256=value_hash(raw),raw_level_sha256=receipt['stdout_sha256'],scientific_sources_sha256=value_hash(identity['scientific_sources']))
        if i in widths:
            cached=widths[i]
            if cached['inputs']!=expected or cached['result_sha256']!=value_hash(cached['result']):raise ValueError('Width checkpoint changed')
            w=cached['result']['w'];schedule=cached['result']['schedule']
            if m['schedule'](rows,k,schedule['order_1based'])!=schedule or schedule['width']!=w:raise ValueError('Invalid cached width schedule')
        else:
            signal.setitimer(signal.ITIMER_REAL,remaining())
            try:w,schedule=m['resolve_level'].solve_width(rows,k)
            finally:signal.setitimer(signal.ITIMER_REAL,max(.001,a.seconds-(time.monotonic()-started)))
            result=dict(w=w,schedule=schedule);cached=dict(inputs=expected,result=result,result_sha256=value_hash(result));pending_widths.append((i,cached));widths[i]=cached
            if len(pending_widths)>=32 or time.monotonic()-last_width_commit>=1:
                db.put_many('width',pending_widths);pending_widths=[];last_width_commit=time.monotonic()
        if raw['check_rows']==[(1<<n)-1] and w!=len(rows):raise ValueError('Unit-check final-cut width differs')
        value=resolved[anchor]['result'];prefix='Q' if value['canonicalization']=='lexicographic' else 'GQ';output_id=prefix+str(value['intrinsic_k'])+'_'+''.join(f'{word:016x}' for word in value['output_words'])
        candidates.append(dict(raw,kind='candidate',N=len(rows),w=w,schedule=schedule,generator_matrix_rows=rows,output_id=output_id,**value))
        if i%32==0:progress('width',i+1,len(records))
    if pending_widths:db.put_many('width',pending_widths)
    if sum(x['orbit_size'] for x in candidates)!=census['weighted_nonzero'] or len(candidates)!=census['nonzero_representatives']:raise ValueError('Final census mismatch')
    members={'grouping.json':proof_path.read_bytes(),'anchors.jsonl':b''.join(packed(dict(index=i,**resolved[i]))+b'\n' for i in anchor_indices),'widths.jsonl':b''.join(packed(dict(index=i,**widths[i]))+b'\n' for i in range(len(records))),'group-build.json':a.group_worker.with_suffix('.build.json').read_bytes(),'tensor-build.json':a.tensor.with_suffix('.build.json').read_bytes()}
    manifest=dict(schema='d2-compact-grouped-evidence-v1',inputs=identity,anchors=len(anchors),candidates=len(records),members={name:__import__('hashlib').sha256(data).hexdigest() for name,data in members.items()});members['manifest.json']=packed(manifest)+b'\n'
    archive_path=a.campaign/'grouped-evidence'/f'task-{a.task:06d}-{value_hash(identity)[:16]}.zip';archive_hash=archive(archive_path,members)
    with __import__('zipfile').ZipFile(archive_path) as z:
        if set(z.namelist())!=set(members) or any(z.read(name)!=body for name,body in members.items()):raise ValueError('Archive read-back differs')
    evidence=dict(archive_path=str(archive_path.relative_to(a.campaign)),archive_sha256=archive_hash,manifest_sha256=__import__('hashlib').sha256(members['manifest.json']).hexdigest(),raw_level_path=str(level.relative_to(a.campaign)),raw_receipt_sha256=sha(level.with_suffix('.receipt.json')),grouping_sha256=sha(proof_path),anchors=len(anchors),candidates=len(records))
    inputs=dict(task=task,domain_sha256=domain_hash,worker_sha256=source['worker_sha256'],mode='orbits',execution=dict(kind='compact-explicit-quotient-basis-and-legacy-anchors',**common))
    answer=dict(schema='d2-logical-task-result-v1',inputs=inputs,census=census,candidates=candidates,worker_stdout_sha256=receipt['stdout_sha256'],grouping_evidence=evidence)
    if output.exists():
        old=json.loads(output.read_text())
        if old['census']!=census or old['candidates']!=candidates:raise ValueError('Concurrent complete task differs')
    else:save(output,answer)
    progress('complete',len(records),len(records));db.close();print(json.dumps(dict(task=a.task,state='complete',candidates=len(records),anchors=len(anchors),archive_bytes=archive_path.stat().st_size,receipt_sha256=sha(output))))
    signal.setitimer(signal.ITIMER_REAL,0)
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        print(str(error),file=sys.stderr,flush=True)
        # Installed cleanup kills registered native children before exit, even
        # if another thread is still finishing a different anchor/group chunk.
        os.kill(os.getpid(),signal.SIGTERM)
        time.sleep(1);raise
