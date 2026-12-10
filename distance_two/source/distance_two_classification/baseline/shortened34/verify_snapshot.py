import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]);manifest=root/'manifest.json';assert hashlib.sha256(manifest.read_bytes()).hexdigest()==sys.argv[2]
for name,digest in json.loads(manifest.read_bytes())['files'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
