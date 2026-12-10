#!/bin/bash
set -euo pipefail
umask 077
cluster=$1
snapshot=$2
n=$3
k=$4
workers=$5
seconds=$6
chunk=${7:-8}
case "$cluster" in
 engaging) task_home=/home/a_wills/distance_two_classification; task_scratch=/orcd/scratch/orcd/013/a_wills/distance_two_classification ;;
 perlmutter) task_home=/global/homes/a/adam/distance_two_classification; task_scratch=/pscratch/sd/a/adam/distance_two_classification ;;
 *) exit 2 ;;
esac
source_root="$task_home/source/$snapshot"
package="$source_root/distance_two_classification/baseline/projective_descent"
python="$task_home/env/bin/python"
build="$task_scratch/build/$snapshot"
campaign="$task_scratch/results/$snapshot-n$n"
gmp_include=$("$python" -c 'import gmpy2,pathlib;print(pathlib.Path(gmpy2.__file__).parent)')
gmp_library=$(find "$(dirname "$gmp_include")/gmpy2.libs" -name 'libgmp-*.so*' -print -quit)
export LD_LIBRARY_PATH="$(dirname "$gmp_library"):${LD_LIBRARY_PATH:-}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p "$build"
(
 flock 9
 "$python" -B "$package/build.py" --native "$task_home/source/code/code/native" \
   --native-build "$task_scratch/build/upstream" --gmp-include "$gmp_include" \
   --gmp-library "$gmp_library" --output "$build/worker"
) 9>"$build/lock"
if [[ "$k" == "$((n/2-1))" ]]; then
 seed=$(printf 'q%02d-ledger.jsonl' "$k")
 inputs=(--seed "$source_root/distance_two_classification/verification/selfdual-seeds/n$n/$seed")
else
 parent=$(printf 'q%02d-ledger.jsonl' "$((k+1))")
 inputs=(--parent "$campaign/$parent")
fi
exec "$python" -B "$package/level.py" "$n" "$k" "$campaign" "${inputs[@]}" \
 --worker "$build/worker" --chunk "$chunk" --workers "$workers" \
 --seconds "$seconds" --job-seconds "$seconds"
