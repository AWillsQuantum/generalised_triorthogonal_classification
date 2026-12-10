"""Exact Pareto-only receipts for the remaining unit28 physical dimensions10 and11."""
import argparse,collections,json,pathlib,sqlite3,sys
import collect
from prepare_q12 import solve
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[2]
sys.path.insert(0,str(D2.parent/'research/verification'));from width import schedule
sha=collect.sha;read=collect.read
PIN='2d91eda77bdcf2834aab431cf10976de4deb0cd6cd8f8be109a216512f8c77ec'
def main():
 p=argparse.ArgumentParser();p.add_argument('k',type=int,choices=(10,11));p.add_argument('audit',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--targets',type=pathlib.Path)
 a=p.parse_args();k=a.k;assert not a.output.exists();corpus=D2/'staging/unit-mid-input-2d91eda77bdcf283';assert sha(corpus/'manifest.json')==PIN
 manifest=read(corpus/'manifest.json');level=manifest['levels'][str(k)];rawpath=D2/level['raw_path'];assert sha(rawpath)==level['raw_sha256']
 raw=[json.loads(line) for line in rawpath.open()];census=raw.pop();assert census==level['census'] and len(raw)==census['nonzero_representatives']
 audit=read(a.audit/'audit.json');assert audit['passed'] and audit['input_manifest_sha256']==PIN and audit['levels'][str(k)]['physical']==len(raw)
 for tag in ('registry-part00','registry-part01','registry-part02','registry-part03',*level['part_tags']):assert tag in audit['parts']
 assert sha(a.audit/'classes.sqlite')==audit['database_sha256'];db=sqlite3.connect('file:'+str((a.audit/'classes.sqlite').resolve())+'?mode=ro',uri=True)
 theorempath=D2/'verification/alternating_reduction/forced-pair-controls.json';theorem=read(theorempath);assert theorem['status']=='PASS' and theorem['exact_distance']==2
 for f,h in theorem['evidence'].items():assert sha(D2/f)==h
 omission=theorem['unit_degenerate'][f'q{k}-raw.jsonl'];assert omission['raw_sha256']==sha(rawpath) and all(int(n)<=26 for n in omission['length_counts'])
 anchors={};evidence={};legacy=H/'legacy-anchor-import-verified'
 if k==11:
  la=read(legacy/'audit.json');assert la['passed'] and la['levels']['11']['raw_sha256']==sha(rawpath) and sha(legacy/'q11-anchors.jsonl')==la['levels']['11']['file_sha256']
  anchors={v['index']:v for v in map(json.loads,(legacy/'q11-anchors.jsonl').open())};evidence['legacy_import_sha256']=sha(legacy/'audit.json')
  assert a.targets is not None
  targetinputs=D2/'staging/unit-mid-fallback11-1f0e979404fbd688/fallback-q11-targets.json';ti=read(targetinputs);assert ti['raw_sha256']==sha(rawpath)
  identity=read(a.targets/'inputs.json');assert identity['input_sha256']==sha(targetinputs)
  source=D2/'staging/unit-mid-fallback11-1f0e979404fbd688';sm=read(source/'manifest.json')
  for f,h in sm.items():assert sha(source/f)==h
  assert identity['driver_sha256']==sm['fallback_batch.py'] and identity['cleanup_sha256']==sm['process_control.py']
  build=H/'legacy-builds/perlmutter/tensor-worker-length31.build.json';b=read(build)
  assert identity['binary_sha256']==b['binary_sha256']==sha(build.with_name('tensor-worker-length31')) and identity['build_sha256']==sha(build)
  for f,h in b['inputs']['sources'].items():assert sha(D2.parent/f)==h
  targethashes={}
  for v in ti['records']:
   i=v['index'];path=a.targets/f'{i}.json';doc=read(path);assert doc['index']==i and doc['raw']==v['raw']==raw[i] and doc['identity']==identity
   result=doc['result'];assert result['intrinsic_k']==11 and result['canonicalization']=='pairing-product-graph-v1'
   basis=result['witness']['basis_in_logical_rows'];assert len(basis)==collect.rank(basis)==11 and all(0<x<2048 for x in basis)
   assert collect.physical_words([collect.combine(raw[i]['logical_rows'],v) for v in basis])==result['output_words']
   oid='GQ11_'+''.join(f'{w:016x}' for w in result['output_words']);anchors[i]=dict(index=i,q=11,output_id=oid,result=result);targethashes[str(i)]=sha(path)
  execution=a.targets/'locked-execution-62910019.json'
  if execution.exists():
   runtime=read(execution);wrapper=D2/'staging/unit-mid-locked-54fa3897298afc01'
   assert runtime['complete'] and runtime['wrapped_driver_sha256']==identity['driver_sha256'] and runtime['input_sha256']==sha(targetinputs)
   assert runtime['wrapper_sha256']==sha(wrapper/'resume_locked.py')
   assert runtime['canonical_execution_receipt_sha256']==sha(a.targets/'execution-62910019.json')
   evidence['scheduling_wrapper']=dict(execution_sha256=sha(execution),source_manifest_sha256=sha(wrapper/'manifest.json'),wrapper_sha256=sha(wrapper/'resume_locked.py'))
  evidence.update(targeted_input_sha256=sha(targetinputs),targeted_driver_manifest_sha256=sha(source/'manifest.json'),targeted_build_sha256=sha(build),targeted_files=targethashes)
 normal={}
 for tag in level['part_tags']:
  folder=D2/'results/perlmutter/unit-mid-4493b9b8d6ae1cb3'/tag
  assert sha(folder/'receipt.json')==audit['parts_evidence'][tag]['receipt_sha256'] and sha(folder/'answers.jsonl')==audit['parts_evidence'][tag]['answer_sha256']
  for line in (folder/'answers.jsonl').open():
   v=json.loads(line);assert v['index'] not in normal;normal[v['index']]=v
 assert set(normal)==set(range(len(raw)))
 registry={key:dict(output_id=oid,output_words=json.loads(words),legacy_to_normal=json.loads(basis)) for oid,key,words,basis in db.execute('select id,key,words,basis from registry where q=? and bounded=1',(k,))}
 fallback_known={oid for (oid,) in db.execute('select id from registry where q=? and bounded=0',(k,))}
 groups=collections.defaultdict(list);degenerate=[]
 for i,r in enumerate(raw):
  if r['intrinsic_k']<k:degenerate.append(i);continue
  v=normal[i]['normalization'];assert v['q']==k and normal[i]['quotient_basis_in_logical_rows']==[1<<j for j in range(k)]
  if v['bounded']:label='bounded-'+''.join(f'{w:016x}' for w in v['words'])
  else:assert k==11 and i in anchors;label='fallback-'+anchors[i]['output_id']
  groups[label].append(i)
 assert len(degenerate)==omission['witnesses'] and sum(map(len,groups.values()))+len(degenerate)==len(raw)
 classes={};candidates=[];basis_witnesses={};seen=set()
 for label,indices in sorted(groups.items()):
  existing=[i for i in indices if i in anchors];aliases={anchors[i]['output_id'] for i in existing};assert len(aliases)<=1
  first=indices[0]
  if label.startswith('bounded-'):
   norm=normal[first]['normalization'];known=registry.get(collect.key(k,norm['words']))
   if known:
    oid=known['output_id'];assert not aliases or aliases=={oid};words=known['output_words'];rep=existing[0] if existing else first
    basis=anchors[rep]['result']['witness']['basis_in_logical_rows'] if existing else [collect.combine(normal[rep]['normalization']['basis'],solve(known['legacy_to_normal'],1<<j)) for j in range(k)]
    scheme='pairing-product-graph-v1'
   elif existing:
    rep=existing[0];oid=anchors[rep]['output_id'];words=anchors[rep]['result']['output_words'];basis=anchors[rep]['result']['witness']['basis_in_logical_rows'];scheme='pairing-product-graph-v1'
   else:
    rep=first;oid=f'NQ{k}_'+''.join(f'{w:016x}' for w in norm['words']);words=norm['words'];basis=norm['basis'];scheme='intrinsic-spanning-graph-1024-v1'
  else:
   rep=first;oid=anchors[rep]['output_id'];words=anchors[rep]['result']['output_words'];basis=anchors[rep]['result']['witness']['basis_in_logical_rows'];scheme='pairing-product-graph-v1'
  assert oid not in seen;seen.add(oid);rows=raw[rep]['logical_rows'];assert len(basis)==collect.rank(basis)==k and all(0<x<1<<k for x in basis)
  assert collect.physical_words([collect.combine(rows,x) for x in basis])==words
  matrix=[format(v,'028b')[::-1] for v in rows+raw[rep]['check_rows']];timing=schedule(matrix,k,list(range(1,29)))
  candidates.append(dict(raw[rep],kind='candidate',output_id=oid,output_words=words,canonicalization=scheme,N=k+1,w=k+1,generator_matrix_rows=matrix,schedule=timing));basis_witnesses[oid]=basis
  classes[label]=dict(output_id=oid,output_words=words,canonicalization=scheme,physical_indices=indices,representative_index=rep,legacy_aliases=sorted(aliases))
 identity=dict(schema='d2-unit-mid-output-identity-v1',intrinsic_dimension=k,normalizer_source_sha256=manifest['normalizer_source_sha256'],input_manifest_sha256=PIN,prior_frontier_sha256=manifest['through28_frontier_sha256'],prior_registry_sha256=manifest['registry_sha256'],normalization_audit_sha256=sha(a.audit/'audit.json'),classes=classes,known_fallback_ids=sorted(fallback_known),scope=f'Globally exact intrinsic{k} equivalence: bounded invariant graph keys or original canonical pairing-graph keys. The branches are GL invariant and disjoint. Prior IDs remain primary; new NQ IDs may acquire aliases but never change primary ID.',revision_rule='Normalize future tensors with the pinned normalizer; translate bounded keys through this manifest before creating IDs. Unbounded tensors retain the original pairing-product-graph-v1 key. Intrinsic13 finite-sector scope remains separate.')
 a.output.mkdir();(a.output/'identity.json').write_bytes(collect.encode(identity))
 evidence.update(preparer_sha256=sha(__file__),linear_solver_source_sha256=sha(H/'prepare_q12.py'),parity_replayer_sha256=sha(H/'collect.py'),schedule_source_sha256=sha(D2.parent/'research/verification/width.py'))
 receipt=dict(schema='d2-unit-mid-pareto-task-v1',task=level['task'],domain_sha256=manifest['domain_sha256'],task_complete_for_pareto=True,full_physical_census_claimed=False,projective_census=census,raw_sha256=sha(rawpath),normalization_audit_sha256=sha(a.audit/'audit.json'),identity_sha256=sha(a.output/'identity.json'),candidates=candidates,basis_witnesses=basis_witnesses,coverage=dict(nondegenerate_physical_candidates=sum(map(len,groups.values())),exact_output_classes=len(classes),degenerate_indices=degenerate,degenerate_strictly_dominated_through26=True,dominance_theorem_sha256=sha(theorempath),through27_certification_sha256=sha(D2/'results/through27-certification.json')),evidence=evidence)
 (a.output/f'unit{k}-pareto-task.json').write_bytes(collect.encode(receipt));summary=dict(passed=True,physical=len(raw),strictly_dominated_degenerate=len(degenerate),nondegenerate=sum(map(len,groups.values())),classes=len(classes),new_normalized_ids=sum(v['output_id'].startswith('NQ') for v in candidates),bounded_classes=sum(x.startswith('bounded-') for x in classes),fallback_classes=sum(x.startswith('fallback-') for x in classes),identity_sha256=sha(a.output/'identity.json'),receipt_sha256=sha(a.output/f'unit{k}-pareto-task.json'))
 (a.output/'preparation.json').write_bytes(collect.encode(summary));print(json.dumps(summary))
if __name__=='__main__':main()
