"""Independent exact-set/Python algebra controls and coherent corruption tests."""
import argparse,hashlib,json,math,pathlib,struct,subprocess,time,sys
H=pathlib.Path(__file__).resolve().parent
D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rank(rows):
 b={}
 for value in rows:
  while value:
   pivot=value.bit_length()-1
   if pivot not in b:b[pivot]=value;break
   value^=b[pivot]
 return len(b)
def intrinsic(record,k):
 words=struct.unpack('>'+str(k+3)+'I',record[:-16]);rows=words[3:]
 assert len(rows)==k
 return rank([sum(((x&rows[j]&rows[l]).bit_count()%2)<<at for at,(j,l)in enumerate((j,l)for j in range(k)for l in range(j+1,k)))for x in rows])
def main():
 p=argparse.ArgumentParser();p.add_argument('--worker',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 calls=[]
 def run(n,k,out,inputs,*,physical=False,ranks=None,good=True):
  command=[str(a.worker.resolve()),str(n),str(k),str(out),*map(str,inputs)]
  if physical:command+=['--physical']
  if ranks is not None:command+=['--ranks',str(ranks)]
  start=time.monotonic();r=subprocess.run(command,capture_output=True,text=True,timeout=60)
  assert(r.returncode==0)==good,(command,r.stdout,r.stderr)
  calls.append(dict(ok=good,seconds=time.monotonic()-start,stderr=r.stderr.strip()))
  return json.loads(r.stdout)if good else None
 fixtures=[]
 old=D/'baseline/projective_compact/validation/final-v1'
 for n,k in((16,6),(26,11),(28,12),(30,13)):fixtures.append((n,k,old/f'n{n}-q{k}.bin'))
 fixtures.append((30,11,D/'baseline/projective_compact/pilot-q11-1024/canonical.bin'))
 zero=D/'baseline/projective_descent/validation/n16/q04-ledger.jsonl';z=json.loads(zero.read_text().splitlines()[0]);zpath=a.output/'zero.bin';zpath.write_bytes(struct.pack('>'+str(len(z['key']))+'I',*z['key'])+int(z['automorphism_order']).to_bytes(16,'big'));fixtures.append((16,4,zpath))
 results=[]
 for n,k,path in fixtures:
  record_size=4*(k+3)+16;body=path.read_bytes();assert len(body)%record_size==0;records=[body[i:i+record_size]for i in range(0,len(body),record_size)]
  assert records==sorted(records)and len({r[:-16]for r in records})==len(records)
  directory=a.output/f'n{n}-k{k}';directory.mkdir();inputs=[]
  for number in range(7):
   selection=[r for i,r in enumerate(records)if i%3==number%3 or(i+number)%11==0];target=directory/f'in-{number}.bin';target.write_bytes(b''.join(selection));inputs.append(target)
  assert sorted(set(b for i in inputs for b in[i.read_bytes()[j:j+record_size]for j in range(0,i.stat().st_size,record_size)]))==records
  side=directory/'ranks.bin';observed=run(n,k,path,inputs,physical=True,ranks=side);plain=run(n,k,path,inputs)
  ranks=[intrinsic(r,k)for r in records];hist={str(q):ranks.count(q)for q in set(ranks)};mass=sum(math.factorial(n)//int.from_bytes(r[-16:],'big')for r in records)
  assert observed['unique']==len(records)and observed['occurrences']==sum(x.stat().st_size//record_size for x in inputs)and observed['projective_mass']==mass and observed['intrinsic_counts']==hist and side.read_bytes()==bytes(ranks)
  assert plain['physical_checked']is False and plain['intrinsic_counts']=={}and plain['projective_mass']==mass
  results.append(dict(n=n,k=k,records=len(records),source_sha256=sha(path),audit=observed,rank_sha256=sha(side)))
 # The native-format stages are exact sets, and deliberately not census claims.
 n,k,path=fixtures[-2];rs=4*(k+3)+16;data=path.read_bytes();rows=[data[i:i+rs]for i in range(0,len(data),rs)];f=a.output/'faults';f.mkdir()
 def file(name,body):p=f/name;p.write_bytes(body);return p
 empty=file('empty',b'');empty_report=run(n,k,empty,[empty],physical=True,ranks=f/'empty-ranks');assert empty_report['unique']==0 and empty_report['projective_mass']==0
 good=file('good',b''.join(rows[:3]));small=file('small',rows[0]);reverse=file('reverse',b''.join(rows[:3][::-1]));duplicate=file('duplicate',rows[0]*2)
 run(n,k,good,[reverse],good=False);run(n,k,small,[duplicate],good=False)
 run(n,k,good,[small],good=False);run(n,k,small,[good],good=False)
 run(n,k,good,[file('truncated-source',good.read_bytes()[:-1])],good=False)
 run(n,k,file('truncated-claim',good.read_bytes()[:-1]),[good],good=False)
 original=int.from_bytes(rows[0][-16:],'big');different=1 if original!=1 else 2
 changed=file('conflicting-aut',rows[0][:-16]+different.to_bytes(16,'big'));run(n,k,small,[small,changed],good=False)
 zero_aut=file('zero-aut',rows[0][:-16]+bytes(16));run(n,k,zero_aut,[zero_aut],good=False)
 bad=bytearray(rows[0]);bad[3]^=1;malformed=file('coherent-invalid-physical',bad)
 run(n,k,malformed,[malformed],physical=True,ranks=f/'failed-ranks',good=False);assert not(f/'failed-ranks').exists()
 run(n,k,small,[small],ranks=f/'without-physical',good=False)
 existing=file('existing-ranks',b'preserve');run(n,k,small,[small],physical=True,ranks=existing,good=False);assert existing.read_bytes()==b'preserve'
 run(n,k,small,[small]*513,good=False)
 run(n-2,k,small,[small],physical=True,good=False)
 for malformed in('30junk','-30',str(2**32+30)):run(malformed,k,small,[small],good=False)
 sources={name:sha(H/name)for name in('audit.cpp','physical_pinned.cpp','build.py','test.py')}
 result=dict(schema='d2-projective-distributed-independent-validation-v1',status='PASS',python=dict(executable=sys.executable,version=sys.version),sources=sources,worker_sha256=sha(a.worker),build_sha256=sha(a.worker.with_suffix('.build.json')),controls=results,empty=empty_report,hostile_cases=sum(not x['ok']for x in calls),calls=calls,scope='Exact sorted-stream union, physical rows and mass only; original global parent/source coverage is a separate pinned wrapper proof.')
 (a.output/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status='PASS',records=sum(x['records']for x in results),hostile_cases=result['hostile_cases'])))
if __name__=='__main__':main()
