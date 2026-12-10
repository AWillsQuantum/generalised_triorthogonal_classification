"""Supplementary read-only PM/local comparison; never a final-gate dependency.

Own GF(2) inversion and tensor substitution, without importing a producer,
resolver or canonicalizer. Both bases and both composed directions are replayed.
Only already published native results are considered; pending jobs are ignored.
"""
import argparse,hashlib,itertools,json,sqlite3,struct,time
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path
H=Path(__file__).resolve().parent;D=H.parents[2]
WORDS=struct.Struct('>4Q');BASIS=struct.Struct('>11H');ROWS=struct.Struct('>11I')
def need(value,message):
 if not value:raise ValueError(message)
def sha(path):
 with Path(path).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def moments(rows):
 value=bit=0
 for c,row in enumerate(rows):
  for v in [row,*[rows[a]&row for a in range(c)],*[rows[a]&rows[b]&row for a in range(c)for b in range(a+1,c)]]:
   value|=(v.bit_count()&1)<<bit;bit+=1
 return tuple((value>>(64*i))&((1<<64)-1)for i in range(4))
def linear(basis,v):
 result=0
 while v:
  bit=v&-v;result^=basis[bit.bit_length()-1];v^=bit
 return result
def inverse(basis):
 need(len(basis)==11 and all(type(x)is int and 0<x<2048 for x in basis),'Invalid basis masks')
 span=[0]
 for v in basis:span += [x^v for x in span]
 need(len(set(span))==2048,'Dependent basis')
 invert=[0]*2048
 for i,v in enumerate(span):invert[v]=i
 result=[invert[1<<i]for i in range(11)]
 need(all(linear(basis,result[i])==1<<i and linear(result,basis[i])==1<<i for i in range(11)),'Inverse composition failed')
 return result
