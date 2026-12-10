"""Build an ordered parallel physical replay on the immutable sorted-set audit."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent/"projective_distributed"
AUDIT_SHA = "3d76138df5dcb4499383008a44b6347312b84df6697f612418158473431abb2e"
PHYSICAL_SHA = "0cc976678e6817552593755ec504b9d7a26b58698475f34cc9d8c13012dba6bb"
SCHEMA = "d2-projective-ordered-parallel-physical-build-v1"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def sources():
    return {p.name:sha(p) for p in (ORIGINAL/"audit.cpp",ORIGINAL/"physical_pinned.cpp",
                                     HERE/"ordered_physical.hpp",Path(__file__))}


def generated():
    pins = sources()
    assert pins["audit.cpp"] == AUDIT_SHA and pins["physical_pinned.cpp"] == PHYSICAL_SHA
    code = (ORIGINAL/"audit.cpp").read_text()
    changes = (
        ("int main(int argc,char**argv){", '#include "ordered_physical.hpp"\nint main(int argc,char**argv){'),
        ("  while(!heap.empty()){", "  OrderedPhysical pipeline(n,k,histogram,rank_output);\n  while(!heap.empty()){"),
        ("""   if(do_physical){const unsigned rank=physical(expected.key,n,k);histogram[rank]=checked_increment(histogram[rank]);
    if(rank_output.is_open()){rank_output.put(char(rank));if(!rank_output)throw std::runtime_error("Rank sidecar write failed");}}""",
         "   if(do_physical)pipeline.add(expected.key);"),
        ("  Record trailing{};", "  pipeline.finish();\n  Record trailing{};"),
    )
    for original,replacement in changes:
        assert code.count(original)==1, original
        code=code.replace(original,replacement)
    return code.encode()


def checker(path,build_pin):
    path=Path(path)
    receipt=path.with_suffix(".build.json")
    if sha(receipt)!=build_pin:
        raise ValueError("Changed parallel audit build receipt")
    record=json.loads(receipt.read_bytes())
    if (record["schema"]!=SCHEMA or record["sources"]!=sources() or sha(path)!=record["binary_sha256"]
            or record["generated_audit_sha256"]!=hashlib.sha256(generated()).hexdigest()):
        raise ValueError("Changed parallel audit binary, generated audit, or scientific source")
    return dict(schema=SCHEMA,binary_sha256=record["binary_sha256"],build_sha256=build_pin,
                generated_audit_sha256=record["generated_audit_sha256"],sources=record["sources"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx",default="c++")
    parser.add_argument("out",type=Path)
    a=parser.parse_args()
    out=a.out.resolve()
    receipt=out.with_suffix(".build.json")
    if receipt.exists():
        checker(out,sha(receipt))
        return
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        scratch=Path(tmp)
        cpp=scratch/"audit_parallel.cpp"
        cpp.write_bytes(generated())
        binary=scratch/"audit"
        flags=["-O3","-std=c++20","-pthread","-I"+str(HERE),"-I"+str(ORIGINAL)]
        subprocess.run([a.cxx,*flags,str(cpp),"-o",str(binary)],check=True)
        record=dict(schema=SCHEMA,sources=sources(),binary_sha256=sha(binary),generated_audit_sha256=sha(cpp),
                    compiler=subprocess.check_output([a.cxx,"--version"],text=True).splitlines()[0],flags=flags)
        (scratch/"receipt.json").write_text(json.dumps(record,indent=2)+"\n")
        binary.replace(out)
        (scratch/"receipt.json").replace(receipt)
    checker(out,sha(receipt))


if __name__=="__main__":
    main()
