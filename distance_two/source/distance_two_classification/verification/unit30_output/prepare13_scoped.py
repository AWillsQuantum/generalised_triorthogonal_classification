"""Prepare an exact through30 intrinsic13 unit sector with explicit finite ties.

This is a new receipt schema. It never fabricates a full isotropic census and
must be independently audited before any frontier merger admits it.
"""
import argparse,collections,json,pathlib,sqlite3,sys
import collect
import algebra
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
sys.path.insert(0,str(D/'baseline/indexed_domain'))
from domain import Domain
from json_stream import object_events
sys.path.insert(0,str(D.parent/'research/verification'))
from width import schedule
sha=collect.sha;read=collect.read;encode=collect.encode
DOMAIN='a3f3dd90104ca08b9f23b13a7a1b3a62474d7b2dc4020415df8564c8bb766b99'
INDEX='13fb38d303aec5b49b10207648f59d93f511e3e2798de6e2be9a61a8bc5fe55d'
RAW='4374127815240b6cd7944d821ee382418048fa3e71cf0830854bcf386fa7a838'
PRIOR='d2213fe11e54038d9c029d8447f60122570f26c1564d1d6c7f9846b02376eab7'
BRIDGE='011d19d0ce3321168029b9f15deb31ffdbed9ee42ebab6b8b46ee69ebabec9ae'
SHORT='078e2ee49e105a3a0a03706aec35497141f7d0af599e1efb7553485a6791884f'

def solve(rows,target):
 pivots={}
 for j,value in enumerate(rows):
  coeff=1<<j
  while value:
   bit=(value&-value).bit_length()-1
   if bit not in pivots:pivots[bit]=(value,coeff);break
   row,c=pivots[bit];value^=row;coeff^=c
 result=0
 while target:
  bit=(target&-target).bit_length()-1;row,c=pivots[bit];target^=row;result^=c
 return result

def checked_normalization(folder,results,expected_input):
 audit=read(folder/'audit.json');assert audit['passed'] and audit['complete_normalization_coverage'] and audit['input_manifest_sha256']==expected_input
 assert sha(folder/'classes.sqlite')==audit['database_sha256'] and sha(folder/'fallbacks.json')==audit['fallbacks_sha256']
 physical={};registry={}
 for tag,evidence in audit['parts_evidence'].items():
  part=results/tag;assert sha(part/'receipt.json')==evidence['receipt_sha256'] and sha(part/'answers.jsonl')==evidence['answer_sha256']
  for line in (part/'answers.jsonl').open():
   value=json.loads(line);target=registry if tag.startswith('registry-') else physical
   assert value['index'] not in target;target[value['index']]=value
 return audit,physical,registry

