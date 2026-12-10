"""Recover a literal physical matrix/schedule from a pinned closed-sector stream."""
import argparse,gzip,hashlib,json,pathlib,sys
D=pathlib.Path(__file__).resolve().parents[2]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('folder',type=pathlib.Path);p.add_argument('certificate_sha256');p.add_argument('output_id');p.add_argument('output',type=pathlib.Path);a=p.parse_args();assert not a.output.exists()and sha(a.folder/'certification.json')==a.certificate_sha256;c=json.loads((a.folder/'certification.json').read_bytes());assert c['status']=='PASS'and sha(a.folder/'frontier.jsonl.gz')==c['files']['frontier.jsonl.gz']
 with gzip.open(a.folder/'frontier.jsonl.gz','rt')as f:
  for line in f:
   row=json.loads(line)
   if row['output_id']==a.output_id:break
  else:raise ValueError('Output ID not present')
 if 'schedule'not in row:
  sys.path.insert(0,str(D.parent/'research/verification'));from width import schedule
  matrix=[format(v,f'0{row["n"]}b')[::-1]for v in row['logical_rows']+row['check_rows']];row['generator_matrix_rows']=matrix;row['schedule']=schedule(matrix,row['k'],row['column_order_1based']);assert row['schedule']['width']==row['w']
 a.output.write_text(json.dumps(dict(certificate_sha256=a.certificate_sha256,protocol=row),indent=2)+'\n')
if __name__=='__main__':main()
