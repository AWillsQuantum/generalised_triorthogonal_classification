#!/bin/bash
set -euo pipefail
umask 077
snapshot=$1
task_home=/home/a_wills/distance_two_classification
scratch=/orcd/scratch/orcd/013/a_wills/distance_two_classification
python="$task_home/env/bin/python"
source="$task_home/source/$snapshot"
package="$source/distance_two_classification/baseline/projective_buckets"
"$python" -B - "$source" "$snapshot" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1]);body=(p/'manifest.json').read_bytes()
assert sys.argv[2]=='projective-buckets-'+hashlib.sha256(body).hexdigest()[:16]
for name,digest in json.loads(body)['sources'].items():assert hashlib.sha256((p/name).read_bytes()).hexdigest()==digest,name
PY
range=projective-ranges-9ff980ec315f544b
producer=projective-descent-6dd9531222dd5d1c
campaign="$scratch/results/$range-n28-q9"
exec "$python" -B "$package/pipeline.py" partition "$campaign" \
 --index "$campaign/parent-index.json" --index-sha256 3bb94222e5b7027c6a22afc9c7e443876ed5ba35853b947b2849d9ebe7195838 \
 --range-package "$task_home/source/$range/distance_two_classification/baseline/projective_ranges" \
 --range-manifest-sha256 9ff980ec315f544bbc894edf534d359486fd4d3809f16d7e57caa8c8ff098c20 \
 --producer "$task_home/source/$producer/distance_two_classification/baseline/projective_descent" \
 --producer-manifest-sha256 6dd9531222dd5d1c2428bbe5bc3d3488a2d462495c49825badc8ca65d822b388 \
 --worker "$scratch/build/$producer/worker" --buckets 64 --maximum-spool-gib 220 --seconds 6900
