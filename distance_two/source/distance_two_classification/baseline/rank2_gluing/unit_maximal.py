"""Unit-block t3 control and complete n30 t4 maximal gluing seed stratum."""
import argparse,json,sys
from collections import Counter
from itertools import product
from math import factorial,comb
from pathlib import Path
from algebra import rank,rref,complement,combine,embed,intrinsic
from catalogues import sha,read,publish
from t1_seeds import native
from unit_pairs import representatives as unit_pairs
from gluing_pairs_native import representatives as general_pairs
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/staged_production'));import process_control

def inputs(action,pairs,H,fibres):
 n=3*action['n'];local=[sum(1<<j for j in F)for F in fibres];Q=action['quotient_basis'];q=len(Q);out=[]
 for v in pairs['representatives']:
  A=v['first'];B=v['second'];glue=[embed(Q[i],fibres[0])^embed(combine(Q,A[i]),fibres[1])^embed(combine(Q,B[i]),fibres[2])for i in range(q)]
  L=complement(rref(local+glue),H);full=H+L
  assert rank(full)==len(full)==3+q and all((h&a&b).bit_count()%2==0 for h in H for a in full for b in full)
  assert len({sum((r>>j&1)<<i for i,r in enumerate(full))for j in range(n)})==n
  assert rank(sum(((a&b).bit_count()%2)<<i for i,b in enumerate(L))for a in L)==q
  out.append(L)
 return out

def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();a.worker=D2/'baseline/selfdual_descent/build/worker';a.seconds=300;a.output.mkdir(parents=True,exist_ok=True);process_control.install_handlers()
 path=D2/'data/rank2-block-actions-t4-final.json';actions=read(path)['records'];c=actions['n08-t03.json:0'];fibres=[list(range(i*8,(i+1)*8))for i in range(3)];H=[sum(1<<j for j in fibres[0]+fibres[2]),sum(1<<j for j in fibres[1]+fibres[2])];task=dict(n=24,k=7,r=2,check_rows=H)
 simple=unit_pairs(c);general=general_pairs([c,c,c]);assert sorted(v['labelled_pairs']for v in simple['representatives'])==sorted(v['labelled_pairs']for v in general['representatives'])
 r1=native(a.worker,task,inputs(c,simple,H,fibres),a.output/'control-unit.json',300);r2=native(a.worker,task,inputs(c,general,H,fibres),a.output/'control-general.json',300)
 signature=lambda records:sorted((tuple(v['key']),v['automorphism_order'],v['orbit_size'])for v in records)
 assert signature(r1['records'])==signature(r2['records']);assert sum(v['orbit_size']for v in r1['records'])==simple['pair_count']
 control=dict(status='PASS',source_sha256=sha(Path(__file__).resolve()),unit_pair_orbits=len(simple['representatives']),full_marked_orbits=len(r1['records']),unit_native_sha256=sha(a.output/'control-unit.json'),general_native_sha256=sha(a.output/'control-general.json'),exact_full_flag_equality=True);publish(a.output/'control.json',control)
 found=[];lanes={}
 for site in('engaging_rank2','perlmutter_rank2'):
  p=D2/f'baseline/projective_intervals/domain30/{site}.json';lanes[str(p.relative_to(D2))]=sha(p)
  for group in read(p)['groups']:
   if group['check_space_id']=='n30-r2-df1ea4e7a81b4e0a':found.extend(t for t in group['tasks']if t['k']==9)
 assert len(found)==1;task=found[0];H=task['check_rows'];by={}
 for j in range(30):by.setdefault(sum((h>>j&1)<<i for i,h in enumerate(H)),[]).append(j)
 fibres=[by[s]for s in sorted(by)];assert list(map(len,fibres))==[10,10,10]
 c=actions['n10-t04.json:0'];pairs=unit_pairs(c);rows=inputs(c,pairs,H,fibres);result=native(a.worker,task,rows,a.output/'native.json',300);records=result['records'];support=factorial(10)**3*6
 assert result['footer']['support_order']==support and sum(v['orbit_size']for v in records)==pairs['pair_count'] and len({tuple(v['key'])for v in records})==len(records)
 raw=[dict(kind='raw_candidate',n=30,r=2,k=9,check_rows=H,logical_rows=r['logical_rows'],intrinsic_k=intrinsic(r['logical_rows']),d_Z=2,error_coefficient=3*comb(10,2),orbit_size=r['orbit_size'])for r in records]
 proof=dict(schema='d2-rank2-unit-block-maximal-seeds-v1',status='PASS',task=task,t=4,common_bilinear_rank=8,fibres=fibres,actions_sha256=sha(path),source_lane_sha256=lanes,source_sha256={str(p.relative_to(D2)):sha(p)for p in(Path(__file__).resolve(),HERE/'unit_pairs.py',HERE/'pairs_native/unit_cosets.cpp',HERE/'algebra.py',HERE/'t1_seeds.py')},native_sha256=sha(a.worker),native_build_sha256=sha(a.worker.with_suffix('.build.json')),pair_orbits=pairs,native_result_sha256=sha(a.output/'native.json'),control_sha256=sha(a.output/'control.json'),support_order=support,exact_labelled_seed_mass=pairs['pair_count'],representatives=len(records),orbits=records,raw_candidates=raw,scope='Complete projective maximal common-rank8 stratum for the fixed length30 rank2 H with fibre sizes10,10,10. Other common ranks and descendants are separate; no full logical census claim.')
 publish(a.output/'proof.json',proof);print('control',len(r1['records']),'t4seeds',len(records),dict(Counter(v['intrinsic_k']for v in raw)))
if __name__=='__main__':main()
