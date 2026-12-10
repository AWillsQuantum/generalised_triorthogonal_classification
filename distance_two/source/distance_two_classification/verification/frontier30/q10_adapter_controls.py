"""Real-witness q10 adapter controls; never constructs a production certificate."""
import csv,gzip,json,pathlib,struct
import union_contract as C
import union_audit as A
def main():
 H=pathlib.Path(__file__).resolve().parent;out=H/'q10-adapter-controls';assert not out.exists();out.mkdir();source=C.D/'results/alternating10-length30-positives-base';p=C.read(source/'positives.json');audit=C.read(source/'independent.json');assert p['status']==audit['status']=='PASS'and C.sha(source/'positives.json')==audit['positive_receipt_sha256']and C.sha(source/p['file'])==p['file_sha256']and C.sha(source/'prior-aliases.json')==audit['prior_alias_file_sha256']
 aliases=C.read(source/'prior-aliases.json');oldindex=min(map(int,aliases));oldid,oldn=aliases[str(oldindex)];R=struct.Struct('<IQ10I')
 with(source/p['file']).open('rb')as f:raw=f.read(2*R.size)
 records=[R.unpack_from(raw,i*R.size)for i in range(2)];assert oldindex not in{r[0]for r in records};folder=out/'UNADMITTED-fixture';folder.mkdir();(folder/'physical.bin').write_bytes(raw);(folder/'positives.json').write_text(json.dumps(dict(status='FIXTURE_ONLY',file='physical.bin',file_sha256=C.sha(folder/'physical.bin'))));(folder/'prior-aliases.json').write_text(json.dumps({oldindex:[oldid,oldn]}));minimum=bytearray(max(oldindex,*(r[0]for r in records))+1);minimum[oldindex]=oldn
 for r in records:minimum[r[0]]=30
 (folder/'minima.bin').write_bytes(minimum);c=dict(witnesses_and_prior_aliases=str(folder.relative_to(C.D)),table='minima.bin',classes=3);e=dict(role='alternating10',format='q10_official_minima',certificate=str((folder/'NO-CERTIFICATE.json').relative_to(C.D)),certificate_sha256='0'*64);assert not(C.D/e['certificate']).exists();item=dict(entry=e,certificate=c)
 expected={oldindex:[oldid,'10','2',str(oldn),'11','11','1','10']}
 for idx,key,*logical in records:expected[idx]=[f'A10_{key:016x}','10','2','30','11','11','1','10']
 with gzip.open(folder/'table.csv.gz','wt',newline='')as f:
  w=csv.writer(f);w.writerow(C.FIELDS)
  for i in sorted(expected):w.writerow(expected[i])
 (folder/'publication.json').write_text(json.dumps(dict(status='FIXTURE_ONLY',csv='table.csv.gz')))
 rows=list(C.sector_rows(item));assert rows==list(A.source_rows(e,c));assert[[str(r[x])for x in C.FIELDS]for r in rows]==[expected[i]for i in sorted(expected)]
 import sys
 sys.path.insert(0,str(C.D.parent/'research/verification'));from width import schedule
 for row in rows:
  if row['n']<30:assert row['output_id']==oldid and row['witness_ref']['sha256']==C.PRIOR_SHA;continue
  matrix=[format(x,'030b')[::-1]for x in row['logical_rows']+row['check_rows']];assert schedule(matrix,10,row['column_order_1based'])['width']==11
 tests=[]
 def rejected(name):
  for function in[lambda:list(C.sector_rows(item)),lambda:list(A.source_rows(e,c))]:
   try:function()
   except(AssertionError,ValueError):continue
   raise AssertionError('Malformed q10 fixture accepted')
  tests.append(name)
 (folder/'physical.bin').write_bytes((records[0][0]+1).to_bytes(4,'little')+raw[4:]);rejected('wrong_catalog_index');(folder/'physical.bin').write_bytes(raw+b'X');rejected('trailing_unread_record_byte');(folder/'physical.bin').write_bytes(raw)
 (folder/'prior-aliases.json').write_text(json.dumps({oldindex:[oldid,oldn-2]}));rejected('prior_alias_cost_changed');(folder/'prior-aliases.json').write_text(json.dumps({oldindex:[oldid,oldn]}))
 report=dict(status='PASS',actual_witnesses=2,actual_prior_id_preserved=oldid,catalog_indices=sorted(expected),producer_independent_adapter_equality=True,literal_new_widths=[11,11],faults_rejected_by_both=tests,source_positive_sha256=C.sha(source/'positives.json'),source_physical_sha256=p['file_sha256'],source_prior_alias_sha256=C.sha(source/'prior-aliases.json'),source_sha256={str(p.relative_to(C.D)):C.sha(p)for p in[pathlib.Path(__file__).resolve(),pathlib.Path(C.__file__).resolve(),pathlib.Path(A.__file__).resolve()]},scope='Positive real-data adapter controls only. The fixture intentionally has no sector certificate, and its presentation metadata is FIXTURE_ONLY; production admission cannot use it.')
 (out/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(C.sha(out/'audit.json'))
if __name__=='__main__':main()