def transform(words,basis):
 need(len(words)==4 and all(type(w)is int and 0<=w<1<<64 for w in words)and words[3]>>39==0,'Invalid tensor word encoding')
 tensor=[[0]*11 for _ in range(11)];bit=0
 def insert(indices):
  nonlocal bit
  value=(words[bit//64]>>(bit%64))&1;bit+=1
  if value:
   for a,b,c in set(itertools.permutations(indices)):tensor[a][b]|=1<<c
  return value
 for c in range(11):
  insert((c,c,c))
  for a in range(c):
   v=insert((a,a,c))
   if v:
    for x,y,z in set(itertools.permutations((a,c,c))):tensor[x][y]|=1<<z
  for a in range(c):
   for b in range(a+1,c):insert((a,b,c))
 need(bit==231,'Tensor layout differs')
 contractions={}
 def evaluate(a,b,c):
  key=(a,b)
  if key not in contractions:
   v=0
   for i in range(11):
    if a>>i&1:
     for j in range(11):
      if b>>j&1:v^=tensor[i][j]
   contractions[key]=v
  return(contractions[key]&c).bit_count()&1
 result=[0]*4;bit=0
 for c in range(11):
  triples=[(c,c,c),*[(a,a,c)for a in range(c)],*[(a,b,c)for a in range(c)for b in range(a+1,c)]]
  for a,b,z in triples:result[bit//64]|=evaluate(basis[a],basis[b],basis[z])<<(bit%64);bit+=1
 return tuple(result)
def verify_map(raw,target,basis):
 inv=inverse(basis)
 need(transform(raw,basis)==tuple(target),'Forward tensor basis mismatch')
 need(transform(target,inv)==tuple(raw),'Inverse tensor basis mismatch')
 return inv
def compare_maps(raw,pm_target,pm_basis,local_target,local_basis):
 pinv=verify_map(raw,pm_target,pm_basis);linv=verify_map(raw,local_target,local_basis)
 pm_to_local=[linear(pinv,v)for v in local_basis]
 local_to_pm=[linear(linv,v)for v in pm_basis]
 need(inverse(pm_to_local)==local_to_pm,'Composed maps are not inverse')
 need(transform(pm_target,pm_to_local)==tuple(local_target),'PM-to-local tensor map fails')
 need(transform(local_target,local_to_pm)==tuple(pm_target),'Local-to-PM tensor map fails')
 return dict(exact_canonical_key_equal=tuple(pm_target)==tuple(local_target),
             pm_to_local_basis=pm_to_local,local_to_pm_basis=local_to_pm,both_directions_replayed=True)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--resolution',type=Path,required=True);p.add_argument('--resolution-sha256',required=True)
 p.add_argument('--physical',type=Path,required=True);p.add_argument('--farm-handoff',type=Path);p.add_argument('--farm-handoff-sha256')
 p.add_argument('--output',type=Path,required=True);a=p.parse_args();need(not a.output.exists(),'Refusing existing audit output')
 start=time.monotonic();evidence={}
 def read(path,pin=None):
  path=path.resolve();body=path.read_bytes();h=hashlib.sha256(body).hexdigest();name=str(path.relative_to(D))
  if pin is not None:need(h==pin,'Changed source pin: '+name)
  need(name not in evidence or evidence[name]==h,'Source changed during audit: '+name);evidence[name]=h
  return json.loads(body)
 publication=read(a.resolution,a.resolution_sha256)
 need(publication['status']=='PASS'and publication['schema']=='d2-unit11-exact-fallback-resolution-v1'and publication['complete_for_unsupported_domain']and not publication['tail_control'],'Official fallback not published complete')
 stream=a.resolution.parent/publication['records']['file'];need(sha(stream)==publication['records']['sha256'],'Changed official class stream')
 evidence[str(stream.resolve().relative_to(D))]=sha(stream)
 classes={tuple(r['output_words']):r for r in map(json.loads,stream.read_bytes().splitlines())}
 need(len(classes)==publication['records']['classes'],'Official class count differs')
 for target,r in classes.items():need(r['output_id']=='GQ11_'+''.join(f'{w:016x}'for w in target),'Wrong official canonical label')
 dbpath=D/publication['per_ordinal_basis_database'];database_pin=publication['per_ordinal_basis_database_sha256']
 need(sha(dbpath)==database_pin,'Official database differs from publication');evidence[str(dbpath.relative_to(D))]=database_pin
 need(sha(a.physical)==publication['physical_domain']['input_sha256'],'Official physical corpus differs')
 evidence[str(a.physical.resolve().relative_to(D))]=publication['physical_domain']['input_sha256']
 need(a.physical.stat().st_size%44==0,'Malformed physical corpus')
 official={};occurrences=0
 db=sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
 try:
  db.execute('PRAGMA query_only=ON')
  with a.physical.open('rb')as physical:
   last=-1
   for ordinal,raw,target,bits in db.execute('SELECT o.ordinal,o.raw,m.canonical,m.basis FROM occurrences o JOIN maps m ON o.raw=m.raw ORDER BY o.ordinal'):
    need(ordinal>last,'Repeated official occurrence');last=ordinal;physical.seek(44*ordinal);rows=ROWS.unpack(physical.read(44))
    words=WORDS.unpack(raw);canonical=WORDS.unpack(target);basis=BASIS.unpack(bits)
    need(moments(rows)==words and canonical in classes,'Official raw/class linkage differs')
    if words in official:need(official[words][:2]==(canonical,basis),'One raw tensor has conflicting official maps')
    else:official[words]=(canonical,basis,ordinal)
    occurrences+=1
 finally:db.close()
 need(occurrences==publication['unsupported_physical'],'Incomplete official exceptional occurrences')
 need(sha(dbpath)==database_pin,'Official database changed during read')
 pm=[];batch_summary=[]
 def append(query,graph,source,pin):
  need(graph['intrinsic_k']==11 and graph['canonicalization']=='pairing-product-graph-v1','Wrong PM canonical scheme')
  raw=tuple(query['words']);need(moments(query['rows'])==raw,'PM physical raw tensor differs')
  basis=graph['witness']['basis_in_logical_rows'];target=tuple(graph['output_words']);verify_map(raw,target,basis)
  pm.append(dict(raw=raw,target=target,basis=basis,source=source,source_sha256=pin))
 # The first complete179-query native campaign is independently retained.
 oldstage=D/'staging/fallback11-graphs-5bd0cfa65661cb75';oldroot=D/'results/perlmutter/fallback11-graphs-5bd0cfa65661cb75'
 avail=read(oldroot/'availability.json');need(avail['status']=='PASS','Original PM batch incomplete')
 old_registration=read(D/'cluster/fallback11-graphs-5bd0cfa65661cb75-job.json',avail['registration_sha256'])
 need(old_registration['site']=='perlmutter'and old_registration['stage']==oldstage.name and old_registration['manifest_sha256']==avail['manifest_sha256'],'Wrong original PM registration')
 need(avail['manifest_sha256']=='5bd0cfa65661cb75f652e0d6d75de97b3d61ca5a4d19db595a86c5f8318298d2','Wrong original PM release')
 manifest=read(oldstage/'manifest.json',avail['manifest_sha256']);original_pm_manifest=manifest
 for name,pin in manifest.items():need(sha(oldstage/name)==pin,'Original PM source changed')
 queries=read(oldstage/'queries.json')['queries'];graphs=read(oldroot/'graphs.json',avail['graphs_sha256'])
 need(graphs['manifest_sha256']==avail['manifest_sha256']and graphs['status']=='PASS'and len(graphs['records'])==len(queries),'Original PM graph domain differs')
 by_query={tuple(q['rows']):q for q in queries};seen=set()
 for item in graphs['records']:
  query=item['query'];key=tuple(query['rows']);need(key not in seen and query==by_query[key]and item['manifest_sha256']==avail['manifest_sha256'],'Original PM query differs');seen.add(key)
  append(query,item['graph'],'original_pm179',avail['graphs_sha256'])
 batch_summary.append(dict(source='original_pm179',completed=len(seen)))
 direct=read(H/'perlmutter-direct-graph.json');need(direct['status']=='PASS','Initial PM replay failed');count=0
 for item in direct['tests']:
  if item['basis_changed']:continue
  raw=moments(item['physical_rows'])
  query=dict(rows=item['physical_rows'],words=list(raw))
  graph=dict(intrinsic_k=11,canonicalization='pairing-product-graph-v1',output_words=item['canonical_words'],witness=dict(basis_in_logical_rows=item['basis']))
  append(query,graph,'initial_pm_direct',evidence[str((H/'perlmutter-direct-graph.json').relative_to(D))]);count+=1
 batch_summary.append(dict(source='initial_pm_direct',completed=count,transformed_diagnostic_controls_excluded=True))
 if a.farm_handoff:
  need(a.farm_handoff_sha256 is not None,'Farm handoff needs external pin');handoff=read(a.farm_handoff,a.farm_handoff_sha256)
  need(handoff['schema']=='d2-q11-farm-positive-handoff-v1','Wrong farm handoff')
  for batch in handoff['batches']:
   if not batch['checkpoint_directory'].startswith('results/perlmutter/'):continue
   registration=read(D/'cluster'/(batch['stage']+'-regular.json'),batch['registration_sha256'])
   need(registration['cluster']=='perlmutter'and registration['snapshot']==batch['stage']and registration['manifest_sha256']==batch['manifest_sha256']and registration['registered']is True,'Farm platform registration differs')
   stage=D/'staging'/batch['stage'];folder=D/batch['checkpoint_directory'];manifest=read(stage/'manifest.json',batch['manifest_sha256'])
   admission=read(folder/'admission.json',batch['admission_sha256']);need(admission['status']=='PASS'and admission['manifest_sha256']==batch['manifest_sha256'],'Wrong farm admission')
   need(manifest['schema']=='d2-q11-positive-graph-farm-release-v2'and admission['complete_physical_domain']is False,'Wrong farm scope')
   for name,pin in manifest['files'].items():need(sha(stage/name)==pin,'Farm source changed')
   for name in('tensor-worker-length31','tensor-worker-length31.build.json'):
    need(manifest['files'][name]==original_pm_manifest[name],'Farm native is not the qualified original Perlmutter build')
   query_file=read(stage/'queries.json',admission['queries_sha256']);need(query_file['purpose']=='fresh-positive-fallback-maps'and query_file['complete_physical_domain']is False,'Ineligible diagnostic farm query')
   queries=query_file['queries'];count=0
   for name,pin in admission['records_sha256'].items():
    need(len(name)==11 and name.endswith('.json')and name[:6].isascii()and name[:6].isdigit(),'Malformed farm record name')
    index=int(name[:6]);need(0<=index<len(queries),'Farm query index outside domain')
    result=read(folder/name,pin);query=queries[index];need(query['query_id']==index,'Farm query ordinal differs')
    need(result['query']==query and result['manifest_sha256']==batch['manifest_sha256'],'Farm query binding differs')
    need(result['native_worker_sha256']==manifest['files']['tensor-worker-length31']and result['native_build_sha256']==manifest['files']['tensor-worker-length31.build.json'],'Farm native binding differs')
    append(query,result['graph'],batch['stage'],pin);count+=1
   need(count==admission['accepted_queries'],'Farm completed query count differs');batch_summary.append(dict(source=batch['stage'],completed=count))
 results=[];mismatches=[];outside=[];matched_raw=set();all_raw=set();canonical_by_raw={}
 for record in pm:
  raw,target,basis=record['raw'],record['target'],record['basis'];all_raw.add(raw)
  if raw in canonical_by_raw and canonical_by_raw[raw]!=target:mismatches.append(dict(kind='conflicting_pm_keys',raw=list(raw),keys=[list(canonical_by_raw[raw]),list(target)]))
  canonical_by_raw[raw]=target
  if raw not in official:outside.append(dict(raw=list(raw),source=record['source']));continue
  local,local_basis,ordinal=official[raw];checked=compare_maps(raw,target,basis,local,local_basis);matched_raw.add(raw)
  result=dict(raw_words=list(raw),pm_words=list(target),official_words=list(local),official_physical_ordinal=ordinal,
              pm_basis=list(basis),official_basis=list(local_basis),source=record['source'],source_sha256=record['source_sha256'],**checked)
  results.append(result)
  if not checked['exact_canonical_key_equal']:mismatches.append(dict(kind='pm_vs_local_key',**result))
 a.output.mkdir(parents=True);records=a.output/'comparisons.json';records.write_text(json.dumps(results,separators=(',',':'))+'\n')
 certificate=dict(schema='d2-supplementary-pm-final-fallback-comparison-v1',status='PASS'if not mismatches else'MISMATCH',
  supplementary_only=True,final_gate_dependency=False,pending_jobs_waited_for=False,utc=datetime.now(timezone.utc).isoformat(),
  official_resolution_sha256=a.resolution_sha256,official_physical_occurrences=occurrences,official_distinct_raw_tensors=len(official),
  available_pm_results=len(pm),available_pm_distinct_raw_tensors=len(all_raw),matched_results=len(results),matched_distinct_raw_tensors=len(matched_raw),
  outside_official_exception_domain=len(set(tuple(x['raw'])for x in outside)),outside=outside,mismatches=mismatches,
  batches=batch_summary,both_direction_maps_replayed=len(results),comparisons_sha256=sha(records),evidence=evidence,
  verifier_sha256=sha(Path(__file__)),elapsed_seconds=time.monotonic()-start,
  scope='All eligible results present in the pinned immutable PM batches are checked. Exact keys and independently constructed forward/inverse/composed bases are compared by raw tensor. Outside-domain results assert nothing about missing official rows. Official files/database were read only.')
 (a.output/'audit.json').write_text(json.dumps(certificate,indent=2)+'\n');print(json.dumps({k:certificate[k]for k in('status','available_pm_results','available_pm_distinct_raw_tensors','matched_results','matched_distinct_raw_tensors','outside_official_exception_domain','elapsed_seconds')}))
 if mismatches:raise SystemExit(1)
if __name__=='__main__':main()
