"""Actual canonical bytes: direct/byte/bit shuffle zstd sizes and exact replay."""
import ctypes,hashlib,json,pathlib,platform,random,shutil,subprocess,time
import zstandard as zstd
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def transform(lib,body,n,bits,inverse):
 size=72*n if inverse or not bits else 576*((n+7)//8);out=ctypes.create_string_buffer(size);code=lib.shuffle72(body,out,n,bits,inverse);assert code==0;return out.raw
def main():
 output=H/'benchmark.json';assert not output.exists();src=H/'shuffle.cpp';library=H/('shuffle.dylib'if platform.system()=='Darwin'else'shuffle.so');compiler=shutil.which('c++');cmd=[compiler,'-std=c++17','-O3','-shared','-fPIC',str(src),'-o',str(library)];subprocess.run(cmd,check=True);lib=ctypes.CDLL(str(library));lib.shuffle72.argtypes=[ctypes.c_char_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int,ctypes.c_int];lib.shuffle72.restype=ctypes.c_int
 rng=random.Random(7211)
 for n in[0,1,2,7,8,9,31,128,511]:
  raw=rng.randbytes(72*n)
  for bits in[0,1]:
   encoded=transform(lib,raw,n,bits,False);assert transform(lib,encoded,n,bits,True)==raw
   if bits:
    groups=(n+7)//8;expected=bytes(sum(((raw[72*(8*g+j)+b]>>bit)&1)<<j for j in range(8)if 8*g+j<n)for b in range(72)for bit in range(8)for g in range(groups));assert encoded==expected
   else:assert encoded==b''.join(raw[b::72]for b in range(72))
 source=D/'data/unit30-q11-compact-pm62920946/union.bin';manifest=source.with_name('manifest.json');m=json.loads(manifest.read_bytes());assert source.stat().st_size%72==0 and sha(source)==m['union_sha256'];records=source.stat().st_size//72;chunk=1048576;offsets=[0,(records//2//chunk)*chunk,records-chunk];measurements=[]
 with source.open('rb')as f:
  for first in offsets:
   f.seek(first*72);raw=f.read(chunk*72);assert len(raw)==chunk*72;rawsha=hashlib.sha256(raw).hexdigest()
   for mode in['direct','byte','bit']:
    start=time.perf_counter();encoded=raw if mode=='direct'else transform(lib,raw,chunk,mode=='bit',False);encode_seconds=time.perf_counter()-start
    for level in[1,3,6]:
     start=time.perf_counter();compressed=zstd.ZstdCompressor(level=level,threads=0).compress(encoded);compression_seconds=time.perf_counter()-start
     start=time.perf_counter();decoded=zstd.ZstdDecompressor().decompress(compressed,max_output_size=len(encoded));decompression_seconds=time.perf_counter()-start
     start=time.perf_counter();restored=decoded if mode=='direct'else transform(lib,decoded,chunk,mode=='bit',True);decode_seconds=time.perf_counter()-start;assert restored==raw and hashlib.sha256(restored).hexdigest()==rawsha
     item=dict(first_record=first,records=chunk,mode=mode,zstd_level=level,raw_bytes=len(raw),compressed_bytes=len(compressed),bytes_per_record=len(compressed)/chunk,encode_seconds=encode_seconds,compression_seconds=compression_seconds,decompression_seconds=decompression_seconds,decode_seconds=decode_seconds,raw_sha256=rawsha,compressed_sha256=hashlib.sha256(compressed).hexdigest());measurements.append(item);print(json.dumps({k:item[k]for k in('first_record','mode','zstd_level','bytes_per_record','encode_seconds','compression_seconds','decode_seconds')}),flush=True)
 summary=[]
 for mode in['direct','byte','bit']:
  for level in[1,3,6]:
   rows=[r for r in measurements if(r['mode'],r['zstd_level'])==(mode,level)];n=sum(r['records']for r in rows);b=sum(r['compressed_bytes']for r in rows);pack=sum(r['encode_seconds']+r['compression_seconds']for r in rows);unpack=sum(r['decode_seconds']+r['decompression_seconds']for r in rows);summary.append(dict(mode=mode,zstd_level=level,bytes_per_record=b/n,encode_raw_MiB_per_second=72*n/1048576/pack,decode_raw_MiB_per_second=72*n/1048576/unpack,estimated_100m_compressed_GiB=b/n*100000000/1073741824,estimated_transfer_seconds_at_4_34_MBps=b/n*100000000/4340000))
 report=dict(status='PASS',source=str(source.relative_to(D)),source_sha256=m['union_sha256'],source_records=records,chunk_records=chunk,sampled_offsets=offsets,total_actual_records_benchmarked=chunk*len(offsets),independent_small_reference_cases=18,source_code_sha256=sha(src),benchmark_source_sha256=sha(pathlib.Path(__file__).resolve()),binary_sha256=sha(library),build_command=cmd,compiler_version=subprocess.check_output([compiler,'--version'],text=True),platform=platform.platform(),zstandard_version=zstd.__version__,summary=summary,measurements=measurements,scope='Exact reversible encoding of opaque72-byte canonical records; no scientific record or official file is modified. Timing is local single-thread compression, not cluster throughput. Each restored chunk is byte-identical and independently SHA-verified.')
 output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='PASS',sha256=sha(output),summary=summary)),flush=True)
if __name__=='__main__':main()
