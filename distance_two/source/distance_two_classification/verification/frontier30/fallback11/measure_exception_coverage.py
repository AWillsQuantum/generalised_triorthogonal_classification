"""Read-only provisional coverage of exact exceptional raw tensors.

No resolver is executed and no database is opened writable. Positive maps are
replayed; missing maps have no inequivalence or completeness implication.
"""
import argparse,hashlib,json,sqlite3,struct,sys,time
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
H=Path(__file__).resolve().parent;D=H.parents[2]
sys.path.insert(0,str(D/'verification/unit_mid/output'))
from algebra import image,rank
HEADER=struct.Struct('>8sIIQQII24s');WORDS=struct.Struct('>4Q');BASIS=struct.Struct('>11H');ROWS=struct.Struct('>11I')
def sha(p):
 with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def moments(rows):
 bits=[]
 for c,z in enumerate(rows):
  bits.append(z.bit_count()&1);bits.extend((rows[a]&z).bit_count()&1 for a in range(c))
  bits.extend((rows[a]&rows[b]&z).bit_count()&1 for a in range(c)for b in range(a+1,c))
 return tuple(sum(v<<j for j,v in enumerate(bits[i:i+64]))for i in range(0,len(bits),64))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();assert not a.output.exists()
 began=time.monotonic();evidence={};loaded={}
 def read(p,pin=None):
  p=p.resolve();b=p.read_bytes();h=hashlib.sha256(b).hexdigest()
  if pin is not None:assert h==pin,str(p)
  name=str(p.relative_to(D));assert name not in evidence or evidence[name]==h
  evidence[name]=h
  if p not in loaded:loaded[p]=json.loads(b)
  return loaded[p]
 bundle_path=D/'verification/unit_native_output/full-harvest/final-unsupported-ranges.json';bundle=read(bundle_path)
 assert bundle['schema']=='d2-q11-completed-ranges-positive-bundle-v1'
 proof=read(D/bundle['proof'],bundle['proof_sha256']);read(D/bundle['audit'],bundle['audit_sha256'])
 physical=D/bundle['physical'];assert sha(physical)==proof['logical_records']['sha256']
 evidence[str(physical.relative_to(D))]=proof['logical_records']['sha256']
 assert physical.stat().st_size==44*proof['projective_orbits'] and(proof['n'],proof['k'])==(30,11)
 ordinals=[];range_ids=[];plans={};identities={}
 for spec in bundle['ranges']:
  if spec['plan']not in plans:plans[spec['plan']]=read(D/spec['plan'],spec['plan_sha256'])
  if spec['identity']not in identities:identities[spec['identity']]=read(D/spec['identity'],spec['identity_sha256'])
  plan=plans[spec['plan']];identity=identities[spec['identity']]
  assert identity['plan_sha256']==spec['plan_sha256'] and identity['input_sha256']==proof['logical_records']['sha256']
  rp=D/spec['receipt'];r=read(rp,spec['receipt_sha256']);i=r['inputs']['range_id'];interval=plan['ranges'][i]
  assert r['inputs']==dict(identity_sha256=spec['identity_sha256'],range_id=i,range=interval)
  data=rp.with_suffix('.bin').read_bytes();digest=hashlib.sha256(data).hexdigest();assert digest==r['data_sha256']
  assert data[:64]==HEADER.pack(b'D2UNO11\0',30,11,interval['first'],interval['count'],1,80,b'\0'*24)
  assert len(data)==64+80*interval['count']
  selected=[]
  for j,status in enumerate(data[72::80]):
   if status==2:
    index=int.from_bytes(data[64+80*j:72+80*j],'big');assert index==interval['first']+j;selected.append(index)
  assert len(selected)==r['independent_replay']['unsupported'];ordinals.extend(selected);range_ids.append(i)
 assert len(set(range_ids))==len(range_ids)and len(ordinals)==len(set(ordinals))==3979
 raw_ordinals=defaultdict(list)
 with physical.open('rb')as f:
  for i in sorted(ordinals):
   f.seek(44*i);rows=ROWS.unpack(f.read(44));raw_ordinals[moments(rows)].append(i)
 wanted=set(raw_ordinals);maps={};by_source=defaultdict(set);verified=set()
 def add(raw,target,basis,source):
  raw,target,basis=tuple(raw),tuple(target),tuple(basis)
  if raw not in wanted:return
  assert len(raw)==len(target)==4 and len(basis)==11 and all(0<x<2048 for x in basis)and rank(basis)==11
  key=(raw,target,basis)
  if key not in verified:assert image(11,raw,basis)==list(target);verified.add(key)
  if raw in maps:assert maps[raw]==target,'Positive maps disagree on canonical target'
  maps[raw]=target;by_source[source].add(raw)
 cohort=D/'results/unit30-q11-cohort-a985d61b18e4e02b/fallback/resolution.json'
 c=read(cohort,'473bb6af27d149627441b3b3c3da78eb2783f8660b3f3f46a42697256f887ca4')
 cp=cohort.parent/c['records']['file'];assert sha(cp)==c['records']['sha256'];evidence[str(cp.relative_to(D))]=sha(cp)
 prior=read(D/'results/unit-mid-q11-v1/identity.json','14af9562fc476da6ec7d3d555d80a807b4bb9216a02fdf1451465f87e227f08d')
 known={tuple(v['output_words'])for tag,v in prior['classes'].items()if tag.startswith('fallback-')}
 known.update(tuple(json.loads(line)['output_words'])for line in cp.read_bytes().splitlines())
 dbp=D/c['per_ordinal_basis_database'];assert sha(dbp)==c['per_ordinal_basis_database_sha256'];evidence[str(dbp.relative_to(D))]=sha(dbp)
 with sqlite3.connect(dbp.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)as db:
  for raw,target,basis,_ in db.execute('SELECT * FROM maps'):add(WORDS.unpack(raw),WORDS.unpack(target),BASIS.unpack(basis),'cohort')
 known_handoff=read(D/'cluster/q11-known-basis-handoff.json')
 assert known_handoff['schema']=='d2-known-q11-basis-handoff-v2'
 for spec in known_handoff['sources']:
  packet=read(D/spec['source'],spec['sha256']);assert packet['status']=='PASS'and packet['schema']=='d2-known-q11-positive-bases-v1'
  assert packet['prior_sha256']==evidence['results/unit-mid-q11-v1/identity.json']and packet['cohort_sha256']==evidence[str(cohort.relative_to(D))]
  for name,pin in packet['inputs'].items():assert sha(D/name)==pin
  for row in packet['positive_maps']:
   assert tuple(row['target'])in known;add(row['raw'],row['target'],row['basis'],'known_bases')
 direct=read(H/'perlmutter-direct-graph.json');assert direct['status']=='PASS'
 for row in direct['tests']:add(moments(row['physical_rows']),row['canonical_words'],row['basis'],'earliest_direct_pm')
 farm_handoff=read(D/'cluster/q11-graph-farm-ready.json');assert farm_handoff['schema']=='d2-q11-farm-positive-handoff-v1'
 farm_batches=[]
 for batch in farm_handoff['batches']:
  stage=D/'staging'/batch['stage'];manifest=read(stage/'manifest.json',batch['manifest_sha256']);folder=D/batch['checkpoint_directory']
  admission=read(folder/'admission.json',batch['admission_sha256']);assert admission['status']=='PASS'and admission['manifest_sha256']==batch['manifest_sha256']
  assert admission['complete_physical_domain']is False
  for name,pin in manifest['files'].items():assert sha(stage/name)==pin
  queries=read(stage/'queries.json',admission['queries_sha256'])['queries'];count=0
  for name,pin in admission['records_sha256'].items():
   result=read(folder/name,pin);query=queries[int(name[:-5])];assert result['query']==query and result['manifest_sha256']==batch['manifest_sha256']
   assert result['native_worker_sha256']==manifest['files']['tensor-worker-length31']and result['native_build_sha256']==manifest['files']['tensor-worker-length31.build.json']
   assert moments(query['rows'])==tuple(query['words']);graph=result['graph'];assert graph['intrinsic_k']==11 and graph['canonicalization']=='pairing-product-graph-v1'
   add(query['words'],graph['output_words'],graph['witness']['basis_in_logical_rows'],'admitted_farm');count+=1
  assert count==admission['accepted_queries'];farm_batches.append(dict(stage=batch['stage'],accepted=count))
 remaining=sorted(wanted-set(maps));covered_ordinals=sum(len(raw_ordinals[r])for r in maps)
 a.output.mkdir(parents=True)
 records=[dict(raw_words=list(raw),physical_ordinals=raw_ordinals[raw],positive_sources=sorted(s for s,values in by_source.items()if raw in values),canonical_words=list(maps[raw])if raw in maps else None)for raw in sorted(wanted)]
 rp=a.output/'raw-tensors.json';rp.write_text(json.dumps(records,separators=(',',':'))+'\n')
 result=dict(schema='d2-q11-exception-positive-map-snapshot-v1',status='PASS',provisional=True,complete_classification=False,
  utc=datetime.now(timezone.utc).isoformat(),physical_exceptions=len(ordinals),distinct_raw_tensors=len(wanted),
  positive_raw_tensors=len(maps),unresolved_raw_tensors=len(remaining),positive_physical_ordinals=covered_ordinals,
  unresolved_physical_ordinals=len(ordinals)-covered_ordinals,
  per_source_distinct_raw={s:len(values)for s,values in by_source.items()},admitted_farm_batches=farm_batches,
  records_sha256=sha(rp),evidence=evidence,source_sha256=sha(Path(__file__)),algebra_sha256=sha(D/'verification/unit_mid/output/algebra.py'),
  elapsed_seconds=time.monotonic()-began,
  scope='Read-only exact raw-word deduplication and explicit invertible-map replay. Source counts overlap; unresolved means no map in this pinned snapshot, not inequivalence. Final reference resolver/DB untouched; new graph anchors still require final admission.')
 (a.output/'snapshot.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:result[k]for k in('status','physical_exceptions','distinct_raw_tensors','positive_raw_tensors','unresolved_raw_tensors','positive_physical_ordinals','unresolved_physical_ordinals','per_source_distinct_raw','elapsed_seconds')}))
if __name__=='__main__':main()
