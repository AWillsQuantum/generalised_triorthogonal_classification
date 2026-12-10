"""Build the q11 adapter from the same reviewed search used on q12, with pinned inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
VERIFY = HERE.parents[1]


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checked", type=Path, required=True)
    parser.add_argument("--gmp-include", type=Path, required=True)
    parser.add_argument("--gmp-library", type=Path, required=True)
    parser.add_argument("--cxx", default="c++")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    parent = VERIFY / "unit30_output"
    original = parent / "isomorphism12kernel.cpp"
    pinned = json.loads((parent / "isomorphism12kernel.build.json").read_bytes())
    codec = VERIFY / "unit_native_output/normalize_pinned.cpp"
    kernel = parent / "kernel_colors.hpp"
    assert sha(original) == pinned["source_sha256"]
    assert sha(codec) == pinned["included_normalizer_sha256"]
    assert sha(kernel) == pinned["header_sha256"]
    lib = args.checked / "libbliss-checked.a"
    assert sha(lib) == json.loads((args.checked / "build.json").read_bytes())["library_sha256"]
    # Extract the unmodified Search and inverse_images definitions, leaving the q12 CLI in its original file.
    code = original.read_text()
    source = code[code.index("struct Search {"):code.index("int main()")]
    assert code.count("struct Search {") == code.count("int main()") == 1
    inputs = [original, codec, kernel, HERE / "compare.cpp", Path(__file__), lib, args.gmp_library]
    pins = {p.name: sha(p) for p in inputs}
    compiler = subprocess.check_output([args.cxx, "--version"], text=True).splitlines()[0]
    out = args.out.resolve()
    staged = out.with_suffix(".build.json")
    if staged.is_file():
        old = json.loads(staged.read_bytes())
        assert old["sources"] == pins and old["binary_sha256"] == sha(out) and old["compiler"] == compiler
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmpdir:
        tmp = Path(tmpdir)
        (tmp / "solver.inc").write_text(source)
        cmd = [args.cxx, "-O3", "-std=c++20", "-DBLISS_USE_GMP", "-I" + str(tmp),
               "-I" + str(args.gmp_include), "-I" + str(args.checked / "include"), str(HERE / "compare.cpp"),
               str(lib), str(args.gmp_library), "-o", str(tmp / "compare")]
        subprocess.run(cmd, check=True)
        (tmp / "compare").replace(out)
        record = dict(sources=pins, compiler=compiler, binary_sha256=sha(out), solver_sha256=sha(tmp / "solver.inc"))
        (tmp / "build.json").write_text(json.dumps(record, indent=2) + "\n")
        (tmp / "build.json").replace(staged)


if __name__ == "__main__":
    main()
