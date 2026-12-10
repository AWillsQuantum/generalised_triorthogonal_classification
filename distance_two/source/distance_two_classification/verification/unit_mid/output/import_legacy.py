"""Verify existing direct legacy anchors and bind them to identical current physical rows."""
import argparse,gzip,hashlib,json,pathlib,sqlite3
import collect
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[2]
def sha(p):
 with pathlib.Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def main():
 p=argparse.ArgumentParser();p.add_argument('export',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);a=p.parse_args();assert not a.output.exists()
 build=D2/'baseline/length30_31/build-engaging/tensor-worker-length31.build.json';record=read(build);binary=build.with_name('tensor-worker-length31');assert sha(binary)==record['binary_sha256']
 for path,h in record['inputs']['sources'].items():assert sha(D2.parent/path)==h,(path,'Compiled source changed')
 evidence={};by_k={};a.output.mkdir(parents=True)
 for k in (11,12):
  folder=a.export/f'q{k}';m=read(folder/'manifest.json')
  for file,h in m['files'].items():assert sha(folder/file)==h
  inputs=read(folder/'inputs.json');groups=read(folder/'groups.json');anchor_indices=set(map(int,groups['anchors']))
  inputs_hash=sha(folder/'inputs.json');groups_hash=sha(folder/'groups.json')
  assert inputs['builds']['tensor']==dict(binary_sha256=sha(binary),build_sha256=sha(build))
  old=D2/'verification/selfdual-seeds/n28/q12-raw.jsonl' if k==12 else D2/'results/engaging/descent-773e90f614396ee6-n28/q11-raw.jsonl'
  new=D2/f'results/engaging/projective-descent-6dd9531222dd5d1c-n28/q{k}-raw.jsonl';assert sha(old)==inputs['raw_sha256']
  rows=[json.loads(line) for line in old.open()][:-1];current=[json.loads(line) for line in new.open()][:-1];assert rows==current
  anchors={};counts={};target=a.output/f'q{k}-anchors.jsonl'
  with target.open('wb') as out:
   for line in gzip.open(folder/'anchors.jsonl.gz','rt'):
    item=json.loads(line);index=item['index'];v=item['value'];body=json.dumps(v,sort_keys=True,separators=(',',':')).encode();assert hashlib.sha256(body).hexdigest()==item['value_sha256']
    identity=json.loads(item['metadata']['identity']);assert identity['inputs_sha256']==inputs_hash and identity['groups_sha256']==groups_hash
    assert index in anchor_indices and index%inputs['shards']==identity['shard']
    assert index not in anchors;raw=rows[index];q=raw['intrinsic_k'];basis=v['witness']['basis_in_logical_rows']
    assert v['intrinsic_k']==q and v['canonicalization']==('lexicographic' if q<=6 else 'pairing-product-graph-v1' if q<=11 else 'line-product-graph-v2')
    assert len(basis)==q and collect.rank(basis)==q and all(0<b<1<<k for b in basis)
    logical=[collect.combine(raw['logical_rows'],b) for b in basis]
    assert collect.physical_intrinsic(logical)==q and collect.physical_words(logical)==v['output_words']
    oid=('Q' if q<=6 else 'GQ')+str(q)+'_'+''.join(f'{w:016x}' for w in v['output_words'])
    value=dict(index=index,q=q,output_id=oid,result=v,source_sqlite=item['sqlite'],source_record_sha256=item['value_sha256'])
    out.write(collect.encode(value));anchors[index]=oid;counts[item['sqlite']]=counts.get(item['sqlite'],0)+1
  assert counts==m['counts'];by_k[k]=dict(anchors=len(anchors),output_classes=len(set(anchors.values())),file_sha256=sha(target),raw_sha256=sha(new));evidence[k]=dict(export_manifest_sha256=sha(folder/'manifest.json'),original_raw_sha256=sha(old),inputs_sha256=sha(folder/'inputs.json'),groups_sha256=sha(folder/'groups.json'))
 result=dict(schema='d2-unit-mid-legacy-anchor-import-v1',passed=True,levels=by_k,evidence=evidence,compiled_binary_sha256=sha(binary),compiled_build_sha256=sha(build),compiled_sources=record['inputs']['sources'],source_sha256=sha(__file__),independent_parity_sha256=sha(H/'collect.py'),scope='Only direct committed native legacy anchors. Exact current and original physical candidate records agree, and every legacy basis is independently replayed. No completeness is claimed for the source checkpoints.')
 (a.output/'audit.json').write_bytes(collect.encode(result));print(json.dumps(by_k))
if __name__=='__main__':main()
