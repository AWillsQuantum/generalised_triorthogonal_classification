"""Independent direct-parity, flag and literal-width replay of the nonalternating q12 sector."""
import collections,hashlib,json,pathlib,sys
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sys.path.insert(0,str(D/'verification/unit30_output'));import collect
sha=collect.sha;read=collect.read;encode=collect.encode
P=D/'results/rank2-intrinsic12-v1';cert=read(P/'certification.json');assert sha(P/'certification.json')=='ea5264690a112c3448ba6b08c6f5d1706a3f574de1348c570fe4ba760d0a7931'and cert['status']=='PASS'
for name,h in cert['evidence'].items():assert sha(D/name)==h
for name,h in cert['source_sha256'].items():assert sha(D/name)==h
assert sha(P/'identity.json')==cert['identity_sha256']and sha(P/'frontier.json')==cert['frontier_sha256']
identity=read(P/'identity.json');frontier=read(P/'frontier.json');normal=read(D/'results/rank2-all-maximal-normalized-bases.json');source12=[]
t1=read(D/'results/rank2-gluing-n30-t1/publication.json')
for key,h in t1['proofs'].items():
 p=D/'results/rank2-gluing-n30-t1'/key/'proof.json';assert sha(p)==h;source12 += [x for x in read(p)['raw_candidates']if x['intrinsic_k']==12]
assert len(source12)==154
seen=[];ids=set();basis_count=0;coefs=collections.Counter()
def physical(raw):
 n,k,r=raw['n'],raw['k'],raw['r'];assert(n,k,r)==(30,12,2);L=raw['logical_rows'];Hh=raw['check_rows'];R=L+Hh;assert len(R)==14 and all(type(x)is int and 0<x<1<<30 for x in R)and collect.rank(R)==14 and collect.rank(Hh)==2
 assert Hh[0]|Hh[1]==(1<<30)-1
 for h in Hh:
  for u in R:
   for v in R:assert not((h&u&v).bit_count()&1)
 assert collect.physical_intrinsic(L)==12 and any((u&v).bit_count()&1 for u in L for v in L)
 labels=[sum(((v>>j)&1)<<i for i,v in enumerate(R))for j in range(30)];assert len(set(labels))==30
 fibres=collections.Counter(sum(((h>>j)&1)<<i for i,h in enumerate(Hh))for j in range(30));assert 0 not in fibres
 coefficient=sum(m*(m-1)//2 for m in fibres.values());assert coefficient==raw['error_coefficient']>0 and raw['d_Z']==2;coefs[coefficient]+=1
for tag,item in identity['classes'].items():
 assert item['output_id']not in ids;ids.add(item['output_id']);normal_words=[int(tag[3:][i:i+16],16)for i in range(0,len(tag[3:]),16)]
 for member in item['physical_members']:
  raw=normal['raw'][member['candidate']];physical(raw);basis=member['physical_basis'];assert len(basis)==collect.rank(basis)==12 and collect.physical_words([collect.combine(raw['logical_rows'],x)for x in basis])==normal_words;seen.append(encode(raw));basis_count+=1
 anchorpath=D/item['anchor_receipt'];assert sha(anchorpath)==item['anchor_receipt_sha256'];anchor=read(anchorpath);raw=anchor['target']['raw'];basis=anchor['result']['witness']['basis_in_logical_rows'];assert len(basis)==collect.rank(basis)==12 and collect.physical_words([collect.combine(raw['logical_rows'],x)for x in basis])==item['output_words'];assert item['output_id']=='GQ12_'+''.join(f'{w:016x}'for w in item['output_words'])
assert sorted(seen)==sorted(map(encode,source12))and len(ids)==99
for row in frontier['protocols']:
 physical(row);assert row['output_id']in ids and(row['n'],row['N'],row['w'])==(30,14,13)
 R=row['logical_rows']+row['check_rows'];assert row['generator_matrix_rows']==[format(x,'030b')[::-1]for x in R];s=row['schedule'];order=s['order_1based'];assert sorted(order)==list(range(1,31));prefix=0;suffix=(1<<30)-1;live=[]
 for col in order:
  prefix|=1<<(col-1);live.append(collect.rank([x&prefix for x in R])+collect.rank([x&suffix for x in row['check_rows']])-2);suffix^=1<<(col-1)
 assert live==s['live_rows']and max(live)==s['width']==13
 original=[sum(((x>>(col-1))&1)<<j for j,col in enumerate(order))for x in R];working=[int(x[::-1],2)for x in s['rows_in_execution_order']];assert collect.rank(original+working)==14 and collect.rank(original[12:]+working[12:])==2
 literal=[sum((x&-x).bit_length()<=j<=(30 if i<12 else x.bit_length())for i,x in enumerate(working))for j in range(1,31)];assert literal==live
out=H/'intrinsic12-independent-math-audit.json';assert not out.exists();out.write_bytes(encode(dict(schema='d2-independent-nonalternating-intrinsic12-sector-audit-v1',status='PASS',certificate_sha256=sha(P/'certification.json'),complete_t1_intrinsic12_flags=154,explicit_normalized_basis_replays=basis_count,original_anchor_basis_replays=99,literal_optimal_schedule_replays=99,distinct_original_output_ids=99,source_sha256=sha(pathlib.Path(__file__)),parity_helper_sha256=sha(D/'verification/unit30_output/collect.py'),scope_proof_sha256=sha(H/'intrinsic12-scope-review.json'),trust_scope='The reviewed exact original GQ12 canonicalizer and its pinned independent compiled-anchor audit establish inequivalence. This audit freshly replays every154 physical flags and normalized bases,99 original output bases and literal schedules, and all publisher evidence hashes; it does not rerun99 expensive canonical graph calls.')));print(sha(out))
