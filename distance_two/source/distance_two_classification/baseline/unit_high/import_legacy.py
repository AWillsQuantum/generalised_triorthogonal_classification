"""Validate a fresh direct-witness download, then append without replacing files."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
spec = importlib.util.spec_from_file_location('independent_basis_replay', D2 / 'baseline/projective_processing/verify.py')
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('download', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--audit', type=Path, required=True)
    args = parser.parse_args()
    if args.audit.exists():
        raise ValueError('Use a new import audit destination')
    identity = json.loads((args.download / 'inputs.json').read_bytes())
    raw_path = D2 / 'verification/selfdual-seeds/n28/q13-raw.jsonl'
    assert identity['raw_sha256'] == sha(raw_path)
    raw = [json.loads(line) for line in raw_path.open()][:-1]
    build = D2 / 'baseline/length30_31/build-engaging/tensor-worker-length31.build.json'
    assert identity['build_sha256'] == sha(build)
    assert identity['tensor_sha256'] == json.loads(build.read_bytes())['binary_sha256']
    inventory = {}
    for path in sorted(args.download.glob('*.json')):
        if path.name != 'inputs.json':
            index = int(path.stem)
            if not 0 <= index < len(raw):
                raise ValueError('Witness outside complete raw level')
            value = json.loads(path.read_bytes()); dimension = raw[index]['intrinsic_k']
            assert value['intrinsic_k'] == dimension and value['witness']['replay_verified']
            expected = 'lexicographic' if dimension <= 6 else 'pairing-product-graph-v1' if dimension <= 11 else 'line-product-graph-v2'
            assert value['canonicalization'] == expected
            verifier.replay_basis(raw[index], value['witness']['basis_in_logical_rows'], dimension, value['output_words'])
        inventory[path.name] = sha(path)
        target = args.destination / path.name
        if target.exists() and sha(target) != inventory[path.name]:
            raise ValueError('Previously fetched immutable witness changed: ' + path.name)
    # Publish only after every input and every prior file has passed.
    args.destination.mkdir(parents=True, exist_ok=True)
    added = []
    for name in inventory:
        target = args.destination / name
        if not target.exists():
            temporary = target.with_suffix('.importing')
            shutil.copyfile(args.download / name, temporary)
            temporary.replace(target)
            added.append(name)
    result = dict(status='PASS', raw_sha256=sha(raw_path), legacy_inputs_sha256=sha(args.download / 'inputs.json'),
        imported_witnesses=len(inventory) - 1, added=added, inventory=inventory,
        source_sha256=sha(Path(__file__)), replay_verifier_sha256=sha(Path(verifier.__file__)),
        build_sha256=sha(build), destination=str(args.destination.resolve().relative_to(D2)))
    args.audit.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key:value for key,value in result.items() if key not in ('inventory','added')}))


if __name__ == '__main__':
    main()
