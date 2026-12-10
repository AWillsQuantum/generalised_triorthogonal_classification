#!/bin/bash
set -euo pipefail
umask 077
cluster=$1
snapshot=$2
original_snapshot=$3
original_build=$4
profile=$5
campaign=$6
selection=$7
shards=$8
cpus=$9
memory_gib=${10}
level_workers=${11:-16}
group_workers=${12:-1}
tensor_workers=${13:-1}
run_seconds=${14:-14400}
level_seconds=${15:-10800}
operation_seconds=${16:-7200}
raw_name=${17:-raw-worker-layers}
tensor_name=${18:-tensor-worker-q13}
watch=${19:-no}
project=$(cd "$HOME/distance_two_classification" && pwd -P)
case "$cluster" in
 engaging) scratch="$HOME/orcd/scratch/distance_two_classification";;
 perlmutter) scratch="$SCRATCH/distance_two_classification";;
 *) exit 2;;
esac
run="$project/source/$snapshot"
original="$project/source/$original_snapshot"
processor="$run/distance_two_classification/baseline/grouped_levels"
helpers="$run/distance_two_classification/verification/spanning_tensor"
source_build="$scratch/build/$original_build"
case "$profile" in
 25-26) domain="$original/distance_two_classification/data/tasks25-26.json"; survivors="$original/distance_two_classification/analysis/logical-survivors25-26.json";;
 27-28) domain="$original/distance_two_classification/baseline/tasks27-28.json"; survivors="$original/distance_two_classification/baseline/logical-survivors27-28.json";;
 29) domain="$original/distance_two_classification/baseline/tasks29.json"; survivors="$original/distance_two_classification/baseline/logical-survivors29.json";;
 *) exit 2;;
esac
if (( cpus > ${SLURM_CPUS_PER_TASK:-$cpus} )); then echo 'CPU budget exceeds Slurm allocation' >&2; exit 2; fi
if [[ -n ${SLURM_MEM_PER_NODE:-} ]] && (( SLURM_MEM_PER_NODE > 0 && memory_gib*1024 > SLURM_MEM_PER_NODE )); then echo 'RAM budget exceeds Slurm allocation' >&2; exit 2; fi
py="$project/env/bin/python"
gmp_package=$("$py" -c 'import gmpy2,pathlib;print(pathlib.Path(gmpy2.__file__).parent)')
gmp_library=$(find "$(dirname "$gmp_package")/gmpy2.libs" -name 'libgmp-*.so*' -print -quit)
export LD_LIBRARY_PATH="$(dirname "$gmp_library"):${LD_LIBRARY_PATH:-}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
build="$scratch/build/grouped-$snapshot"
mkdir -p "$build"
(
 flock 9
 if [[ ! -f "$build/checked-bliss/build.json" ]]; then
  "$py" -B "$run/distance_two_classification/verification/canonical_scaling/q14/build_checked.py" \
   --library-only --bliss-source "$scratch/build/upstream/dependencies/bliss-0.77/src" \
   --gmp-include "$gmp_package" --output "$build/checked-bliss"
 fi
 "$py" -B "$processor/build.py" --native "$project/source/code/code/native" \
  --native-build "$scratch/build/upstream" --checked-bliss-build "$build/checked-bliss" \
  --helpers-root "$helpers" --gmp-include "$gmp_package" --gmp-library "$gmp_library" \
  --output "$build/group-worker"
) 9>"$build/lock"
extra=()
case "$selection" in
 available) ;;
 survivors) extra+=(--selection "$survivors");;
 *) extra+=(--selection "$selection");;
esac
if [[ "$watch" == yes ]]; then extra+=(--watch); fi
"$py" -B "$processor/driver.py" "$domain" "$scratch/results/$campaign" \
 --raw-worker "$source_build/$raw_name" --tensor "$source_build/$tensor_name" \
 --group-worker "$build/group-worker" --helpers-root "$helpers" \
 --shards "$shards" --shard-index "${SLURM_ARRAY_TASK_ID:-0}" \
 --cpus "$cpus" --memory-gib "$memory_gib" --level-workers "$level_workers" \
 --group-workers "$group_workers" --tensor-workers "$tensor_workers" \
 --seconds "$run_seconds" --level-seconds "$level_seconds" \
 --operation-seconds "$operation_seconds" "${extra[@]}"
