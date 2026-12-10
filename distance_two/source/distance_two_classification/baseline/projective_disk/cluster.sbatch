#!/bin/bash
set -euo pipefail
umask 077
site=$1
snapshot=$2
producer=$3
n=$4
k=$5
phase=$6
workers=$7
seconds=$8
case "$site" in
 engaging) task_home=/home/a_wills/distance_two_classification; scratch=/orcd/scratch/orcd/013/a_wills/distance_two_classification ;;
 perlmutter) task_home=/global/homes/a/adam/distance_two_classification; scratch=/pscratch/sd/a/adam/distance_two_classification ;;
 *) exit 2 ;;
esac
python="$task_home/env/bin/python"
source="$task_home/source/$snapshot"
package="$source/distance_two_classification/baseline/projective_disk"
old="$task_home/source/$producer/distance_two_classification/baseline/projective_descent"
campaign="$scratch/results/$producer-n$n"
"$python" -B - "$source" "$snapshot" <<'PY'
import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]);body=(root/'manifest.json').read_bytes()
assert sys.argv[2]=='projective-disk-'+hashlib.sha256(body).hexdigest()[:16]
for name,expected in json.loads(body)['sources'].items():
 assert hashlib.sha256((root/name).read_bytes()).hexdigest()==expected,name
PY
gmpdir=$("$python" -c 'import gmpy2,pathlib;print(pathlib.Path(gmpy2.__file__).resolve().parents[1]/"gmpy2.libs")')
export LD_LIBRARY_PATH="$gmpdir:${LD_LIBRARY_PATH:-}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
expected=$("$python" -c 'import json,sys;print(json.load(open(sys.argv[1]))["producer_manifest_sha256"])' "$source/manifest.json")
build="$scratch/build/$snapshot"
mkdir -p "$build"
(
 flock 9
 "$python" -B "$package/build.py" --output "$build/physical"
) 9>"$build/lock"
parent=$(printf 'q%02d-ledger.jsonl' "$((k+1))")
exec "$python" -B "$package/continue.py" "$phase" "$n" "$k" "$campaign" \
 --producer "$old" --producer-manifest-sha256 "$expected" --parent "$campaign/$parent" \
 --worker "$scratch/build/$producer/worker" --validator "$build/physical" \
 --workers "$workers" --chunk 8 --seconds "$seconds"
