"""Independent source/cache corruption controls for bounded check-code unions."""
import hashlib,io,json,pathlib,shutil,sys
import zstandard
import merge
H=pathlib.Path(__file__).resolve().parent
def main():
 out=pathlib.Path(sys.argv[1]);assert not out.exists();out.mkdir(parents=True);base=H/'mac-control';part=json.loads((H/'input-mac/manifest.json').read_bytes())['parts'][0];identity=merge.sha(base/'identity.json');stem=f"r8-{part['first']:09d}-{part['count']:04d}";src=base/'parts'/(stem+'.jsonl.zst');receipt=json.loads((base/'parts'/(stem+'.receipt.json')).read_bytes())
 with src.open('rb')as f,zstandard.ZstdDecompressor().stream_reader(f)as z:lines=z.read().splitlines(keepends=True)
 passed=[]
 for name in('changed_parent_count','duplicate_child','missing_footer','out_of_scope_mask'):
  directory=out/name/'parts';directory.mkdir(parents=True);rows=list(lines)
  if name=='changed_parent_count':r=json.loads(rows[-1]);r['count']+=1;rows[-1]=(json.dumps(r)+'\n').encode()
  elif name=='duplicate_child':rows.insert(0,rows[0])
  elif name=='missing_footer':rows.pop()
  else:r=json.loads(rows[0]);r['check_rows'][0]=1<<35;rows[0]=(json.dumps(r)+'\n').encode()
  raw=b''.join(rows);compressed=zstandard.ZstdCompressor(level=3).compress(raw);target=directory/(stem+'.jsonl.zst');target.write_bytes(compressed);altered=dict(receipt,compressed_sha256=hashlib.sha256(compressed).hexdigest(),compressed_bytes=len(compressed),native_stdout_sha256=hashlib.sha256(raw).hexdigest(),raw_bytes=len(raw))
  if name=='changed_parent_count':altered['footer']=json.loads(rows[-1])
  (directory/(stem+'.receipt.json')).write_text(json.dumps(altered))
  try:list(merge.native_records(directory.parent,part,identity))
  except AssertionError:passed.append(name)
  else:raise AssertionError('Accepted coherent '+name)
 expected=list(merge.native_records(base,part,identity));bad=out/'coherent-subset.bin';bad.write_bytes(b''.join(expected[1:]))
 try:merge.merge([merge.native_records(base,part,identity)],bad,8)
 except AssertionError:passed.append('coherent_valid_subset_cache')
 else:raise AssertionError('Accepted missing valid class')
 report=dict(status='PASS',coherent_corruptions_rejected=passed,sources={n:merge.sha(H/n)for n in('merge.py','merge_faults.py','audit.cpp','build_audit.py')});(out/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'audit.json')
if __name__=='__main__':main()
