"""Disk-backed exact alternating intrinsic12 sector publication; two explicit stages.

The bounded stage creates only a .building directory. The finish stage admits
all residual classes and publishes the final manifest last, then renames it.
No ordinary full-isotropic receipt is fabricated.
"""
import argparse,collections,hashlib,json,pathlib,sqlite3,struct,subprocess,sys
import collect,algebra
from prepare13 import solve
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sha=collect.sha;read=collect.read;encode=collect.encode
sys.path.insert(0,str(D/'baseline/indexed_domain'))
from domain import Domain
from json_stream import object_events
AUDIT='ac86cf3f612bc0fa71d89698cce705d9ced4f5231a82e6c9070358d05a3dbf90'
RAW='a9c08044c1584d7fa40cca9ffdf3b567b54223e9bbd315cb109fdee0edcc5878'
INDEX='13fb38d303aec5b49b10207648f59d93f511e3e2798de6e2be9a61a8bc5fe55d'
DOMAIN='a3f3dd90104ca08b9f23b13a7a1b3a62474d7b2dc4020415df8564c8bb766b99'
REUSE='3709bb5e01ad456f0d5db1d1b6d76f7a94ad08a9c5e471486df2c49e59ea41ca'
SHORT='fbf7487ed70699db96a32368bb7070ccd75b965ea2ef9691ebf078afeb714f72'
ANCESTRY='92b1ef83087fc2241361dab62af771c3b4049d9bd18da98409ae358d7c18b011'
RAWPATH=D/'results/perlmutter/projective-unit30-ranges-4baaa3efff5019db/q12-raw.jsonl'

def inputs():
 auditpath=H/'full12-normalization-audit/audit.json';assert sha(auditpath)==AUDIT;audit=read(auditpath);assert audit['passed']and audit['complete_normalization_coverage'];dbpath=auditpath.with_name('classes.sqlite');assert sha(dbpath)==audit['database_sha256']
 reusepath=H/'registry12-reuse.json';assert sha(reusepath)==REUSE;reuse=read(reusepath);assert reuse['passed'];short=H/'degenerate12-shortening.json';assert sha(short)==SHORT and read(short)['passed'];ancestry=D/'verification/projective_stream/n30-q12-audit.json';assert sha(ancestry)==ANCESTRY
 certpath=D/'results/through29-certification.json';cert=read(certpath);assert cert['status']=='PASS'and cert['complete_within_scope']and cert['maximum_input_length']==29
 frontier=D/'results/frontier-through29.json';assert sha(frontier)==cert['evidence']['results/frontier-through29.json'];known={}
 for kind,key,row in object_events(frontier):
  if kind=='item'and key=='protocols'and row['intrinsic_k']==12:
   assert row['n']<=28 and row['N']==row['w']==13;known[row['output_id']]=row
 assert set(known)==set(reuse['records'])and len(known)==2945
 for oid,item in reuse['records'].items():assert known[oid]['output_words']==item['record']['words']
 with Domain(D/'baseline/indexed_domain/validation30',expected_domain_sha256=DOMAIN,expected_index_manifest_sha256=INDEX)as domain:packet=domain.packet(11)
 assert (packet['task']['n'],packet['task']['r'],packet['task']['k'],packet['task']['check_rows'])==(30,1,12,[(1<<30)-1])
 evidence={str(p.relative_to(D)):sha(p)for p in[auditpath,reusepath,short,ancestry,certpath,frontier,H/'Q12_SCOPE31.md',H/'prepare12_streamed.py',H/'collect.py',H/'algebra.py',H/'prepare13.py',H/'replay12.cpp',H/'replay12_basis.cpp',H/'replay12_basis',H/'replay12_basis.build.json',D/'baseline/indexed_domain/domain.py',D/'baseline/indexed_domain/json_stream.py']}
 return audit,dbpath,reuse,known,packet,evidence

def basis_checker():
 native=H/'replay12_basis';build=read(native.with_suffix('.build.json'));assert sha(native)==build['binary_sha256']and sha(H/'replay12_basis.cpp')==build['source_sha256']and sha(H/'replay12.cpp')==build['included_physical_replay_sha256'];return native