def main():
 p=argparse.ArgumentParser();p.add_argument('destination',type=pathlib.Path);p.add_argument('--targets',type=pathlib.Path,required=True);a=p.parse_args()
 assert __debug__ and not a.destination.exists()
 base_manifest=read(H/'input13/manifest.json');extension_manifest=read(H/'input13-cap2048/manifest.json')
 assert sha(H/'input13/manifest.json')=='b905fc30704a93b0ab20251eb925aa8633f0e4a8355df2c29991a11305aac085'
 assert sha(H/'input13-cap2048/manifest.json')=='7303b06650e7658d1b4393778a568adebb4cfff4ae67ae52f2678a7a84eefaa7'
 rawpath=D/base_manifest['raw_path'];assert sha(rawpath)==RAW==base_manifest['raw_sha256']
 raw=list(map(json.loads,rawpath.open()));census=raw.pop();assert census==base_manifest['census'] and len(raw)==45502
 ancestry=D/'verification/projective_stream/n30-q13-audit.json';assert sha(ancestry)==base_manifest['ancestry_audit_sha256']
 with Domain(D/'baseline/indexed_domain/validation30',expected_domain_sha256=DOMAIN,expected_index_manifest_sha256=INDEX) as domain:packet=domain.packet(12)
 task=packet['task'];assert (task['n'],task['r'],task['k'],task['check_rows'])==(30,1,13,[(1<<30)-1])
 priorpath=D/'results/unit-high28-v1/identity.json';assert sha(priorpath)==PRIOR;prior=read(priorpath)
 bridgepath=H/'prior13-global-aliases.json';assert sha(bridgepath)==BRIDGE;bridge=read(bridgepath);assert bridge['passed'] and bridge['prior_identity_sha256']==PRIOR
 for path,h in bridge['legacy_witness_files'].items():assert sha(D/path)==h
 previous={x['output_id']:x for x in prior['classes'].values()};assert set(previous)==set(bridge['classes']) and len(previous)==135
 for oid,v in bridge['classes'].items():
  assert previous[oid]['output_words']==v['primary_words'] and collect.rank(v['basis_primary_to_legacy'])==13
  assert algebra.image(13,v['primary_words'],v['basis_primary_to_legacy'])==v['legacy_words']
 certpath=D/'results/through29-certification.json';cert=read(certpath);assert cert['status']=='PASS' and cert['maximum_input_length']==29 and cert['complete_within_scope']
 frontierpath=D/'results/frontier-through29.json';assert sha(frontierpath)==cert['evidence']['results/frontier-through29.json']
 prior_witnesses={}
 for kind,key,v in object_events(frontierpath):
  if kind=='item' and key=='protocols' and v['intrinsic_k']==13:prior_witnesses[v['output_id']]=v
 assert set(prior_witnesses)==set(previous)
 assert all(v['n']<=28 and v['N']==v['w']==14 for v in prior_witnesses.values())
 shortpath=H/'degenerate13-shortening-v2.json';assert sha(shortpath)==SHORT;short=read(shortpath);assert short['passed'] and short['raw_sha256']==RAW
 omitted={i for i,v in enumerate(raw) if v['intrinsic_k']<13};assert omitted==set(map(int,short['witnesses'])) and len(omitted)==192
 for i,w in short['witnesses'].items():assert w['n']<=28 and w['N']==w['w']==raw[int(i)]['intrinsic_k']+1<14
 base,normal,reg=checked_normalization(H/'full13-normalization-audit',D/'results/perlmutter/unit30-normalization-796d1c76d33b39c8',sha(H/'input13/manifest.json'))
 extension,extra,reg_extra=checked_normalization(H/'cap2048-normalization-audit',D/'results/perlmutter/unit30-normalization-f259eeded0560bd1',sha(H/'input13-cap2048/manifest.json'))
 assert len(normal)==45502 and set(normal)==set(range(45502))
 assert set(extra)=={i for i,v in normal.items() if not v['normalization']['bounded']}
 assert set(reg_extra)=={i for i,v in reg.items() if not v['normalization']['bounded']}
 normal.update(extra);reg.update(reg_extra)
 registry_records=list(map(json.loads,(H/'input13/registry-part00.jsonl').open()));assert {v['index'] for v in registry_records}==set(reg)
 known={};known_legacy={}
 for record in registry_records:
  oid=record['output_id'];answer=reg[record['index']]['normalization'];assert oid in previous and record['words']==previous[oid]['output_words']
  alias=bridge['classes'][oid]['legacy_id'];assert alias not in known_legacy;known_legacy[alias]=oid
  if answer['bounded']:
   key=tuple(answer['words']);assert key not in known;known[key]=dict(output_id=oid,words=record['words'],basis=answer['basis'])
 assert len(known)==131
 imported=H/'legacy-anchor-import-final';import_audit=read(imported/'audit.json');assert import_audit['passed'] and import_audit['levels']['13']['raw_sha256']==RAW
 assert sha(imported/'q13-anchors.jsonl')==import_audit['levels']['13']['file_sha256']
 anchors={v['index']:v for v in map(json.loads,(imported/'q13-anchors.jsonl').open())}
 target_source=D/'staging/unit30-legacy13-9d479ed48b4c7c04';source_manifest=read(target_source/'manifest.json')
 for name,h in source_manifest.items():assert sha(target_source/name)==h
 targets=read(target_source/'fallback13-targets.json');assert targets['raw_sha256']==RAW and len(targets['records'])==36
 target_identity=read(a.targets/'inputs.json');assert target_identity['input_sha256']==sha(target_source/'fallback13-targets.json') and target_identity['driver_sha256']==source_manifest['legacy_fallback.py'] and target_identity['cleanup_sha256']==source_manifest['process_control.py']
 buildpath=D/'verification/unit_mid/output/legacy-builds/perlmutter/tensor-worker-length31.build.json';build=read(buildpath)
 assert sha(buildpath)==target_identity['build_sha256'] and sha(buildpath.with_name('tensor-worker-length31'))==build['binary_sha256']==target_identity['binary_sha256']
 for path,h in build['inputs']['sources'].items():assert sha(D.parent/path)==h
 target_hashes={}
 for item in targets['records']:
  i=item['index'];path=a.targets/f'{i}.json'
  if not path.exists():continue
  v=read(path);assert v['identity']==target_identity and v['index']==i and v['raw']==item['raw']==raw[i]
  anchors[i]=dict(index=i,q=13,result=v['result'],output_id='GQ13_'+''.join(f'{x:016x}' for x in v['result']['output_words']));target_hashes[str(i)]=sha(path)
 for i,anchor in anchors.items():
  result=anchor['result'];q=raw[i]['intrinsic_k'];basis=result['witness']['basis_in_logical_rows']
  assert result['intrinsic_k']==q and collect.rank(basis)==len(basis)==q and all(0<x<8192 for x in basis)
  assert collect.physical_words([collect.combine(raw[i]['logical_rows'],b) for b in basis])==result['output_words']
  assert result['canonicalization']==('line-product-graph-v2' if q>=12 else 'pairing-product-graph-v1')
 equivalence_path=H/'fallback13-equivalence.json';equivalence=read(equivalence_path);assert sha(equivalence_path)=='37a19ff381e20e90c3e4215480d457f525bb3462b50e5be63eb4f69cd3599f64' and equivalence['passed']
 profile=read(H/'fallback13-descriptor-profile.json');assert len(equivalence['groups'])==13
 fallback_map={};fallback_groups={}
 for group in equivalence['groups']:
  descriptor=group['descriptor_sha256'];assert descriptor in profile['groups'];reference=group['reference'];members=group['members'];assert [v['record']for v in members]==profile['groups'][descriptor]
  for member in members:
   record=member['record'];basis=member['basis_to_reference'];assert len(basis)==collect.rank(basis)==13 and all(0<x<8192 for x in basis) and collect.abstract_image(13,record['words'],basis)==reference['words']
   if record['kind']=='physical':
    i=record['index'];assert collect.physical_words(raw[i]['logical_rows'])==record['words'] and not normal[i]['normalization']['bounded'];assert i not in fallback_map;fallback_map[i]=(descriptor,member)
   else:assert record['words']==previous[record['output_id']]['output_words']
  fallback_groups[descriptor]=group
 assert set(fallback_map)=={i for i in range(len(raw))if raw[i]['intrinsic_k']==13 and not normal[i]['normalization']['bounded']}
 groups=collections.defaultdict(list)
 for i,row in enumerate(raw):
  if i in omitted:continue
  n=normal[i]['normalization'];assert n['q']==13
  if n['bounded']:label='bounded-'+''.join(f'{x:016x}' for x in n['words'])
  else:label='finite-'+fallback_map[i][0]
  groups[label].append(i)
 classes={};candidates=[];witnesses={};seen={};aliases={};prior_dominated=[]
 for label,indices in sorted(groups.items()):
  existing=[i for i in indices if i in anchors];legacy_ids={anchors[i]['output_id'] for i in existing};assert len(legacy_ids)<=1
  first=indices[0];n=normal[first]['normalization'];known_entry=known.get(tuple(n['words'])) if n['bounded'] else None
  finite_group=fallback_groups[label.removeprefix('finite-')] if label.startswith('finite-') else None
  finite_prior=next((m for m in finite_group['members'] if m['record']['kind']=='prior'),None) if finite_group else None
  prior_id=known_entry['output_id'] if known_entry else finite_prior['record']['output_id'] if finite_prior else known_legacy.get(next(iter(legacy_ids),'UNAVAILABLE'))
  if prior_id:
   oid=prior_id;words=previous[oid]['output_words'];rep=first;scheme='explicit-global-prior-alias-v1'
   assert not legacy_ids or legacy_ids=={bridge['classes'][oid]['legacy_id']}
   if n['bounded']:
    assert known_entry is not None
    logical_basis=[collect.combine(normal[rep]['quotient_basis_in_logical_rows'],x) for x in n['basis']]
    basis=[collect.combine(logical_basis,solve(known_entry['basis'],1<<j)) for j in range(13)]
   else:
    assert finite_prior is not None;P=fallback_map[rep][1]['basis_to_reference'];A=finite_prior['basis_to_reference'];basis=[collect.combine(P,solve(A,1<<j))for j in range(13)]
   prior_dominated.extend(indices)
  elif existing:
   rep=existing[0];result=anchors[rep]['result'];oid=anchors[rep]['output_id'];words=result['output_words'];basis=result['witness']['basis_in_logical_rows'];scheme='line-product-graph-v2'
  elif not n['bounded']:
   rep=finite_group['reference']['index'];words=finite_group['reference']['words'];basis=[1<<j for j in range(13)];oid='FQ13L30-'+finite_group['descriptor_sha256'];scheme='finite-sector-explicit-isomorphism-v1'
  else:
   assert n['bounded'];rep=first;words=n['words'];oid='NQ13_'+''.join(f'{x:016x}' for x in words);basis=[collect.combine(normal[rep]['quotient_basis_in_logical_rows'],x) for x in n['basis']];scheme='intrinsic-spanning-graph-q13-cap2048-v1'
  assert oid not in seen;seen[oid]=label
  assert len(basis)==collect.rank(basis)==13 and all(0<x<8192 for x in basis)
  assert collect.physical_words([collect.combine(raw[rep]['logical_rows'],x) for x in basis])==words
  witnesses[oid]=basis
  for alias in legacy_ids:
   assert alias not in aliases or aliases[alias]==oid;aliases[alias]=oid
  if not prior_id:
   matrix=[format(v,'030b')[::-1] for v in raw[rep]['logical_rows']+raw[rep]['check_rows']];timing=schedule(matrix,13,list(range(1,31)));assert timing['width']==14
   candidates.append(dict(raw[rep],kind='candidate',output_id=oid,output_words=words,canonicalization=scheme,N=14,w=14,generator_matrix_rows=matrix,schedule=timing))
  classes[label]=dict(output_id=oid,output_words=words,canonicalization=scheme,physical_indices=indices,representative_index=rep,legacy_aliases=sorted(legacy_ids),dominated_by_prior_n28=bool(prior_id))
 assert sum(map(len,groups.values()))==45310 and not(set(omitted)&set(prior_dominated))
 identity=dict(schema='d2-unit30-scoped-intrinsic13-identity-v1',maximum_input_length=30,intrinsic_dimension=13,finite_equivalence_sha256=sha(equivalence_path),scope_proof_sha256=sha(H/'Q13_SCOPE30.md'),normalizer_source_sha256=extension_manifest['normalizer_source_sha256'],normalizer_cap=2048,base_normalizer_source_sha256=base_manifest['normalizer_source_sha256'],prior_identity_sha256=PRIOR,prior_global_alias_bridge_sha256=BRIDGE,legacy_aliases=aliases,classes=classes,scope='Exact intrinsic13 output equivalence through input length30. Bounded spanning-graph keys are global. In the invariant cap2048-unbounded branch, every complete finite descriptor bucket is resolved by explicit invertible basis maps; new FQ13L30 identifiers remain finite-scoped. Available original GQ13 aliases are global. Exactly the135prior labels have the pinned global alias bridge.',revision_rule='Preserve every primary ID and coefficient tensor. For any future legacy receipt, independently normalize its explicit intrinsic tensor with this pinned cap2048 algorithm, then use this bounded-key map or its full legacy key. New legacy aliases can be appended after explicit invertible-basis replay; they never create a second class or replace a primary ID. New FQ13L30 labels may not enter any larger-cutoff generic merge without an explicit alias or a newly proved complete scope extension. Prior finite labels not enumerated by the135-entry bridge remain finite.')
 evidence={str(x.relative_to(D)):sha(x) for x in [H/'input13/manifest.json',H/'input13-cap2048/manifest.json',H/'full13-normalization-audit/audit.json',H/'cap2048-normalization-audit/audit.json',H/'cap2048/audit.json',bridgepath,shortpath,priorpath,certpath,frontierpath,ancestry,imported/'audit.json',imported/'q13-anchors.jsonl',target_source/'manifest.json',target_source/'fallback13-targets.json',buildpath,H/'prepare13_scoped.py',equivalence_path,H/'fallback13-descriptor-profile.json',H/'Q13_SCOPE30.md',D/'verification/selfdual_descent/MAXIMUM_N.md',D/'verification/alternating_reduction/STRICT_EVEN.md',H/'collect.py',H/'algebra.py',D/'baseline/indexed_domain/domain.py',D/'baseline/indexed_domain/json_stream.py']}
 evidence[str((D.parent/'research/verification/width.py').relative_to(D.parent))]=sha(D.parent/'research/verification/width.py')
 a.destination.mkdir();(a.destination/'identity.json').write_bytes(encode(identity));(a.destination/'task.json').write_bytes(encode(packet))
 receipt=dict(schema='d2-unit30-scoped-intrinsic13-pareto-task-v1',maximum_input_length=30,task=task,domain_sha256=DOMAIN,index_manifest_sha256=INDEX,task_complete_for_pareto=True,full_isotropic_census_claimed=False,projective_census=census,raw_sha256=RAW,identity_sha256=sha(a.destination/'identity.json'),candidates=candidates,basis_witnesses=witnesses,coverage=dict(nondegenerate_physical=45310,exact_output_classes=len(classes),new_output_classes=len(candidates),degenerate_indices=sorted(omitted),degenerate_strictly_dominated_through28=True,prior_n28_dominated_indices=sorted(prior_dominated),prior_n28_classes=sum(v['dominated_by_prior_n28'] for v in classes.values()),width_exact_for_new_candidates=14),target_native_files=target_hashes,target_identity=target_identity,evidence=evidence)
 (a.destination/'unit13-pareto-task.json').write_bytes(encode(receipt));summary=dict(passed=True,physical=45502,degenerate_shortened=192,classes=len(classes),new_classes=len(candidates),prior_classes=receipt['coverage']['prior_n28_classes'],new_NQ13_ids=sum(v['output_id'].startswith('NQ13_') for v in candidates),fallback_classes=sum(x.startswith('finite-') for x in classes),new_finite_ids=sum(v['output_id'].startswith('FQ13L30-')for v in candidates),identity_sha256=sha(a.destination/'identity.json'),receipt_sha256=sha(a.destination/'unit13-pareto-task.json'))
 (a.destination/'preparation.json').write_bytes(encode(summary));print(json.dumps(summary))
if __name__=='__main__':main()
