"""Bounded orchestration of unchanged full q11 collect/export/certification tools.

This controller assumes the recorded final routing: E00..E14 and Mac M15.
It does not fetch incomplete data, solve tensors, or relax any scientific gate.
"""
import argparse,fcntl,hashlib,json,os,pathlib,signal,subprocess,time
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[1]
GATE_PIN='3696bd067706737576da2da35b88bf6f8392011388077c86fc1eacf6bb7573e1'
PRIOR_PIN='29fd8d040e94b279d513cec886041dc5ecbf4fc55c18b19074de58175350db44'
PLAN_PIN='2774192d0c85f047b2a39f5180200d52dfc0db835d5b494b49c923faa4d5a2e0'
PROOF_PIN='07a8e90c4843b1492257c74b275360b83dab67c426993f73ffa7df79acf8e211'
AUDIT_PIN='148e49a7dcefa5794a7f7e4653f9fb0ab860496660bc59920e0a3a1525895682'
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def need(v,m):
 if not v:raise ValueError(m)
def save(p,v):
 b=(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
 if p.exists():need(p.read_bytes()==b,'Changed immutable controller authority');return
 t=p.with_name('.'+p.name+'.writing');t.write_bytes(b);os.link(t,p);t.unlink()
def export_reusable(frontier,report,source_pins):
 if not(frontier.is_file()and report.is_file()):return False
 try:r=read(report)
 except (json.JSONDecodeError,UnicodeDecodeError):return False
 return (r.get('schema')=='d2-alternating11-multiplatform-frontier-stream-export-v2'
         and r.get('complete_physical_domain')is True and r.get('complete_for_unsupported_domain')is True
         and(r.get('maximum_length'),r.get('intrinsic_dimension'),r.get('output_condition'),r.get('exact_distance'))==(30,11,'alternating',2)
         and r.get('exporter_sha256')==sha(H/'export_multiplatform_frontier_v2.py')
         and r.get('sources')==source_pins and r.get('files')=={frontier.name:sha(frontier)})
def lane_files_ready(i,lane):
 normal=lane/'normalization';report=normal/f'shard-{i:04d}-of-0016.json';build=H/'build-v2'if i==15 else lane.with_name(lane.name+'-build')
 if not all(p.is_file()for p in(report,lane/'plan.json',normal/'identity.json',build/'worker',build/'worker.build.json',build/'audit',build/'audit.build.json')):return False
 r=read(report)
 return all((normal/'chunks'/f"{x['range_id']:09d}.json").is_file()and(normal/'chunks'/f"{x['range_id']:09d}.bin").is_file()for x in r['receipts'])
def main():
 p=argparse.ArgumentParser();p.add_argument('--manifest',type=pathlib.Path,required=True);p.add_argument('--manifest-sha256',required=True);p.add_argument('--seconds',type=int,default=10800);a=p.parse_args();need(0<a.seconds<=21600,'Finite controller required');deadline=time.monotonic()+a.seconds
 need(sha(a.manifest)==a.manifest_sha256,'Controller release differs');m=read(a.manifest)
 for name,pin in m['sources'].items():need(sha(D2/name)==pin,'Controller dependency changed: '+name)
 gate=H/'parallel-sector-source-manifest-v2.json';need(sha(gate)==GATE_PIN,'Reviewed gate release changed')
 for name,pin in read(gate)['sources'].items():need(sha(D2/name)==pin,'Reviewed gate dependency changed')
 root=D2/'results/unit30-q11-complete-normalization';root.mkdir(parents=True,exist_ok=True);lock=(root/'finish.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);final=D2/'results/unit30-q11-v1';final.mkdir(parents=True,exist_ok=True);logs=root/'controller-logs';logs.mkdir(exist_ok=True)
 def interrupt(*_):raise InterruptedError('Final controller interrupted')
 for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,interrupt)
 def left():
  t=deadline-time.monotonic();need(t>0,'Final controller deadline');return t
 def wait_for(predicate):
  while not predicate():time.sleep(min(10,left()))
 def run(label,args):
  log=logs/f'{label}-{time.time_ns()}.log'
  with log.open('wb')as output:
   proc=subprocess.Popen([os.sys.executable,'-B',*map(str,args)],stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
   try:need(proc.wait(timeout=left())==0,'Reviewed phase failed; see '+str(log))
   finally:
    for sig in(signal.SIGTERM,signal.SIGKILL):
     try:os.killpg(proc.pid,sig)
     except ProcessLookupError:pass
     try:proc.wait(timeout=.3)
     except subprocess.TimeoutExpired:pass
    proc.wait()
 lanes=[]
 for i in range(16):
  site,tag=('laptop','M15')if i==15 else('engaging',f'E{i:02d}');lane=D2/'results'/site/('unit11-full-19deb712f65600ed-07a8e90c4843-'+tag);lanes.append((i,lane))
 wait_for(lambda:all(lane_files_ready(i,lane)for i,lane in lanes))
 plan=root/'plan.json';first=lanes[0][1]/'plan.json';need(sha(first)==PLAN_PIN,'Full plan changed')
 if not plan.exists():os.link(first,plan)
 need(sha(plan)==PLAN_PIN,'Existing full plan changed');domain=read(plan);need(domain['complete_physical_domain']is True and domain['records']==105379031,'Wrong physical scope')
 campaigns=[];identities=set();routing=[]
 for i,lane in lanes:
  need(sha(lane/'plan.json')==PLAN_PIN,'Different lane plan');normal=lane/'normalization';ih=sha(normal/'identity.json');need(ih not in identities,'Repeated lane identity requires explicit aggregation');identities.add(ih);report=normal/f'shard-{i:04d}-of-0016.json';r=read(report);expected=list(range(i,len(domain['ranges']),16));need(r['schema']=='d2-unit-native-normalization-shard-v1'and r['identity_sha256']==ih and r['shards']==16 and r['shard']==i and r['complete_assigned_ranges']is True and r['range_ids']==expected,'Incomplete or wrong lane report');need([x['range_id']for x in r['receipts']]==expected,'Incomplete receipt index')
  for value in r['receipts']:
   path=normal/'chunks'/f"{value['range_id']:09d}.json";need(path.exists()and path.with_suffix('.bin').exists()and sha(path)==value['sha256'],'Lane receipt/data not yet fully retrieved')
  identity=read(normal/'identity.json');build=H/'build-v2'if i==15 else lane.with_name(lane.name+'-build');native={}
  for name,names in(('worker',('worker.cpp','normalize_pinned.cpp','build.py')),('audit',('audit.cpp','build_audit.py'))):
   binary=build/name;br=binary.with_suffix('.build.json');claim=identity['native'][name];need(sha(binary)==claim['binary_sha256']and sha(br)==claim['build_sha256'],'Native executable/build bytes differ');b=read(br);need(b['binary_sha256']==claim['binary_sha256']and b['inputs']['sources']=={n:sha(H/n)for n in names},'Native source/binary provenance differs');native[name]=dict(binary=str(binary.relative_to(D2)),binary_sha256=sha(binary),build=str(br.relative_to(D2)),build_sha256=sha(br))
  campaigns.append(dict(directory=os.path.relpath(normal,root),identity_sha256=ih,reports=[dict(file=report.name,sha256=sha(report))]));routing.append(dict(lane=i,directory=str(lane.relative_to(D2)),report_sha256=sha(report),native=native))
 cp=root/'campaigns.json';save(cp,dict(schema='d2-unit-native-disjoint-platform-campaigns-v1',plan_sha256=PLAN_PIN,campaigns=campaigns));save(root/'controller-authority.json',dict(schema='d2-unit11-final-controller-authority-v1',source_manifest_sha256=a.manifest_sha256,plan_sha256=PLAN_PIN,campaigns_sha256=sha(cp),routing=routing))
 collector=H/'collect-build/collect';groups=root/'groups/groups.json'
 run('collect',[H/'collect_multiplatform.py','--plan',plan,'--plan-sha256',PLAN_PIN,'--campaigns',cp,'--campaigns-sha256',sha(cp),'--worker',collector,'--build-sha256',sha(collector.with_suffix('.build.json')),'--output',groups.parent,'--seconds',str(min(3600,int(left())-5))])
 need(read(groups)['complete_physical_domain']is True,'Collector failed full scope');fallback=root/'fallback/resolution.json'
 def fallback_ready():
  if not fallback.exists():return False
  try:return read(fallback).get('complete_for_unsupported_domain')is True
  except json.JSONDecodeError:return False
 wait_for(fallback_ready)
 prior=H/'prior_registry/retained/manifest.json';need(sha(prior)==PRIOR_PIN,'Prior primary identity registry changed');frontier=final/'frontier.jsonl.gz';report=frontier.with_suffix('.gz.report.json')
 source_pins={str(path):pin for path,pin in((groups,sha(groups)),(prior,PRIOR_PIN),(fallback,sha(fallback)))};reusable=export_reusable(frontier,report,source_pins)
 need(not(final/'certification.json').exists()or reusable,'Published certificate has changed export evidence; preserve and fail')
 if not reusable:
  stamp=time.time_ns()
  for path in(frontier,report):
   if path.exists():path.rename(final/(path.name+f'.interrupted-{stamp}'))
 if not frontier.exists():run('export',[H/'export_multiplatform_frontier_v2.py','--groups',groups,'--groups-sha256',sha(groups),'--prior',prior,'--prior-sha256',PRIOR_PIN,'--fallback',fallback,'--fallback-sha256',sha(fallback),'--output',frontier])
 proof=D2/'results/engaging/unit30-q11-fixed-complete/q11-fixed.proof.json';audit=D2/'results/engaging/fixed-stage-19dc1857e016a178/fixed-audit-2707956.json';need(sha(proof)==PROOF_PIN and sha(audit)==AUDIT_PIN,'Full authority changed')
 cert=final/'certification.json';temporary=final/f'.certification-{time.time_ns()}.json';cmd=[H/'certify_sector_parallel_v2.py']
 for name,path,pin in(('proof',proof,PROOF_PIN),('physical-audit',audit,AUDIT_PIN),('plan',plan,PLAN_PIN),('campaigns',cp,sha(cp)),('groups',groups,sha(groups)),('prior',prior,PRIOR_PIN),('fallback',fallback,sha(fallback)),('frontier',frontier,sha(frontier)),('export-report',report,sha(report))):cmd+=['--'+name,path,'--'+name+'-sha256',pin]
 publisher=D2/'verification/frontier30/fallback11/parallel-publisher-source-manifest-v2.json';cmd+=['--input',D2/'data/unit30-q11-complete/q11-logical-u32be.bin','--output',temporary,'--fallback-publisher-manifest',publisher,'--fallback-publisher-manifest-sha256','1db3ef5e3cfda520e7986f176064d5ce518ca029caf0e2aa183dad16d7a1966c'];run('sector-gate',cmd);v=read(temporary);need(v['status']=='PASS'and v['complete_within_stated_sector']is True and v['maximum_length']==30,'Wrong final certificate')
 if cert.exists():need(cert.read_bytes()==temporary.read_bytes(),'Conflicting final certificate');temporary.unlink()
 else:os.link(temporary,cert);temporary.unlink()
 print(json.dumps(dict(status='PASS',certificate=str(cert),sha256=sha(cert),classes=v['output_classes'])),flush=True)
if __name__=='__main__':main()