def bounded(destination):
 work=destination.with_name(destination.name+'.building');assert not destination.exists()and not work.exists();audit,normpath,reuse,known,packet,evidence=inputs();native=basis_checker();work.mkdir();db=sqlite3.connect(work/'index.sqlite');db.executescript('PRAGMA cache_size=-32768;PRAGMA synchronous=FULL;PRAGMA journal_mode=DELETE;')
 db.execute('ATTACH DATABASE ? AS normalized',(str(normpath),));db.executescript('''CREATE TABLE representatives(key BLOB PRIMARY KEY,idx INTEGER UNIQUE,occurrences INTEGER);
 CREATE TABLE classes(output_id TEXT PRIMARY KEY,class_key BLOB UNIQUE,representative_idx INTEGER UNIQUE,occurrences INTEGER,dominated INTEGER,offset INTEGER,bytes INTEGER);
 INSERT INTO representatives SELECT key,min(idx),count(*) FROM normalized.physical WHERE bounded=1 GROUP BY key;''');db.commit()
 expected=audit['levels']['12'];assert db.execute('SELECT count(*),sum(occurrences) FROM representatives').fetchone()==(expected['distinct_bounded'],expected['bounded'])
 registry={collect.key(12,v['normalized_words']):v for v in reuse['records'].values()if v['bounded']};assert len(registry)==2921
 cursor=db.execute('SELECT r.key,r.idx,r.occurrences,p.basis FROM representatives r JOIN normalized.physical p ON p.k=12 AND p.idx=r.idx ORDER BY r.idx');target=next(cursor,None);digest=hashlib.sha256();counts=collections.Counter();pending=[];forward_digest=hashlib.sha256();raw_count=0;footer=None
 def verify_pending():
  if not pending:return
  payload=''.join(pending).encode();forward_digest.update(payload);result=subprocess.run([str(native.resolve())],input=payload,capture_output=True,timeout=120,check=True);assert result.stdout==f'{len(pending)}\n'.encode();pending.clear()
 with (work/'classes.jsonl').open('wb')as output,RAWPATH.open('rb')as raw:
  for index,line in enumerate(raw):
   digest.update(line)
   if target is None or index!=target[1]:
    if index==3854825:footer=json.loads(line)
    continue
   row=json.loads(line);assert row['kind']=='raw_candidate'and row['intrinsic_k']==row['k']==12;key,idx,count,encoded_basis=target;assert key[0]==12 and len(key)==41;words=list(struct.unpack('>5Q',key[1:]));basis=json.loads(encoded_basis)
   # Full intrinsic rank forces stream_batch.quotient to select all original
   # logical rows in order. The independent final forward replay also checks
   # this basis literally, so no unrecorded coordinate convention is assumed.
   previous=registry.get(key);dominated=previous is not None
   if dominated:
    oid=previous['record']['output_id'];normal_basis=previous['primary_to_normal_basis'];basis=[collect.combine(basis,solve(normal_basis,1<<j))for j in range(12)];words=previous['record']['words'];scheme='explicit-prior-output-basis-v1'
   else:oid='NQ12_'+''.join(f'{x:016x}'for x in words);scheme='intrinsic-spanning-graph-1024-v1'
   record=dict(row,kind='output_class',output_id=oid,output_words=words,canonicalization=scheme,N=13,w=13,representative_raw_index=idx,physical_occurrences=count,dominated_by_prior_n28=dominated,basis_in_logical_rows=basis)
   encoded=encode(record);offset=output.tell();output.write(encoded);db.execute('INSERT INTO classes VALUES (?,?,?,?,?,?,?)',(oid,key,idx,count,int(dominated),offset,len(encoded)));pending.append(' '.join(map(str,[idx,*row['logical_rows'],*basis,*words]))+'\n');counts['classes']+=1;counts['prior_classes'if dominated else'new_classes']+=1;counts['physical']+=count
   if len(pending)==10000:verify_pending();db.commit();print(json.dumps(dict(stage='bounded',**counts)),flush=True)
   target=next(cursor,None)
  assert target is None and digest.hexdigest()==RAW and footer is not None;verify_pending();db.commit()
 assert counts['classes']==expected['distinct_bounded']and counts['physical']==expected['bounded']and counts['prior_classes']==expected['known_classes']
 db.execute('DETACH DATABASE normalized');db.close();(work/'task.json').write_bytes(encode(packet));report=dict(schema='d2-unit30-alternating12-bounded-stage-v1',complete_sector=False,counts=dict(counts),class_file_sha256=sha(work/'classes.jsonl'),index_sha256=sha(work/'index.sqlite'),forward_basis_input_sha256=forward_digest.hexdigest(),source_sha256=sha(__file__),projective_census=footer,evidence=evidence)
 (work/'bounded-stage.json').write_bytes(encode(report));print(json.dumps(dict(stage='bounded_complete',**counts,report_sha256=sha(work/'bounded-stage.json'))))

