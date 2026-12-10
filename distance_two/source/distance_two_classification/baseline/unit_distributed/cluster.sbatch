#!/bin/bash
set -euo pipefail
umask 077
cluster=$1
snapshot=$2
campaign=$3
mode=$4
n=$5
q=$6
workers=$7
seconds=$8
shards=${9:-1}
shard_index=${10:-0}
segment_size=${11:-256}
memory_gib=${12:-32}
project=$(cd "$HOME/distance_two_classification" && pwd -P)
case "$cluster" in
 engaging) scratch="$HOME/orcd/scratch/distance_two_classification";;
 perlmutter) scratch="$SCRATCH/distance_two_classification";;
 *) exit 2;;
esac
source="$project/source/$snapshot"
program="$source/distance_two_classification/baseline/unit_distributed"
build="$scratch/build/unit-distributed-$snapshot"
output="$scratch/results/$campaign"
py="$project/env/bin/python"
gmp_package=$("$py" -c 'import gmpy2,pathlib;print(pathlib.Path(gmpy2.__file__).parent)')
gmp_library=$(find "$(dirname "$gmp_package")/gmpy2.libs" -name 'libgmp-*.so*' -print -quit)
export LD_LIBRARY_PATH="$(dirname "$gmp_library"):${LD_LIBRARY_PATH:-}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p "$build" "$output/ledgers" "$output/indexes" "$output/shards"
(
 flock 9
 "$py" -B "$program/build.py" --native "$project/source/code/code/native" \
  --native-build "$scratch/build/upstream" --gmp-include "$gmp_package" \
  --gmp-library "$gmp_library" --output "$build/worker"
) 9>"$build/lock"
case "$mode" in
 seed)
  "$py" -B "$program/driver.py" export "$output/ledgers/n$n-q$q.jsonl" \
   --n "$n" --q "$q" --checks "$(( (1 << n) - 1 ))" --threads "$workers" --seconds "$seconds" --worker "$build/worker"
  "$py" -B "$program/indexed.py" index "$output/ledgers/n$n-q$q.jsonl" "$output/indexes/n$n-q$q" --segment-size "$segment_size";;
 batch)
  "$py" -B "$program/batch.py" "$output/indexes/n$n-q$q/index.json" "$output/shards/n$n-q$((q+1))" \
   --worker "$build/worker" --workers "$workers" --memory-gib "$memory_gib" --worker-memory-gib 4 \
   --shards "$shards" --shard-index "$shard_index" --seconds "$seconds" --segment-seconds 1200;;
 *) echo 'Unknown distributed phase' >&2;exit 2;;
esac
