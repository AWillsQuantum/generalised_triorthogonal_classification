"""Throughput-only compact encoding benchmark; never a completeness receipt."""
import argparse,hashlib,io,json,struct,time,zlib
from pathlib import Path
import zstandard
from core import sha,sources,packed
def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 streams=[(a.output/f'bucket-{i:03}.bin').open('wb',buffering=1<<20)for i in range(64)];digest=hashlib.sha256();count=size=0;keystruct=struct.Struct('>14I');started=time.monotonic();cpu=time.process_time()
 try:
  with a.source.open('rb')as source,zstandard.ZstdDecompressor().stream_reader(source)as decoder,io.BufferedReader(decoder,buffer_size=1<<20)as reader:
   for line in reader:
    digest.update(line);size+=len(line);row=json.loads(line)
    if row['kind']=='projective_complete':continue
    assert row['kind']=='projective_orbit'and len(row['key'])==14
    key=keystruct.pack(*row['key']);streams[zlib.crc32(key)&63].write(key+row['automorphism_order'].to_bytes(16,'big'));count+=1
 finally:
  for stream in streams:stream.close()
 elapsed=time.monotonic()-started;result=dict(scope='throughput_only_no_classification_claim',source=str(a.source),source_sha256=sha(a.source),native_stdout_sha256=digest.hexdigest(),records=count,raw_bytes=size,
  binary_bytes=count*72,wall_seconds=elapsed,cpu_seconds=time.process_time()-cpu,records_per_second=count/elapsed,producer_sources=sources())
 (a.output/'benchmark.json').write_bytes(packed(result));print(json.dumps(result))
if __name__=='__main__':main()