def finish(destination,equivalence,expected_equivalence):
 work=destination.with_name(destination.name+'.building');assert work.exists()and not destination.exists();audit,normpath,reuse,known,packet,evidence=inputs();base=read(work/'bounded-stage.json');assert base['source_sha256']==sha(__file__)and base['evidence']==evidence and sha(work/'classes.jsonl')==base['class_file_sha256']and sha(work/'index.sqlite')==base['index_sha256']
 assert sha(equivalence)==expected_equivalence;eq=read(equivalence);assert eq['passed']and eq['complete_output_resolution']and eq['physical_records']==1078 and eq['prior_records']==24
 for name,h in eq['evidence'].items():assert sha(D/name)==h
 for name,h in eq['anchor_files'].items():assert sha(D/name)==h
 native=basis_checker();db=sqlite3.connect(work/'index.sqlite');counts=collections.Counter(base['counts']);byindex={};groups=[]
 for group in eq['groups']:
  physical=[m for m in group['members']if m['record']['kind']=='physical'];old=[m for m in group['members']if m['record']['kind']=='prior'];assert len(old)<=1
  if not physical:continue
  reference=group['reference'];rep=min(physical,key=lambda m:m['record']['index']);idx=rep['record']['index'];basis=rep['basis_to_reference'];words=reference['words'];prior=old[0]if old else None
  if prior:
   oid=prior['record']['output_id'];assert oid in known and known[oid]['output_words']==prior['record']['words'];basis=[collect.combine(basis,solve(prior['basis_to_reference'],1<<j))for j in range(12)];words=prior['record']['words'];scheme='explicit-prior-output-basis-v1'
  else:oid='FQ12L31-'+group['class_label'];scheme='finite-alternating-sector-through31-explicit-basis-v1'
  byindex[idx]=dict(group=group,rep=rep,oid=oid,basis=basis,words=words,prior=bool(prior),scheme=scheme);groups.append(group)
 pending=[];rawhash=hashlib.sha256();fallbacks=[]
 with (work/'classes.jsonl').open('ab')as output,RAWPATH.open('rb')as raw:
  for idx,line in enumerate(raw):
   rawhash.update(line)
   if idx not in byindex:continue
   item=byindex[idx];row=json.loads(line);assert row['logical_rows']==item['rep']['record']['physical_rows']and row['intrinsic_k']==12
   count=sum(m['record']['kind']=='physical'for m in item['group']['members']);record=dict(row,kind='output_class',output_id=item['oid'],output_words=item['words'],canonicalization=item['scheme'],N=13,w=13,representative_raw_index=idx,physical_occurrences=count,dominated_by_prior_n28=item['prior'],basis_in_logical_rows=item['basis']);encoded=encode(record);offset=output.tell();output.write(encoded);key=b'F'+bytes.fromhex(item['group']['class_label']);db.execute('INSERT INTO classes VALUES (?,?,?,?,?,?,?)',(item['oid'],key,idx,count,int(item['prior']),offset,len(encoded)));pending.append(' '.join(map(str,[idx,*row['logical_rows'],*item['basis'],*item['words']]))+'\n');counts['classes']+=1;counts['prior_classes'if item['prior']else'new_classes']+=1;counts['physical']+=count;fallbacks.append(dict(class_label=item['group']['class_label'],output_id=item['oid'],representative_raw_index=idx,physical_occurrences=count,dominated_by_prior_n28=item['prior']))
 assert rawhash.hexdigest()==RAW;result=subprocess.run([str(native.resolve())],input=''.join(pending).encode(),capture_output=True,timeout=120,check=True);assert result.stdout==f'{len(pending)}\n'.encode();db.commit();assert counts['physical']==3852572
 assert db.execute('SELECT count(*),sum(occurrences),sum(dominated) FROM classes').fetchone()==(counts['classes'],3852572,counts['prior_classes']);db.close()
 evidence.update({str(equivalence.resolve().relative_to(D)):expected_equivalence,str((H/'degenerate12-shortening.json').relative_to(D)):SHORT})
 identity=dict(schema='d2-unit30-alternating12-streamed-identity-v1',intrinsic_dimension=12,maximum_input_length=31,alternating_only=True,classes_file='classes.jsonl',classes_sha256=sha(work/'classes.jsonl'),index_file='index.sqlite',index_sha256=sha(work/'index.sqlite'),classes=counts['classes'],prior_classes=counts['prior_classes'],new_classes=counts['new_classes'],normalizer_source_sha256='79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc',finite_residual_equivalence_sha256=expected_equivalence,prior_registry_reuse_sha256=REUSE,finite_classes=fallbacks,revision_rule='Preserve all primary IDs and coefficient tensors. NQ12 IDs are global exact bounded-normalizer keys. FQ12L31 IDs are finite only for alternating intrinsic12 outputs through31; larger-cutoff use requires an explicit alias or independently proved scope extension. Future original graph aliases may be added only with explicit invertible-basis replay. Nonalternating outputs use a separate sector.')
 (work/'identity.json').write_bytes(encode(identity));width=dict(schema='d2-unit30-q12-shared-exact-width-v1',N=13,w=13,column_order=list(range(1,31)),physical_logical_dimension=12,check_rows=[(1<<30)-1],proof_sha256=sha(H/'Q12_SCOPE31.md'),reason='Full row rank13 and self-orthogonality exclude every weight-one word; before the last column prefix rank13 and suffix check rank1 force width13. All cuts have width<=13. Matrix rows and this shared order reconstruct every schedule.');(work/'width-certificate.json').write_bytes(encode(width))
 receipt=dict(schema='d2-unit30-alternating12-streamed-pareto-task-v1',task=packet['task'],domain_sha256=DOMAIN,index_manifest_sha256=INDEX,maximum_input_length=31,alternating_only=True,task_complete_for_pareto=True,full_isotropic_census_claimed=False,projective_census=base['projective_census'],raw_sha256=RAW,identity_sha256=sha(work/'identity.json'),width_certificate_sha256=sha(work/'width-certificate.json'),bounded_stage_sha256=sha(work/'bounded-stage.json'),class_file_sha256=identity['classes_sha256'],index_sha256=identity['index_sha256'],coverage=dict(counts,nondegenerate_physical=3852572,degenerate_strictly_dominated_through28=2253,finite_classes=len(fallbacks)),evidence=evidence)
 (work/'unit12-pareto-task.json').write_bytes(encode(receipt));(work/'preparation.json').write_bytes(encode(dict(passed=True,counts=dict(counts),identity_sha256=sha(work/'identity.json'),receipt_sha256=sha(work/'unit12-pareto-task.json'))));work.rename(destination);print(json.dumps(dict(stage='complete',**counts,receipt_sha256=sha(destination/'unit12-pareto-task.json'))))

def main():
 p=argparse.ArgumentParser();p.add_argument('stage',choices=['bounded','finish']);p.add_argument('destination',type=pathlib.Path);p.add_argument('--equivalence',type=pathlib.Path);p.add_argument('--equivalence-sha256');a=p.parse_args();assert __debug__
 if a.stage=='bounded':bounded(a.destination)
 else:assert a.equivalence and a.equivalence_sha256;finish(a.destination,a.equivalence,a.equivalence_sha256)
if __name__=='__main__':main()
