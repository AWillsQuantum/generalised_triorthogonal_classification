#!/bin/bash
set -euo pipefail
umask 077
cluster=$1
snapshot=$2
campaign=$3
worker_dir=$4
n=$5
q=$6
workers=$7
shards=$8
shard_index=$9
seconds=${10}
memory_gib=${11}
project=$(cd "$HOME/distance_two_classification" && pwd -P)
case "$cluster" in
 engaging) scratch="$HOME/orcd/scratch/distance_two_classification";;
 perlmutter) scratch="$SCRATCH/distance_two_classification";;
 *) exit 2;;
esac
program="$project/source/$snapshot/distance_two_classification/baseline/unit_distributed"
py="$project/env/bin/python"
gmp_package=$("$py" -c 'import gmpy2,pathlib;print(pathlib.Path(gmpy2.__file__).parent)')
gmp_library=$(find "$(dirname "$gmp_package")/gmpy2.libs" -name 'libgmp-*.so*' -print -quit)
export LD_LIBRARY_PATH="$(dirname "$gmp_library"):${LD_LIBRARY_PATH:-}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$py" -B -c 'from pathlib import Path;import sys,json,hashlib;p=Path(sys.argv[1]);assert hashlib.sha256(p.read_bytes()).hexdigest()==json.loads(p.with_suffix(".build.json").read_text())["binary_sha256"]' "$scratch/build/$worker_dir/worker"
"$py" -B "$program/batch.py" "$scratch/results/$campaign/indexes/n$n-q$q/index.json" \
 "$scratch/results/$campaign/shards/n$n-q$((q+1))" --worker "$scratch/build/$worker_dir/worker" \
 --workers "$workers" --memory-gib "$memory_gib" --worker-memory-gib 4 \
 --shards "$shards" --shard-index "$shard_index" --seconds "$seconds" --segment-seconds 120
