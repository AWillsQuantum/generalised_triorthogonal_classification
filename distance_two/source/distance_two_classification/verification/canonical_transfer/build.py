"""Build the dependency-free reversible72-byte shuffle library portably."""
import argparse,hashlib,json,pathlib,platform,shutil,subprocess,tempfile
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=pathlib.Path);p.add_argument('--cxx',default='c++');a=p.parse_args();a.output.parent.mkdir(parents=True,exist_ok=True);compiler=pathlib.Path(shutil.which(a.cxx)).resolve();sources={f.name:sha(f)for f in[H/'shuffle.cpp',pathlib.Path(__file__).resolve()]};receipt=a.output.with_suffix(a.output.suffix+'.build.json')
 if receipt.exists():
  v=json.loads(receipt.read_bytes());assert v['sources']==sources and sha(a.output)==v['binary_sha256'];print(a.output);return
 with tempfile.TemporaryDirectory(dir=a.output.parent)as t:
  binary=pathlib.Path(t)/'shuffle';cmd=[str(compiler),'-std=c++17','-O3','-shared','-fPIC',str(H/'shuffle.cpp'),'-o',str(binary)];subprocess.run(cmd,check=True);v=dict(schema='d2-canonical-transfer-shuffle-build-v1',sources=sources,binary_sha256=sha(binary),compiler=str(compiler),compiler_sha256=sha(compiler),compiler_version=subprocess.check_output([str(compiler),'--version'],text=True),command=cmd,platform=platform.platform());assert not a.output.exists();binary.replace(a.output);receipt.write_text(json.dumps(v,indent=2)+'\n')
 print(a.output)
if __name__=='__main__':main()
