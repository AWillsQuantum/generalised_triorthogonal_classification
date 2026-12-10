#!/bin/bash
set -euo pipefail
umask 077
producer=$1
supplement=$2
campaign=$3
project=$(cd "$HOME/distance_two_classification" && pwd -P)
scratch="$HOME/orcd/scratch/distance_two_classification"
py="$project/env/bin/python"
gmp_package=$("$py" -c 'import gmpy2,pathlib;print(pathlib.Path(gmpy2.__file__).parent)')
gmp_library=$(find "$(dirname "$gmp_package")/gmpy2.libs" -name 'libgmp-*.so*' -print -quit)
export LD_LIBRARY_PATH="$(dirname "$gmp_library"):${LD_LIBRARY_PATH:-}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$py" -B "$project/source/$supplement/finalize.py" "$project/source/$producer/distance_two_classification/baseline/unit_distributed" \
 "$scratch/results/$campaign" --n 28 --parent-q 5 --next-segment-size 512 \
 --worker "$scratch/build/unit-distributed-$producer/worker" --seconds 1200
