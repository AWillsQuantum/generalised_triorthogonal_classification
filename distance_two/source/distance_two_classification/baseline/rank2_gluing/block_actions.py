"""Source-bound induced block actions in the stored symplectic quotient bases."""
import argparse,json,subprocess
from pathlib import Path
from catalogues import sha,read,publish
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('catalogue',type=Path);p.add_argument('output',type=Path);p.add_argument('--worker',type=Path,default=HERE/'native/build/quotient');a=p.parse_args();a.worker=a.worker.resolve();pub=read(a.catalogue/'publication.json');assert pub['status']=='PASS'
 inputs=[];entries=[]
 for summary in pub['levels']:
  if not summary['t']:continue
  path=a.catalogue/f'n{summary["n"]:02}-t{summary["t"]:02}.json';assert sha(path)==pub['files'][path.name];doc=read(path)
  for i,c in enumerate(doc['codes']):
   inputs.append(' '.join(map(str,[doc['n'],doc['dimension'],doc['t'],*c['rows'],*c['quotient_basis']])));entries.append((path.name,i,c))
 cp=subprocess.run([str(a.worker)],input='\n'.join(inputs)+'\n',text=True,capture_output=True,timeout=120,check=True);answers=[json.loads(l)for l in cp.stdout.splitlines()];records={}
 for (filename,i,c),v in zip(entries,answers,strict=True):
  assert v['rows']==c['rows']and v['quotient_basis']==c['quotient_basis']and v['automorphism_order']==c['automorphism_order'];records[f'{filename}:{i}']=v
 publish(a.output,dict(schema='d2-rank2-block-actions-v1',status='PASS',catalogue_publication_sha256=sha(a.catalogue/'publication.json'),native_sha256=sha(a.worker),native_build_sha256=sha(a.worker.with_suffix('.build.json')),producer_sha256=sha(Path(__file__).resolve()),records=records));print(len(records))
if __name__=='__main__':main()
