"""Build the q14 fallback tools with the checked Bliss archive from the original normalizer."""
import argparse
import json
import shlex
import subprocess
from pathlib import Path
from normalize import sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=["kernel14", "equivalence14"])
    args = parser.parse_args()
    original = HERE.parent / "intrinsic_normalization"
    recipe = json.loads((original / "build.json").read_bytes())
    for name, pin in recipe["libraries"].items():
        assert sha(ROOT/name) == pin
    assert sha(original/"normalize.cpp") == recipe["code_sha256"]
    source = HERE / (args.program + ".cpp")
    tool = HERE / args.program
    command = [str(source.relative_to(ROOT)) if arg.endswith("/intrinsic_normalization/normalize.cpp")
               else str(tool.relative_to(ROOT)) if arg.endswith("/intrinsic_normalization/normalize")
               else arg for arg in recipe["command"]]
    subprocess.run(command, cwd=ROOT, check=True)
    dependencies = [source, HERE/"kernel14.hpp", HERE.parent/"unit30_output/kernel_colors.hpp",
                    original/"normalize.cpp", original/"build.json"]
    report = dict(command=command, binary_sha256=sha(tool),
                  sources={str(path.relative_to(ROOT)): sha(path) for path in dependencies})
    tool.with_suffix(".build.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
