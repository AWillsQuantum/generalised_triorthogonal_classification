"""Independent comparison of the rank-two fibre theorem with exact flat search."""
import hashlib,json,pathlib,sys
D=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'baseline/rank2_gluing/normalization'));import width_exact
sys.path.insert(0,str(D/'baseline'));from run import solve_width
sys.path.insert(0,str(D.parent/'research/verification'));from width import schedule
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def main():
 source=D/'results/rank2-all-maximal-normalized-bases.json';raw=json.loads(source.read_bytes())['raw'];prior=D/'results/rank2-all-maximal-widths.json';old=json.loads(prior.read_bytes());assert old['status']=='PASS'and old['raw_source_sha256']==sha(source)
 for r,w in zip(raw,old['candidates'],strict=True):
  v=width_exact.exact(30,r['check_rows'],r['logical_rows']);assert v['w']==w['w'];matrix=[format(x,'030b')[::-1]for x in r['logical_rows']+r['check_rows']];literal=schedule(matrix,r['k'],v['order_1based']);assert literal['width']==v['w']
 cases=[];base=D/'results/rank2-union30-laptop/n30-r2-df1ea4e7a81b4e0a'
 for k in range(4,13):
  with(base/f'q{k:02}-raw.jsonl').open()as f:
   for line in f:
    row=json.loads(line);v=width_exact.exact(30,row['check_rows'],row['logical_rows']);category=(k,v['w'])
    if any((x['k'],x['w'])==category for x in cases):continue
    matrix=[format(x,'030b')[::-1]for x in row['logical_rows']+row['check_rows']];w,legacy=solve_width(matrix,k);assert w==v['w'];assert schedule(matrix,k,v['order_1based'])['width']==w;cases.append(dict(k=k,w=w,raw=row,shortening_test=v))
    if sum(x['k']==k for x in cases)==2:break
 assert any(v['w']==v['k']+2 for v in cases)and any(v['w']==v['k']+1 for v in cases)
 out=D/'verification/rank2_gluing/width-exact-controls.json';assert not out.exists();out.write_text(json.dumps(dict(status='PASS',maximal_seed_original_width_comparisons=len(raw),fresh_exact_flat_search_cases=cases,source_sha256={str(p.relative_to(D.parent)):sha(p)for p in[pathlib.Path(__file__).resolve(),D/'baseline/rank2_gluing/normalization/width_exact.py',D/'baseline/rank2_gluing/normalization/WIDTH_THEOREM.md',D/'baseline/run.py',D.parent/'research/verification/width.py']},evidence={str(source.relative_to(D)):sha(source),str(prior.relative_to(D)):sha(prior)}),indent=2)+'\n');print(len(cases),flush=True)
if __name__=='__main__':main()
