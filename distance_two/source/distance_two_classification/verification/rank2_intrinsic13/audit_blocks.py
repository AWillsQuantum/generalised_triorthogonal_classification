"""Independent n24 full-word orbit/mass and Di quotient replay; old-size identity."""
import hashlib,json,math,os,pathlib,subprocess,time
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def basis(rows):
 b={}
 for x in rows:
  while x:
   p=x.bit_length()-1
   if p not in b:b[p]=x;break
   x^=b[p]
 return list(b.values())
def words(rows):
 out=[0]
 for x in rows:out +=[x^y for y in out]
 return out
def expected_mass(n,k):
 num=math.prod(2**(n-2-i)-2**i for i in range(k));den=math.prod(2**k-2**i for i in range(k));assert num%den==0;return num//den
def main():
 source=D/'results/saturated-n30/small-catalogues.json';assert sha(source)=='6112b91a4b4299bda5995290d8e84e634ff4395eca98f9848039df0343b16e65'
 folder=D/'data/rank2-blocks-t1-through24';pub=read(folder/'publication.json');old=D/'data/rank2-blocks-t1';previous=read(old/'publication.json')
 assert pub['status']=='PASS'and pub['source_catalogue_sha256']==sha(source)
 for name,digest in pub['files'].items():assert sha(folder/name)==digest
 old_comparisons=[]
 for n in range(4,23,2):
  for t in(0,1):
   name=f'n{n:02}-t{t:02}.json';assert read(folder/name)==read(old/name);old_comparisons.append(dict(n=n,t=t,sha256=sha(folder/name)))
 worker=D/'verification/selfdual_descent/full-flag-keys';assert sha(worker)=='90229269897d748b8304f7d6563eb3ee578f9523d1ea5e65f6ee9fe72fbdb2c5'
 env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs');reports=[]
 for t in(0,1):
  native_path=folder/f'n24-t{t:02}-native.json';native=read(native_path);records=native['records'];k=11-t;unit=2**24-1
  payload=''.join(' '.join(map(str,[24,1,k,unit,*r['logical_rows']]))+'\n'for r in records)
  start=time.monotonic();process=subprocess.run([str(worker)],input=payload,text=True,capture_output=True,check=True,env=env,timeout=180)
  keys=[json.loads(line)for line in process.stdout.splitlines()];assert len(keys)==len(records)and len({tuple(x['key_words'])for x in keys})==len(records)
  total=0;selected=[]
  for r,key in zip(records,keys,strict=True):
   rows=[unit,*r['logical_rows']];assert len(basis(rows))==12-t and all(0<x<2**24 for x in rows)and all((a&b).bit_count()%2==0 for a in rows for b in rows)
   aut=key['automorphism_group_order'];assert aut==r['automorphism_order']and math.factorial(24)%aut==0 and r['orbit_size']==math.factorial(24)//aut;total+=r['orbit_size']
   if min(x.bit_count()for x in words(rows)if x)>=4:selected.append(r)
  assert total==expected_mass(24,k)
  entry=read(folder/f'n24-t{t:02}.json');assert entry['complete_classes']==len(records)and entry['complete_labelled_mass']==total and entry['minimum_weight4_classes']==len(selected)
  represented={frozenset(words([unit,*r['logical_rows']])):r for r in selected};assert len(represented)==len(selected)
  for code in entry['codes']:
   rows=code['rows'];span=frozenset(words(rows));assert span in represented and len(rows)==12-t and len(basis(rows))==len(rows)and unit in span
   assert min(x.bit_count()for x in span if x)>=4
   Q=code['quotient_basis'];assert len(Q)==2*t and len(basis(rows+Q))==12+t and all((a&b).bit_count()%2==0 for a in rows for b in Q)
   assert all((Q[i]&Q[j]).bit_count()%2==(1 if i//2==j//2 and i!=j else 0)for i in range(2*t)for j in range(2*t))
   assert code['automorphism_order']==represented[span]['automorphism_order']and code['labelled_orbit_size']==represented[span]['orbit_size']
  evidence=H/f'n24-t{t:02}-full-keys.json';assert not evidence.exists();evidence.write_text(json.dumps(dict(worker_sha256=sha(worker),native_sha256=sha(native_path),payload_sha256=hashlib.sha256(payload.encode()).hexdigest(),records=keys),indent=2)+'\n')
  reports.append(dict(n=24,t=t,complete_classes=len(records),complete_mass=total,minimum_weight4_classes=len(selected),full_key_sha256=sha(evidence),seconds=time.monotonic()-start))
 result=dict(schema='d2-rank2-intrinsic13-independent-block-audit-v1',status='PASS',source_sha256=sha(pathlib.Path(__file__)),source_catalogue_sha256=sha(source),block_publication_sha256=sha(folder/'publication.json'),old_block_publication_sha256=sha(old/'publication.json'),full_word_worker_sha256=sha(worker),full_word_build_sha256=sha(worker.with_suffix('.build.json')),old_size_identity=old_comparisons,new_size=reports)
 output=H/'block-audit.json';assert not output.exists();output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(reports))
if __name__=='__main__':main()
