"""Compare new projective records to completed flags and committed witnesses.

This is a regression report, not a replacement complete canonical task receipt.
"""
import hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1];ROOT=D2.parent
sys.path.insert(0,str(HERE));from verify import physical,replay_basis,replay_schedule
sys.path.insert(0,str(D2/'verification/selfdual_descent'));from audit_actual import rref
sys.path.insert(0,str(ROOT/'research/verification'));from width import schedule

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def lines(p):return[json.loads(s)for s in p.open()]
def payload(n,k,rows):return ''.join(' '.join(map(str,[n,1,k,(1<<n)-1,*row['logical_rows']]))+'\n'for row in rows)
def main():
 out=HERE/'validation/field-comparisons.json';assert not out.exists()
 raw26=HERE.parent/'projective_descent/validation/n26/q11-raw.jsonl';records=lines(raw26);census=records.pop()
 oldfile=D2/'results/engaging/unit26-anchors-tensor-groups-052a0ae01d1efa0a/task-000302-orbits.json';original=read(oldfile)
 keysfile=D2/'verification/selfdual_descent/old-candidate-keys-n26-q11.json';keys=read(keysfile)
 assert keys['inputs']['payload_sha256']==hashlib.sha256(payload(26,11,original['candidates']).encode()).hexdigest()
 fullworker=D2/'verification/selfdual_descent/full-flag-keys';assert keys['inputs']['worker_sha256']==sha(fullworker)
 old={tuple(key['key_words']):row for row,key in zip(original['candidates'],keys['records'],strict=True)};assert len(old)==599
 refpath=D2/'verification/selfdual-seeds/n26/q11-ledger.jsonl';reference=lines(refpath);cachepath=D2/'verification/selfdual_descent/full-keys-n26-q11.json';cache=read(cachepath)
 assert cache['inputs']==dict(payload_sha256=hashlib.sha256(payload(26,11,reference).encode()).hexdigest(),worker_sha256=sha(fullworker))
 physical_keys={rref([*row['logical_rows'],(1<<26)-1]):tuple(key['key_words'])for row,key in zip(reference,cache['records'],strict=True)}
 groupspath=HERE/'validation/n26-v2/grouped-unit-q11/groups.json';groups=read(groupspath);matched=[];group_outputs={}
 for index,(row,(anchor,basis))in enumerate(zip(records,groups['members'],strict=True)):
  key=physical_keys[rref([*row['logical_rows'],(1<<26)-1])];prior=old[key];matched.append(key)
  for field in['n','k','r','check_rows','intrinsic_k','d_Z','error_coefficient','orbit_size']:assert row[field]==prior[field]
  assert physical(row['logical_rows'],26)[:2]==(True,row['intrinsic_k'])
  group=groups['anchors'][str(anchor)];replay_basis(row,basis,group['dimension'],group['key'])
  expected=(prior['output_id'],prior['canonicalization'],tuple(prior['output_words']))
  assert group_outputs.setdefault(anchor,expected)==expected
  strings=[format(v,'026b')[::-1]for v in[*row['logical_rows'],*row['check_rows']]]
  candidate=dict(prior,logical_rows=row['logical_rows'],generator_matrix_rows=strings,schedule=schedule(strings,11,list(range(1,27))))
  replay_schedule(row,candidate)
 assert set(matched)==set(old) and len(matched)==len(old)
 for field in['projective_representatives','weighted_projective','nonzero_representatives','weighted_nonzero']:assert census[field]==original['census'][field]
 freshpath=HERE/'validation/n26-v2/grouped-unit-q11/anchors-008.jsonl';fresh=lines(freshpath);assert len(fresh)==1
 for index,value in fresh:
  row=records[index];replay_basis(row,value['witness']['basis_in_logical_rows'],value['intrinsic_k'],value['output_words'])
  assert tuple(value['output_words'])==group_outputs[index][2] and value['canonicalization']==group_outputs[index][1]
 raw28=HERE.parent/'projective_descent/validation/n28/q12-raw.jsonl';rows28=lines(raw28)[:-1]
 ref28path=D2/'verification/selfdual-seeds/n28/q12-raw.jsonl';reference28=lines(ref28path)[:-1];assert rows28==reference28
 group28path=HERE/'validation/n28-v2/grouped-unit-q12/groups.json';group28=read(group28path)
 for row,(anchor,basis)in zip(rows28,group28['members'],strict=True):
  item=group28['anchors'][str(anchor)];replay_basis(row,basis,item['dimension'],item['key'])
  strings=[format(v,'028b')[::-1]for v in[*row['logical_rows'],*row['check_rows']]]
  candidate=dict(generator_matrix_rows=strings,N=13,w=13,schedule=schedule(strings,12,list(range(1,29))))
  replay_schedule(row,candidate)
 exportedpath=HERE/'validation/n28-original-witnesses/committed-witnesses.json';exported=read(exportedpath)
 assert exported['groups']==group28
 canonical=0
 for row in exported['anchors']:
  index,value=row['index'],row['body'];packed=json.dumps(value,sort_keys=True,separators=(',',':')).encode()
  assert hashlib.sha256(packed).hexdigest()==row['record_sha256']
  assert row['sqlite_identity']['inputs_sha256']==exported['inputs_sha256']and row['sqlite_identity']['groups_sha256']==exported['groups_sha256']
  replay_basis(rows28[index],value['witness']['basis_in_logical_rows'],value['intrinsic_k'],value['output_words']);canonical+=1
 report=dict(passed=True,n26=dict(candidates=599,groups=len(group_outputs),independent_full_flag_weight_and_parameter_match=True,
   old_legacy_ids_constant_on_every_new_group=True,all_exact_widths_replayed=True,fresh_legacy_anchor_witnesses=len(fresh)),
   n28=dict(candidates=len(rows28),groups=len(group28['anchors']),full_raw_records_identical=True,all_group_bases_and_widths_replayed=True,
            existing_committed_legacy_witnesses_replayed=canonical,duplicate_tensor_computation=False),
   scope='Regression and partial witness comparison only; no complete new n26/n28 canonical receipt is claimed',
   evidence={str(p.relative_to(ROOT)):sha(p)for p in[Path(__file__).resolve(),HERE/'verify.py',raw26,oldfile,keysfile,refpath,cachepath,groupspath,freshpath,raw28,ref28path,group28path,exportedpath]})
 out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='evidence'}))
if __name__=='__main__':main()
