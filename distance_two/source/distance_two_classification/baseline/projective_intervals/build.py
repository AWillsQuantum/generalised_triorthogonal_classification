"""Derive the collision-pruned worker from the pinned length-31 native binary."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def replace_once(text,anchor,replacement):
    assert text.count(anchor)==1,anchor
    return text.replace(anchor,replacement)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent',type=Path)
    parser.add_argument('output',type=Path)
    a=parser.parse_args()
    a.parent=a.parent.resolve();a.output=a.output.resolve();a.output.parent.mkdir(parents=True,exist_ok=True)
    receipt=a.parent.with_suffix('.build.json');parent=json.loads(receipt.read_bytes())
    assert __debug__ and parent['binary_sha256']==sha(a.parent)
    here=Path(__file__).resolve().parent
    cmd=list(parent['inputs']['command'])
    index=next(i for i,x in enumerate(cmd) if x.endswith('/raw_worker.cpp'))
    original=Path(cmd[index]);canonical=Path(cmd[index+1]);header=canonical.with_suffix('.hpp')
    assert canonical.name=='marked_code_canonical.cpp'
    dependencies=parent['inputs']
    assert sha(original.parent/'production-source-manifest.json')==dependencies['production_manifest_sha256']
    objects=dependencies['native_objects']
    assert set(cmd[index+2:-4])==set(objects)
    for group in (objects,dependencies['bliss_headers']):
        for filename,digest in group.items():
            assert sha(Path(filename))==digest,filename
    assert sha(Path(cmd[-4]))==dependencies['bliss_library_sha256']
    assert sha(Path(cmd[-3]))==dependencies['gmp_library_sha256']
    native_build=Path(next(iter(objects))).parent
    assert sha(native_build/'verification.json')==dependencies['native_build_verification_sha256']
    includes=[Path(v[2:]) for v in cmd[:index] if v.startswith('-I')]
    native=next(p.parent for p in includes if (p/'utsp/native_core.hpp').exists())
    for name,digest in dependencies['sources'].items():
        path=native/name.removeprefix('code/code/native/') if name.startswith('code/code/native/') else original.parents[3]/name
        assert sha(path)==digest,name
    verification=json.loads((native_build/'verification.json').read_bytes())
    for source in (native/'include/utsp').glob('*.hpp'):
        assert sha(source)==verification['source_sha256'][str(source.relative_to(native))]
    gmp_header=next(p/'gmp.h' for p in includes if (p/'gmp.h').exists())
    pins=json.loads((here/'parent-hashes.json').read_bytes())
    assert all(sha(path)==pins[path.name] for path in (original,canonical,header))
    raw=original.read_text()
    raw=replace_once(raw,'const auto space=label_space(n,checks);',
        'if (checks.size()<2 || checks.size()>4) throw std::runtime_error("Supported check ranks are two through four");\n        const auto space=label_space(n,checks);')
    raw=replace_once(raw,r'\"kind\":\"census\"',r'\"kind\":\"projective_census\"')
    raw=replace_once(raw,r'\"representatives\":',r'\"visited_representatives\":')
    raw=replace_once(raw,r'\"weighted_subspaces\":',r'\"weighted_visited_subspaces\":')
    body=canonical.read_text()
    body=replace_once(body,'namespace d2_layers {','#include "feasible.hpp"\nnamespace d2_layers {')
    anchor='            const auto vector_representatives = vector_orbit_representatives('
    body=replace_once(body,anchor,
        '            const ProjectiveExtensions viability(label_space,parent_label_rows,extension_label_lifts,dimension-child_dimension);\n'
        '            if (!viability.possible()) return;\n'+anchor)
    anchor='            for (const auto representative : vector_representatives) {'
    body=replace_once(body,anchor,anchor+'\n              if (!viability.admits(representative)) continue;')
    sources={'raw.cpp':raw,'marked.cpp':body,'marked_code_canonical.hpp':header.read_text(),'feasible.hpp':(here/'feasible.hpp').read_text()}
    for name,value in sources.items():
        dest=a.output.parent/name
        if dest.exists():
            assert dest.read_text()==value,name
        else:
            dest.write_text(value)
    new_cmd=[*cmd[:index],'-I'+str(original.parent),str(a.output.parent/'raw.cpp'),str(a.output.parent/'marked.cpp'),*cmd[index+2:-2],'-o',str(a.output)]
    build_sources={name:sha(a.output.parent/name) for name in sources}
    metadata=dict(parent_build_sha256=sha(receipt),parent_sources=pins,sources=build_sources,
                  builder_sha256=sha(Path(__file__)),gmp_header_sha256=sha(gmp_header),command=new_cmd)
    out=a.output.with_suffix('.build.json')
    if out.exists():
        old=json.loads(out.read_bytes());assert old['inputs']==metadata and old['binary_sha256']==sha(a.output);return
    subprocess.run(new_cmd,check=True)
    out.write_text(json.dumps(dict(inputs=metadata,binary_sha256=sha(a.output)),indent=2)+'\n')

if __name__=='__main__':main()
