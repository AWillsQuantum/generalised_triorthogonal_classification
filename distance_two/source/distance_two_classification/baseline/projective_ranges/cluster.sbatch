#!/bin/bash
set -euo pipefail
umask 077
site=$1
snapshot=$2
phase=$3
index_hash=${4:-none}
shards=${5:-1}
shard=${6:-0}
workers=${7:-4}
pilot=${8:-16}
case "$site" in
 engaging) task_home=/home/a_wills/distance_two_classification; scratch=/orcd/scratch/orcd/013/a_wills/distance_two_classification ;;
 perlmutter) task_home=/global/homes/a/adam/distance_two_classification; scratch=/pscratch/sd/a/adam/distance_two_classification ;;
 *) exit 2 ;;
esac
python="$task_home/env/bin/python"
source="$task_home/source/$snapshot"
package="$source/distance_two_classification/baseline/projective_ranges"
producer=projective-descent-6dd9531222dd5d1c
disk=projective-disk-b99b6c5eecb4bc2b
old="$task_home/source/$producer/distance_two_classification/baseline/projective_descent"
campaign="$scratch/results/$producer-n28"
output="$scratch/results/$snapshot-n28-q9"
mkdir -p "$output"
"$python" -B - "$source" "$snapshot" <<'PY'
from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]);body=(root/'manifest.json').read_bytes()
assert sys.argv[2]=='projective-ranges-'+hashlib.sha256(body).hexdigest()[:16]
for name,digest in json.loads(body)['sources'].items():
 assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
PY
gmpdir=$("$python" -c 'import gmpy2,pathlib;print(pathlib.Path(gmpy2.__file__).resolve().parents[1]/"gmpy2.libs")')
export LD_LIBRARY_PATH="$gmpdir:${LD_LIBRARY_PATH:-}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
expected=6dd9531222dd5d1c2428bbe5bc3d3488a2d462495c49825badc8ca65d822b388
if [[ "$phase" == index ]]; then
 exec "$python" -B "$package/index.py" "$campaign/q10-ledger.jsonl" "$output/parent-index.json" \
  --producer "$old" --producer-manifest-sha256 "$expected" --chunk 64 \
  --validator "$scratch/build/$disk/physical" \
  --validator-source "$task_home/source/$disk/distance_two_classification/baseline/projective_disk"
elif [[ "$phase" == native ]]; then
 exec "$python" -B "$package/run.py" "$output/parent-index.json" "$campaign/q10-ledger.jsonl" "$output" \
  --expected-index-sha256 "$index_hash" --producer "$old" --producer-manifest-sha256 "$expected" \
  --worker "$scratch/build/$producer/worker" --workers "$workers" --shards "$shards" --shard "$shard" \
  --pilot-ranges "$pilot" --seconds 480
else
 exit 2
fi
