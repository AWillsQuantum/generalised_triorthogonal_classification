"""Bounded cluster-only q14 fixture pilot. Does not submit jobs or enumerate codes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ACTIVE=None


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stop_group(process):
    if process.poll() is not None:return
    try:os.killpg(process.pid,signal.SIGTERM)
    except ProcessLookupError:return
    try:process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        try:os.killpg(process.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        process.wait()


def interrupted(signum,frame):
    if ACTIVE is not None:stop_group(ACTIVE)
    raise SystemExit(128+signum)


def execute(command,seconds,stdout,stderr=subprocess.STDOUT,env=None):
    global ACTIVE
    ACTIVE=subprocess.Popen(command,stdout=stdout,stderr=stderr,env=env,start_new_session=True)
    try:
        try:return ACTIVE.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            stop_group(ACTIVE)
            return 124
    finally:ACTIVE=None


def duration(value):
    if not re.fullmatch(r'(?:\d+-)?\d+(?::\d+){0,2}',value):
        raise ValueError('Finite Slurm TimeLimit is required')
    days,clock=value.split('-',1) if '-' in value else ('0',value)
    parts=list(map(int,clock.split(':')))
    if len(parts)==1:seconds=parts[0]*60
    elif len(parts)==2:seconds=parts[0]*60+parts[1]
    else:seconds=parts[0]*3600+parts[1]*60+parts[2]
    return int(days)*86400+seconds


def main():
    started=time.monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cluster',choices=['engaging','perlmutter'])
    parser.add_argument('snapshot')
    parser.add_argument('--checked-bliss-build',type=Path)
    args=parser.parse_args()
    job=os.environ.get('SLURM_JOB_ID','')
    if sys.platform!='linux' or not job.isdigit():
        parser.error('A Linux Slurm allocation is required; this script never runs a graph locally')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',args.snapshot):parser.error('Invalid snapshot name')
    if os.environ.get('SLURM_NTASKS')!='1' or os.environ.get('SLURM_CPUS_PER_TASK')!='1':
        parser.error('Request exactly one task and one CPU per task')
    memory=os.environ.get('SLURM_MEM_PER_NODE','')
    if not memory.isdigit() or int(memory)<131072:
        parser.error('An explicit --mem=128G or larger allocation is required')
    project=Path.home()/'distance_two_classification'
    scratch=(Path.home()/'orcd/scratch/distance_two_classification' if args.cluster=='engaging'
             else Path(os.environ['SCRATCH'])/'distance_two_classification').resolve()
    source=(project/'source'/args.snapshot).resolve()
    if HERE != source/'distance_two_classification/verification/canonical_scaling/q14':
        parser.error('Pilot must be executed from the named task snapshot')
    source_manifest=json.loads((HERE/'pilot-readiness.json').read_text())
    for name,expected in source_manifest['source_sha256'].items():
        if sha(HERE/name)!=expected:raise ValueError('Pilot source changed: '+name)
    scheduler=subprocess.check_output(['scontrol','show','job',job,'-o'],text=True,timeout=15)
    fields=dict(item.split('=',1) for item in scheduler.split() if '=' in item)
    wall=duration(fields['TimeLimit'])
    if not 60<wall<=3600 or fields.get('NumNodes')!='1':
        parser.error('Pilot requires one node and at most one hour wall time')
    budget=min(3500,wall-60)
    end=os.environ.get('SLURM_JOB_END_TIME')
    if end and end.isdigit():budget=min(budget,int(end)-int(time.time())-60)
    if budget<120:raise RuntimeError('Insufficient remaining allocation time')
    deadline=started+budget
    out=scratch/'benchmarks'/f'q14-{args.snapshot}-{job}'
    out.mkdir(parents=True,exist_ok=False)
    logs=project/'logs';logs.mkdir(exist_ok=True)
    log_path=logs/f'q14-{job}.log'
    (out/'slurm-job-start.txt').write_text(scheduler)
    native=project/'source/code/code/native'
    upstream=scratch/'build/upstream'
    objects=sorted(p for p in upstream.glob('*.o') if p.stem!='utsp_native' and not p.stem.startswith('bliss_'))
    if not objects:raise RuntimeError('Pinned native dependency build is absent')
    native_evidence=json.loads((upstream/'verification.json').read_text())
    required={'build.py','vendor/bliss-0.77.zip',*('src/'+p.stem+'.cpp' for p in objects)}
    required.update(str(p.relative_to(native)) for p in (native/'include/utsp').glob('*.hpp'))
    for name in required:
        if native_evidence['source_sha256'].get(name)!=sha(native/name):
            raise ValueError('Pinned native source changed: '+name)
    import gmpy2
    gmp=Path(gmpy2.__file__).parent
    libraries=sorted((gmp.parent/'gmpy2.libs').glob('libgmp-*.so*'))
    if not libraries:raise RuntimeError('Task GMP library is absent')
    env=dict(os.environ,LD_LIBRARY_PATH=str(libraries[0].parent)+':'+os.environ.get('LD_LIBRARY_PATH',''),
             OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',BLIS_NUM_THREADS='1')
    for sig in (signal.SIGTERM,signal.SIGINT):signal.signal(sig,interrupted)
    with log_path.open('x') as log:
        checked=args.checked_bliss_build.resolve() if args.checked_bliss_build else out/'checked-bliss'
        if not checked.is_relative_to(scratch):raise ValueError('Checked build must be inside task scratch')
        if args.checked_bliss_build is None:
            command=[sys.executable,str(HERE/'build_checked.py'),'--library-only',
                     '--bliss-source',str(upstream/'dependencies/bliss-0.77/src'),
                     '--gmp-include',str(gmp),'--output',str(checked)]
            if execute(command,min(300,deadline-time.monotonic()),log,env=env):
                raise RuntimeError('Checked library build failed or timed out; no q14 graph started')
        library=checked/'libbliss-checked.a'
        info=json.loads((checked/'build.json').read_text())
        if info['certificate_limit']!=2**32-4 or info['library_sha256']!=sha(library):
            raise ValueError('Invalid checked library or reduced test limit')
        if sha(HERE/'build_checked.py') not in info['sources'].values():
            raise ValueError('Checked library has a different guard builder')
        for entry in info['checked_source_copies']:
            path=checked/'include/bliss'/Path(entry['source']).name
            if sha(path)!=entry['copy_sha256']:raise ValueError('Checked Bliss source/header changed')
        binary=out/'benchmark-q14-checked'
        command=['g++','-O3','-std=c++20','-pthread','-DNDEBUG','-DBLISS_USE_GMP','-DUTSP_HAVE_BLISS',
                 '-I'+str(native/'include'),'-I'+str(checked/'include'),'-I'+str(gmp),
                 str(HERE/'benchmark.cpp'),*map(str,objects),str(library),str(libraries[0]),'-o',str(binary)]
        if execute(command,min(180,deadline-time.monotonic()),log,env=env):
            raise RuntimeError('Benchmark build failed or timed out; no q14 graph started')
        seconds=int(deadline-time.monotonic())-20
        if seconds<30:raise RuntimeError('Insufficient time for a bounded q14 pilot')
        inputs=dict(schema='d2-q14-cluster-pilot-input-v1',job_id=job,cluster=args.cluster,
                    snapshot=args.snapshot,hostname=socket.gethostname(),memory_mib=int(memory),
                    maximum_wall_seconds=wall,benchmark_timeout_seconds=seconds,
                    fixture_sha256=sha(HERE/'fixture30.json'),readiness_sha256=sha(HERE/'pilot-readiness.json'),
                    compile_command=command,compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
                    native_build_evidence_sha256=sha(upstream/'verification.json'),
                    native_objects={str(p):sha(p) for p in objects},binary_sha256=sha(binary),
                    checked_library_sha256=sha(library),checked_build_sha256=sha(checked/'build.json'))
        (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
        stdout_path=out/'benchmark.partial.stdout'
        stderr_path=out/'benchmark.stderr'
        resource_path=out/'resource-usage.txt'
        with stdout_path.open('x') as stdout,stderr_path.open('x') as stderr:
            command=['/usr/bin/time','-v','-o',str(resource_path),'timeout','--signal=TERM','--kill-after=10',
                     str(seconds)+'s',str(binary),'--allow-q14']
            code=execute(command,seconds+15,stdout,stderr,env)
        status='INCOMPLETE'
        if code==0:
            result=json.loads(stdout_path.read_text())
            if result['status']!='PASS' or result['q']!=14 or len(result['key'])!=8:
                raise ValueError('Benchmark returned an invalid success result')
            if not any(result['key']) or any(type(word) is not int or not 0<=word<2**64 for word in result['key']):
                raise ValueError('Invalid tensor coefficient words')
            if result['vertices']!=44780201 or result['edges']!=313166506 or result['key'][-1]>>21:
                raise ValueError('Graph dimensions or canonical padding mismatch')
            stdout_path.rename(out/'benchmark.json')
            status='PASS'
        evidence=[p for p in (out/'benchmark.json',stdout_path,stderr_path,resource_path) if p.exists()]
        report=dict(schema='d2-q14-cluster-pilot-result-v1',status=status,exit_code=code,
                    inputs_sha256=sha(out/'inputs.json'),elapsed_seconds=time.monotonic()-started,
                    evidence={p.name:sha(p) for p in evidence},
                    scope='One real length-30 tensor and its transformed basis; no code classification or enumeration')
        (out/'pilot-result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report),file=log,flush=True)
    print(str(out))
    return code


if __name__=='__main__':sys.exit(main())
