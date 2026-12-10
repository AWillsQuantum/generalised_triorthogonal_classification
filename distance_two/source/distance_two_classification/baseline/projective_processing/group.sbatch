#!/bin/bash
set -euo pipefail
umask 077
site=$1
snapshot=$2
raw_campaign=$3
k=$4
workers=$5
memory=$6
case "$site" in
 engaging) task_home=/home/a_wills/distance_two_classification; scratch=/orcd/scratch/orcd/013/a_wills/distance_two_classification ;;
 perlmutter) task_home=/global/homes/a/adam/distance_two_classification; scratch=/pscratch/sd/a/adam/distance_two_classification ;;
 *) exit 2 ;;
esac
python="$task_home/env/bin/python"
source="$task_home/source/$snapshot"
package="$source/distance_two_classification/baseline/projective_processing"
"$python" -B - "$source" "$snapshot" <<'PY'
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1]);b=(p/'manifest.json').read_bytes()
assert sys.argv[2]=='projective-processing-'+hashlib.sha256(b).hexdigest()[:16]
for name,expected in json.loads(b)['sources'].items():assert hashlib.sha256((p/name).read_bytes()).hexdigest()==expected,name
PY
gmpdir=$("$python" -c 'import gmpy2,pathlib;print(pathlib.Path(gmpy2.__file__).resolve().parents[1]/"gmpy2.libs")')
export LD_LIBRARY_PATH="$gmpdir:${LD_LIBRARY_PATH:-}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec "$python" -B "$package/adapter.py" --memory-gib "$memory" -- \
 group "$scratch/results/$raw_campaign" "$source/tasks/n28-q$k.json" "$scratch/results/$snapshot-n28" \
 --helpers "$source/distance_two_classification/verification/spanning_tensor" \
 --group "$scratch/build/grouped-grouped-664960beb2b6c6e2/group-worker" \
 --tensor "$scratch/build/length30-31-length31-b98aab1811292c27/tensor-worker-length31" \
 --workers "$workers" --shards 32 --seconds 900
