"""Real canonical-byte interruption/resume and hostile transport controls."""
import hashlib,json,pathlib,shutil,subprocess,sys
import codec as C
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def main():
 out=H/'controls';assert not out.exists();out.mkdir();source=D/'data/unit30-q11-compact-pm62920946/union.bin';sample=out/'actual-canonical-sample.bin'
 with source.open('rb')as f:f.seek(1048576*72);sample.write_bytes(f.read(50003*72))
 sourcepin=C.sha(sample);folder=out/'transport';library=H/'build/shuffle.dylib';assert library.exists();commands=[]
 def run(*args,success=True):
  cmd=[sys.executable,'-B',str(H/'codec.py'),*map(str,args)];p=subprocess.run(cmd,capture_output=True,text=True);commands.append(dict(argv=cmd,exit_code=p.returncode,stdout=p.stdout[-1000:]))
  assert(p.returncode==0)==success,(cmd,p.stderr);return p
 run('prepare',sample,folder,'--source-sha256',sourcepin,'--chunk-records',16384);pin=C.sha(folder/'identity.json')
 run('encode',sample,folder,'--identity-sha256',pin,'--library',library,'--count',2)
 before={p.name:(p.stat().st_mtime_ns,C.sha(p))for p in folder.glob('chunk-*')if p.suffix in('.zst','.json')};assert len(before)==4
 run('seal',folder,'--identity-sha256',pin,'--library',library,success=False);assert not(folder/'manifest.json').exists()
 # Simulate interruption after payload rename but before its receipt commit.
 (folder/'chunk-00000002.zst').write_bytes(b'uncommitted-payload')
 run('encode',sample,folder,'--identity-sha256',pin,'--library',library)
 assert all((folder/n).stat().st_mtime_ns==stamp and C.sha(folder/n)==h for n,(stamp,h)in before.items());assert len(list(folder.glob('*.uncommitted-*')))==1
 run('seal',folder,'--identity-sha256',pin,'--library',library);manifestpin=C.sha(folder/'manifest.json');target=out/'restored.bin'
 run('restore',folder,target,'--manifest-sha256',manifestpin,'--library',library,'--maximum-new-chunks',1);assert not target.exists();part=target.with_name(target.name+'.partial');assert part.stat().st_size==16384*72
 # A killed write may leave uncommitted tail bytes past the durable checkpoint.
 with part.open('ab')as f:f.write(b'uncommitted-tail')
 run('restore',folder,target,'--manifest-sha256',manifestpin,'--library',library);assert C.sha(target)==sourcepin and target.read_bytes()==sample.read_bytes();stamp=target.stat().st_mtime_ns
 run('restore',folder,target,'--manifest-sha256',manifestpin,'--library',library);assert target.stat().st_mtime_ns==stamp
 tests=['gap_cannot_seal','completed_encoder_chunks_reused_unchanged','orphan_payload_preserved','uncommitted_restore_tail_recovered','exact_existing_target_reused']
 wrong=out/'wrong-pin.bin';run('restore',folder,wrong,'--manifest-sha256','0'*64,'--library',library,success=False);assert not wrong.exists();tests.append('wrong_external_pin_rejected')
 corrupt=out/'corrupt-transport';shutil.copytree(folder,corrupt);data=corrupt/'chunk-00000001.zst';b=bytearray(data.read_bytes());b[-1]^=1;data.write_bytes(b);badtarget=out/'must-not-publish.bin';run('restore',corrupt,badtarget,'--manifest-sha256',manifestpin,'--library',library,success=False);assert not badtarget.exists();tests.append('corrupt_compressed_chunk_rejected')
 coherent=out/'coherently-rebound-chunk';shutil.copytree(folder,coherent);receipt=coherent/'chunk-00000001.json';r=C.read(receipt);r['raw_sha256']='0'*64;receipt.write_bytes(C.packed(r));run('seal',coherent,'--identity-sha256',pin,'--library',library,success=False);tests.append('coherently_rebound_wrong_raw_digest_rejected')
 badprefix=out/'bad-prefix.bin';run('restore',folder,badprefix,'--manifest-sha256',manifestpin,'--library',library,'--maximum-new-chunks',1);part=badprefix.with_name(badprefix.name+'.partial');b=bytearray(part.read_bytes());b[12]^=1;part.write_bytes(b);run('restore',folder,badprefix,'--manifest-sha256',manifestpin,'--library',library,success=False);assert not badprefix.exists();tests.append('corrupt_committed_resume_prefix_rejected')
 changed=out/'changed-source.bin';b=bytearray(sample.read_bytes());b[25]^=1;changed.write_bytes(b);run('encode',changed,folder,'--identity-sha256',pin,'--library',library,success=False);tests.append('changed_source_cannot_reuse_completed_chunk')
 report=dict(status='PASS',actual_records=50003,source_offset_records=1048576,original_source_sha256=C.sha(source),sample_sha256=sourcepin,restored_sha256=C.sha(target),source_file_unchanged=True,transport_identity_sha256=pin,complete_manifest_sha256=manifestpin,tests=tests,commands=commands,source_sha256={str(p.relative_to(D)):C.sha(p)for p in[H/'codec.py',H/'shuffle.cpp',H/'build.py',pathlib.Path(__file__).resolve()]},native_binary_sha256=C.sha(library),native_build_sha256=C.sha(library.with_suffix(library.suffix+'.build.json')),scope='Reversible transport only; all successful reconstructed bytes match the real canonical input exactly. No classification or ancestry claim is added.')
 (out/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='PASS',sha256=C.sha(out/'audit.json'),tests=len(tests))))
if __name__=='__main__':main()
