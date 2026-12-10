"""Independently replay a compact level archive against its original raw ledger."""
import argparse,hashlib,json,subprocess,zipfile
from pathlib import Path
from common import helpers,packed,sha,source_hashes,value_hash,save
HERE=Path(__file__).resolve().parent

def verify(domain_path,campaign,task_index,helper_root,recompute_width=False,tensor=None):
 m=helpers(helper_root);domain=json.loads(domain_path.read_text());task=domain['tasks'][task_index]
 output=campaign/f'task-{task_index:06}-orbits.json';answer=json.loads(output.read_text());evidence=answer['grouping_evidence'];archive=campaign/evidence['archive_path']
 if sha(archive)!=evidence['archive_sha256']:raise ValueError('Evidence archive hash differs')
 with zipfile.ZipFile(archive) as z:
  names=z.namelist()
  if len(set(names))!=len(names) or set(names)!={'manifest.json','grouping.json','anchors.jsonl','widths.jsonl','group-build.json','tensor-build.json'}:raise ValueError('Unexpected archive entries')
  files={name:z.read(name) for name in names}
 hashes={name:hashlib.sha256(data).hexdigest() for name,data in files.items()}
 manifest=json.loads(files['manifest.json']);identity=manifest['inputs'];proof=json.loads(files['grouping.json'])
 if manifest['schema']!='d2-compact-grouped-evidence-v1' or hashes['manifest.json']!=evidence['manifest_sha256'] or manifest['members']!={k:v for k,v in hashes.items() if k!='manifest.json'}:raise ValueError('Evidence member hash mismatch')
 if identity['task']!=task or identity['domain_sha256']!=sha(domain_path) or sorted(identity['scientific_sources'].values())!=sorted(source_hashes(helper_root).values()):raise ValueError('Scientific inputs changed')
 level=campaign/evidence['raw_level_path'];receipt,records,census=m['prove_groups'].load_level(level)
 if level!=campaign/'raw-cache'/task['check_space_id']/f'q{task["k"]:02}.jsonl' or receipt['inputs']!=identity['raw_inputs'] or receipt['stdout_sha256']!=identity['raw_level_sha256'] or sha(level.with_suffix('.receipt.json'))!=identity['raw_receipt_sha256'] or evidence['raw_receipt_sha256']!=identity['raw_receipt_sha256']:raise ValueError('Raw provenance differs')
 for key in ('n','r','k','check_rows','check_space_id'):
  if task[key]!=receipt['inputs'][key]:raise ValueError('Task/raw mismatch')
 if receipt['inputs']['domain_sha256']!=sha(domain_path):raise ValueError('Raw domain differs')
 if proof['level_sha256']!=receipt['stdout_sha256'] or proof['receipt_sha256']!=identity['raw_receipt_sha256'] or proof['inputs']!=receipt['inputs'] or proof['replayer_sha256']!=sha(helper_root/'prove_groups.py') or hashes['grouping.json']!=evidence['grouping_sha256']:raise ValueError('Grouping proof inputs differ')
 if proof['worker_sha256']!=identity['binaries']['group']['binary_sha256'] or proof['cap']!=identity['cap']:raise ValueError('Grouping binary changed')
 for name in ['group','tensor']:
  build=json.loads(files[name+'-build.json'])
  if build['binary_sha256']!=identity['binaries'][name]['binary_sha256'] or hashes[name+'-build.json']!=identity['binaries'][name]['build_sha256']:raise ValueError('Build evidence differs')
 descriptors={a['index']:a for a in proof['anchors']};witnesses=proof['anchor_and_basis_in_physical_logicals']
 if len(descriptors)!=len(proof['anchors']) or len(witnesses)!=len(records) or proof['records']!=len(records) or manifest['candidates']!=len(records) or evidence['candidates']!=len(records) or manifest['anchors']!=len(descriptors) or evidence['anchors']!=len(descriptors):raise ValueError('Grouping cardinality differs')
 anchors_list=[json.loads(line) for line in files['anchors.jsonl'].splitlines()];anchors={v['index']:v for v in anchors_list}
 widths_list=[json.loads(line) for line in files['widths.jsonl'].splitlines()];widths={v['index']:v for v in widths_list}
 if len(anchors)!=len(anchors_list) or set(anchors)!=set(descriptors) or len(widths)!=len(widths_list) or set(widths)!=set(range(len(records))):raise ValueError('Anchor/width records incomplete')
 common=dict(tensor_worker_sha256=identity['binaries']['tensor']['binary_sha256'],tensor_build_sha256=identity['binaries']['tensor']['build_sha256'],level_sha256=receipt['stdout_sha256'],groups_sha256=hashes['grouping.json'])
 for index,cached in anchors.items():
  if cached['inputs']!=dict(common,index=index,logical_rows=records[index]['logical_rows']) or cached['result_sha256']!=value_hash(cached['result']):raise ValueError('Anchor identity differs')
  m['resolve_level'].validate_canonical(cached['result'],records[index]['intrinsic_k'])
  if tensor:
   if sha(tensor)!=common['tensor_worker_sha256']:raise ValueError('Replay tensor binary differs')
   actual=json.loads(subprocess.check_output([str(tensor.resolve()),str(records[index]['k']),*map(str,records[index]['logical_rows'])],text=True,timeout=7200))
   if actual!=cached['result']:raise ValueError('Recomputed anchor differs')
 candidates=[]
 for index,(raw,(anchor,basis)) in enumerate(zip(records,witnesses,strict=True)):
  if not 0<=anchor<=index or anchor not in descriptors or witnesses[anchor][0]!=anchor:raise ValueError('Invalid anchor reference')
  d=descriptors[anchor];m['prove_groups'].replay(raw,dict(grouped=True,q=d['intrinsic_k'],key=d['words'],basis_in_logical_rows=basis))
  n,k=raw['n'],raw['k'];rows=[format(v,f'0{n}b')[::-1] for v in raw['logical_rows']+raw['check_rows']]
  _,columns=m['resolve_level'].check_matrix(rows,k);distance,coefficient=m['resolve_level'].exact_distance_and_coefficient(columns,k)
  if len(set(columns))!=n or distance!=2 or distance!=raw['d_Z'] or coefficient!=raw['error_coefficient']:raise ValueError('Invalid physical witness')
  width=widths[index];expected=dict(raw_sha256=value_hash(raw),raw_level_sha256=receipt['stdout_sha256'],scientific_sources_sha256=value_hash(identity['scientific_sources']))
  if width['inputs']!=expected or width['result_sha256']!=value_hash(width['result']):raise ValueError('Width identity differs')
  w=width['result']['w'];schedule=width['result']['schedule']
  if m['schedule'](rows,k,schedule['order_1based'])!=schedule or schedule['width']!=w:raise ValueError('Width schedule invalid')
  if recompute_width and m['resolve_level'].solve_width(rows,k)!=(w,schedule):raise ValueError('Recomputed exact width differs')
  value=anchors[anchor]['result'];prefix='Q' if value['canonicalization']=='lexicographic' else 'GQ';output_id=prefix+str(value['intrinsic_k'])+'_'+''.join(f'{word:016x}' for word in value['output_words'])
  candidates.append(dict(raw,kind='candidate',N=len(rows),w=w,schedule=schedule,generator_matrix_rows=rows,output_id=output_id,**value))
 if {a for a,b in witnesses}!=set(descriptors):raise ValueError('Unused anchor')
 expected_inputs=dict(task=task,domain_sha256=sha(domain_path),worker_sha256=receipt['inputs']['worker_sha256'],mode='orbits',execution=dict(kind='compact-explicit-quotient-basis-and-legacy-anchors',**common))
 if answer['schema']!='d2-logical-task-result-v1' or answer['inputs']!=expected_inputs or answer['worker_stdout_sha256']!=receipt['stdout_sha256'] or answer['census']!=census or answer['candidates']!=candidates:raise ValueError('Final scientific receipt differs')
 if sum(r['orbit_size'] for r in candidates)!=census['weighted_nonzero'] or len(candidates)!=census['nonzero_representatives']:raise ValueError('Census differs')
 return dict(passed=True,task_index=task_index,candidates=len(records),anchors=len(anchors),receipt_sha256=sha(output),archive_sha256=sha(archive),raw_sha256=sha(level),exact_widths_recomputed=recompute_width,anchors_recomputed=bool(tensor),verifier_sha256=sha(__file__))

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('domain',type=Path);p.add_argument('campaign',type=Path);p.add_argument('--task',type=int,required=True);p.add_argument('--helpers-root',type=Path,default=HERE.parents[1]/'verification/spanning_tensor');p.add_argument('--recompute-width',action='store_true');p.add_argument('--tensor',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
 result=verify(a.domain,a.campaign.resolve(),a.task,a.helpers_root.resolve(),a.recompute_width,a.tensor)
 if a.output:save(a.output,result)
 print(json.dumps(result))
if __name__=='__main__':main()
