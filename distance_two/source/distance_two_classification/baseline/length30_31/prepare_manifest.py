"""Freeze the isolated source dependencies before building a new binary identity."""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parent=HERE.parent/'marked_layers/production-source-manifest.json'
    sources=dict(json.loads(parent.read_text())['sources'])
    for name,value in sources.items():
        if sha(ROOT/name)!=value:raise ValueError('Reviewed dependency changed: '+name)
    for path in sorted(HERE.glob('*')):
        if path.suffix in ['.cpp','.hpp','.py']:
            sources[str(path.relative_to(ROOT))]=sha(path)
    result=dict(schema='d2-length30-31-source-manifest-v1',
                parent_manifest_sha256=sha(parent),sources=sources,
                scope=dict(maximum_n=31,maximum_physical_k=14),
                output_schemes=dict(through6='lexicographic',through11='pairing-product-graph-v1',
                                    through13='line-product-graph-v2',at14='invariant-spanning-or-line-graph-v1'))
    path=HERE/'production-source-manifest.json'
    if path.exists():
        if json.loads(path.read_text())!=result:raise ValueError('Existing source freeze differs')
    else:path.write_text(json.dumps(result,indent=2)+'\n')
    print(sha(path))


if __name__=='__main__':main()
