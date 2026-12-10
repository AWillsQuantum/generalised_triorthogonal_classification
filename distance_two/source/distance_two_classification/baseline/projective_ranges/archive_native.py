"""Verify and compress a caller-pinned set of immutable native evidence files."""
import argparse,hashlib,json,os,re,subprocess,tempfile,time
from pathlib import Path

def sha(path):
 with Path(path).open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--manifest-sha256',required=True);p.add_argument('--source-sha256',required=True);p.add_argument('--campaign',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--threads',type=int,default=8);a=p.parse_args()
 if sha(a.manifest)!=a.manifest_sha256 or sha(Path(__file__).resolve())!=a.source_sha256 or not 1<=a.threads<=8:raise ValueError('Wrong pinned transfer input/source/resources')
 manifest=json.loads(a.manifest.read_bytes());assert manifest['schema']=='d2-native-evidence-transfer-v1'and manifest['campaign']==a.campaign.name
 a.output.mkdir(parents=True,exist_ok=True);archive=a.output/f'native-{a.manifest_sha256[:16]}.tar.zst';receipt=archive.with_suffix('.receipt.json')
 if receipt.exists():
  saved=json.loads(receipt.read_bytes());assert saved['archive_sha256']==sha(archive)and saved['manifest_sha256']==a.manifest_sha256 and saved['source_sha256']==a.source_sha256;print(json.dumps(saved));return
 names=[];total=0;start=time.monotonic()
 for record in manifest['archive_files']:
  name=record['file'];assert re.fullmatch(r'q09-parts/[0-9]{9}-[0-9]{5}\.(jsonl|receipt\.json)',name);path=a.campaign/name;assert path.is_file()and not path.is_symlink()and sha(path)==record['sha256'];names.append(name);total+=path.stat().st_size
 assert len(set(names))==len(names)
 listing=a.output/'files.txt';listing.write_text(''.join(name+'\n'for name in names));temp=archive.with_name(archive.name+'.building')
 try:
  with temp.open('wb')as out:
   tar=subprocess.Popen(['tar','-C',str(a.campaign),'-cf','-','-T',str(listing)],stdout=subprocess.PIPE)
   compressor=subprocess.Popen(['zstd','-T'+str(a.threads),'-3','--long=25','--check','-c'],stdin=tar.stdout,stdout=out);tar.stdout.close()
   compress_code=compressor.wait();tar_code=tar.wait();assert compress_code==tar_code==0
  temp.replace(archive)
  report=dict(schema='d2-native-evidence-archive-v1',manifest_sha256=a.manifest_sha256,source_sha256=a.source_sha256,archive=archive.name,archive_sha256=sha(archive),files=len(names),source_bytes=total,compressed_bytes=archive.stat().st_size,seconds=time.monotonic()-start,slurm_job_id=os.environ.get('SLURM_JOB_ID'))
  saved=receipt.with_suffix('.building');saved.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');saved.replace(receipt);print(json.dumps(report),flush=True)
 finally:
  if temp.exists():temp.unlink()
if __name__=='__main__':main()
