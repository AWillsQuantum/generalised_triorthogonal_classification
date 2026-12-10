"""Memory-bounded disjoint sector union; complete publication requires four seals."""
import argparse,collections,csv,gzip,hashlib,json,pathlib,shutil,sqlite3
import union_contract as C
def main():
 p=argparse.ArgumentParser();p.add_argument('plan',type=pathlib.Path);p.add_argument('plan_sha256');p.add_argument('output',type=pathlib.Path);p.add_argument('--partial',action='store_true');a=p.parse_args();assert not a.output.exists();plan,items,evidence=C.load_plan(a.plan,a.plan_sha256,a.partial)
 roles={i['entry']['role']for i in items};complete=roles==set(C.ROLES);assert not a.partial or not complete
 prior={};prior_by_role=collections.Counter()
 for row in C.protocols(C.D/C.PRIOR):
  key=(row['output_id'],row['n'],row['N'],row['w']);assert key not in prior;role=C.role_for(row);prior[key]=role;prior_by_role[role]+=1
 assert len(prior)==156633;expected_prior={k for k,v in prior.items()if v in roles};retained=set();a.output.mkdir(parents=True)
 db=sqlite3.connect(a.output/'index.sqlite');db.execute('PRAGMA cache_size=-65536');db.execute('PRAGMA temp_store=FILE');db.executescript('CREATE TABLE identities(oid TEXT PRIMARY KEY,sector TEXT,q INTEGER); CREATE TABLE costs(oid TEXT,input_n INTEGER,space_N INTEGER,w INTEGER,ordinal INTEGER,PRIMARY KEY(oid,input_n,space_N,w));')
 total=0;counts=collections.Counter();dimensions=collections.Counter();distribution=collections.Counter();source_hashes={};raw=(a.output/'frontier.jsonl.gz').open('wb');stream=gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=1);csvfile=(a.output/'frontier.csv').open('w',newline='');writer=csv.writer(csvfile);writer.writerow(C.FIELDS)
 for item in items:
  role=item['entry']['role'];h=hashlib.sha256();local=0;local_classes=0
  for row in C.sector_rows(item):
   assert C.role_for(row)==role and row['d_Z']==2 and 1<=row['n']<=30 and row['N']==row['k']+row['r']and row['intrinsic_k']<=row['k']and row['intrinsic_k']+1<=row['w']<=row['N'];q=row['intrinsic_k'];oid=row['output_id'];key=(oid,row['n'],row['N'],row['w'])
   if row['n']<30:assert key in expected_prior,'No changed, relabeled or newly invented earlier cost is admitted';retained.add(key)
   inserted=db.execute('INSERT OR IGNORE INTO identities VALUES(?,?,?)',(oid,role,q)).rowcount
   if not inserted:assert db.execute('SELECT sector,q FROM identities WHERE oid=?',(oid,)).fetchone()==(role,q)
   else:local_classes+=1
   db.execute('INSERT INTO costs VALUES(?,?,?,?,?)',(*key,total));line=(C.pack(row)+'\n').encode();stream.write(line);h.update(line);writer.writerow([row[k]for k in C.FIELDS]);total+=1;local+=1;dimensions[q]+=1;distribution[row['n'],row['N'],row['w']]+=1
   if total%100000==0:db.commit();print(C.pack(dict(rows=total,sector=role)),flush=True)
  assert(local_classes,local)==tuple(item['counts']);counts[role]=dict(classes=local_classes,rows=local);source_hashes[role]=h.hexdigest()
 stream.close();raw.close();csvfile.close();assert retained==expected_prior;db.commit();classes=db.execute('SELECT count(*)FROM identities').fetchone()[0];assert db.execute('SELECT count(*)FROM costs').fetchone()[0]==total;db.close()
 with(a.output/'frontier.csv').open('rb')as f,(a.output/'frontier.csv.gz').open('wb')as g,gzip.GzipFile(filename='',mode='wb',fileobj=g,mtime=0,compresslevel=1)as z:shutil.copyfileobj(f,z)
 report=dict(schema='d2-through30-four-sector-publication-v1',status='PASS',complete_within_scope=complete,maximum_input_length=30,exact_distance=2,output_equivalence='CNOT+S',pareto_objectives=['n','N','w'],plan_sha256=a.plan_sha256,sector_counts=dict(counts),missing_sectors=sorted(set(C.ROLES)-roles),output_classes=classes,pareto_triples=total,intrinsic_dimensions=dict(dimensions),cost_distribution=[dict(n=n,N=N,w=w,rows=v)for(n,N,w),v in sorted(distribution.items())],retained_prior_rows=len(retained),required_prior_rows=len(expected_prior),total_certified_prior_rows=len(prior),prior_rows_awaiting_missing_sectors=len(prior)-len(expected_prior),source_record_sha256=source_hashes,evidence=evidence,source_sha256={str(p.relative_to(C.D)):C.sha(p)for p in[pathlib.Path(__file__).resolve(),pathlib.Path(C.__file__).resolve(),C.D/'baseline/indexed_domain/json_stream.py']},files={name:C.sha(a.output/name)for name in('frontier.jsonl.gz','frontier.csv','frontier.csv.gz','index.sqlite')},scope='Disjoint union of externally pinned exact output sectors. All source rows/witnesses and original IDs are preserved. Every prior<=29 row within admitted sectors is retained exactly in output ID and all three costs. A whole cutoff30 certificate requires all four complete sectors and a separate independent union audit; partial tests cannot create one.')
 (a.output/'publication.json').write_text(json.dumps(report,indent=2)+'\n');print(C.pack(dict(status='PASS',complete=complete,rows=total,classes=classes,publication_sha256=C.sha(a.output/'publication.json'))),flush=True)
if __name__=='__main__':main()
