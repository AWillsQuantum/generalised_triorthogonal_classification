"""Publish the exact unit28/k12 output sector with explicit Pareto-only radical exclusion."""
import collections,hashlib,json,pathlib,sqlite3,sys
import collect
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[2]
sys.path.insert(0,str(D2.parent/'research/verification'));from width import schedule

def sha(p):return collect.sha(p)
def read(p):return collect.read(p)
def solve(basis,v):
 piv={}
 for i,x in enumerate(basis):
  label=1<<i
  while x:
   b=(x&-x).bit_length()-1
   if b not in piv:piv[b]=(x,label);break
   y,z=piv[b];x^=y;label^=z
 out=0
 while v:
  b=(v&-v).bit_length()-1;y,z=piv[b];v^=y;out^=z
 return out

def main():
 destination=pathlib.Path(sys.argv[1]);assert not destination.exists()
 corpus=D2/'staging/unit-mid-input-2d91eda77bdcf283';manifest=read(corpus/'manifest.json');level=manifest['levels']['12'];rawpath=D2/level['raw_path'];assert sha(rawpath)==level['raw_sha256']
 raw=[json.loads(line) for line in rawpath.open()];census=raw.pop();assert census==level['census'] and len(raw)==4366
 auditdir=H/'q11-q12-registry-audit';audit=read(auditdir/'audit.json');assert audit['passed'] and audit['levels']['12']['physical']==4366 and audit['levels']['12']['bounded']==4314 and audit['input_manifest_sha256']==sha(corpus/'manifest.json')
 assert sha(auditdir/'classes.sqlite')==audit['database_sha256'];db=sqlite3.connect('file:'+str(auditdir/'classes.sqlite')+'?mode=ro',uri=True)
 for k in ('registry-part00','registry-part01','registry-part02','registry-part03',*level['part_tags']):assert k in audit['parts']
 theorempath=D2/'verification/alternating_reduction/forced-pair-controls.json';theorem=read(theorempath);assert theorem['status']=='PASS' and theorem['exact_distance']==2
 for f,h in theorem['evidence'].items():assert sha(D2/f)==h
 omission=theorem['unit_degenerate']['q12-raw.jsonl'];assert omission['raw_sha256']==sha(rawpath) and omission['witnesses']==85 and all(int(n)<=26 for n in omission['length_counts'])
 baseline=D2/'results/through27-certification.json';assert baseline.exists()
 legacy=H/'legacy-anchor-import-verified';la=read(legacy/'audit.json');assert la['passed'] and sha(legacy/'q12-anchors.jsonl')==la['levels']['12']['file_sha256']
 anchors={v['index']:v for v in map(json.loads,(legacy/'q12-anchors.jsonl').open())}
 targetdir=D2/'results/perlmutter/unit-mid-fallback-812f9bd32c3f6275';targets=read(targetdir/'receipt.json');assert targets['complete']
 targetinputs=D2/'staging/unit-mid-fallback-812f9bd32c3f6275/fallback-targets.json';assert targets['identity']['input_sha256']==sha(targetinputs)
 build=H/'legacy-builds/perlmutter/tensor-worker-length31.build.json';b=read(build);assert targets['identity']['binary_sha256']==b['binary_sha256']==sha(build.with_name('tensor-worker-length31')) and targets['identity']['build_sha256']==sha(build)
 for f,h in b['inputs']['sources'].items():assert sha(D2.parent/f)==h
 for v in targets['results']:
  p=targetdir/f'{v["index"]}.json';assert sha(p)==v['sha256'];doc=read(p);assert doc['identity']==targets['identity'] and doc['raw']==raw[v['index']]
  result=doc['result'];q=doc['raw']['intrinsic_k'];assert q==12 and result['canonicalization']=='line-product-graph-v2'
  basis=result['witness']['basis_in_logical_rows'];assert collect.rank(basis)==12 and collect.physical_words([collect.combine(raw[v['index']]['logical_rows'],u) for u in basis])==result['output_words']
  oid='GQ12_'+''.join(f'{w:016x}' for w in result['output_words']);anchors[v['index']]=dict(index=v['index'],q=12,output_id=oid,result=result)
 normal={}
 for tag in level['part_tags']:
  folder=D2/'results/perlmutter/unit-mid-4493b9b8d6ae1cb3'/tag
  assert sha(folder/'receipt.json')==audit['parts_evidence'][tag]['receipt_sha256'] and sha(folder/'answers.jsonl')==audit['parts_evidence'][tag]['answer_sha256']
  for line in (folder/'answers.jsonl').open():
   v=json.loads(line);normal[v['index']]=v
 assert set(normal)==set(range(4366))
 registry={key:dict(output_id=oid,output_words=json.loads(words),legacy_to_normal=json.loads(basis)) for oid,key,words,basis in db.execute('select id,key,words,basis from registry where q=12 and bounded=1')}
 assert db.execute('select count(*) from registry where q=12 and bounded=0').fetchone()[0]==0
 groups=collections.defaultdict(list);degenerate=[]
 for i,r in enumerate(raw):
  if r['intrinsic_k']<12:degenerate.append(i);continue
  v=normal[i]['normalization'];assert v['q']==12
  if v['bounded']:label='bounded-'+''.join(f'{w:016x}' for w in v['words'])
  else:assert i in anchors;label='fallback-'+anchors[i]['output_id']
  groups[label].append(i)
 assert len(degenerate)==85 and sum(map(len,groups.values()))==4281
 classes={};candidates=[];basis_witnesses={};seen={}
 for label,indices in sorted(groups.items()):
  existing=[i for i in indices if i in anchors];aliases={anchors[i]['output_id'] for i in existing};assert len(aliases)<=1
  first=indices[0]
  if label.startswith('bounded-'):
   norm=normal[first]['normalization'];key=collect.key(12,norm['words']);known=registry.get(key)
   if known:
    oid=known['output_id'];assert not aliases or aliases=={oid};words=known['output_words'];rep=existing[0] if existing else first
    if existing:basis=anchors[rep]['result']['witness']['basis_in_logical_rows']
    else:basis=[collect.combine(normal[rep]['normalization']['basis'],solve(known['legacy_to_normal'],1<<j)) for j in range(12)]
    scheme='line-product-graph-v2'
   elif existing:
    rep=existing[0];oid=anchors[rep]['output_id'];words=anchors[rep]['result']['output_words'];basis=anchors[rep]['result']['witness']['basis_in_logical_rows'];scheme='line-product-graph-v2'
   else:
    rep=first;oid='NQ12_'+''.join(f'{w:016x}' for w in norm['words']);words=norm['words'];basis=norm['basis'];scheme='intrinsic-spanning-graph-1024-v1'
  else:
   rep=first;oid=anchors[rep]['output_id'];words=anchors[rep]['result']['output_words'];basis=anchors[rep]['result']['witness']['basis_in_logical_rows'];scheme='line-product-graph-v2'
  assert oid not in seen;seen[oid]=label
  rows=raw[rep]['logical_rows'];assert collect.rank(basis)==12 and collect.physical_words([collect.combine(rows,x) for x in basis])==words
  matrix=[format(v,'028b')[::-1] for v in rows+raw[rep]['check_rows']];timing=schedule(matrix,12,list(range(1,29)))
  candidate=dict(raw[rep],kind='candidate',output_id=oid,output_words=words,canonicalization=scheme,N=13,w=13,generator_matrix_rows=matrix,schedule=timing)
  candidates.append(candidate);basis_witnesses[oid]=basis
  classes[label]=dict(output_id=oid,output_words=words,canonicalization=scheme,physical_indices=indices,representative_index=rep,legacy_aliases=sorted(aliases))
 identity=dict(schema='d2-unit-mid-q12-output-identity-v1',intrinsic_dimension=12,normalizer_source_sha256=manifest['normalizer_source_sha256'],input_manifest_sha256=sha(corpus/'manifest.json'),prior_frontier_sha256=manifest['through28_frontier_sha256'],prior_registry_sha256=manifest['registry_sha256'],normalization_audit_sha256=sha(auditdir/'audit.json'),classes=classes,scope='Globally exact intrinsic12 equivalence: bounded invariant graph keys or original canonical line-graph keys. The branches are GL invariant and disjoint. Prior IDs remain primary; new NQ12 IDs may acquire legacy aliases but never change primary ID.',revision_rule='Normalize future intrinsic12 tensors with the pinned normalizer; translate bounded keys through this manifest before creating IDs. Unbounded tensors use the original line-product-graph-v2 key. Keep intrinsic13 finite-sector scope separately.')
 destination.mkdir();(destination/'identity.json').write_bytes(collect.encode(identity))
 receipt=dict(schema='d2-unit-mid-pareto-task-v1',task=level['task'],domain_sha256=manifest['domain_sha256'],task_complete_for_pareto=True,full_physical_census_claimed=False,projective_census=census,raw_sha256=sha(rawpath),normalization_audit_sha256=sha(auditdir/'audit.json'),identity_sha256=sha(destination/'identity.json'),candidates=candidates,basis_witnesses=basis_witnesses,coverage=dict(nondegenerate_physical_candidates=4281,exact_output_classes=len(classes),degenerate_indices=degenerate,degenerate_strictly_dominated_through26=True,dominance_theorem_sha256=sha(theorempath),through27_certification_sha256=sha(baseline)),evidence=dict(legacy_import_sha256=sha(legacy/'audit.json'),targeted_native_receipt_sha256=sha(targetdir/'receipt.json'),targeted_native_build_sha256=sha(build),preparer_sha256=sha(__file__),parity_replayer_sha256=sha(H/'collect.py'),schedule_source_sha256=sha(D2.parent/'research/verification/width.py')))
 (destination/'unit12-pareto-task.json').write_bytes(collect.encode(receipt));summary=dict(passed=True,physical=4366,strictly_dominated_degenerate=85,nondegenerate=4281,classes=len(classes),new_normalized_ids=sum(c['output_id'].startswith('NQ') for c in candidates),bounded_classes=sum(k.startswith('bounded-') for k in classes),fallback_classes=sum(k.startswith('fallback-') for k in classes),identity_sha256=sha(destination/'identity.json'),receipt_sha256=sha(destination/'unit12-pareto-task.json'))
 (destination/'preparation.json').write_bytes(collect.encode(summary));print(json.dumps(summary))
if __name__=='__main__':main()
