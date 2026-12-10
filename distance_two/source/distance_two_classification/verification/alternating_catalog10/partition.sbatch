#!/bin/bash
set -euo pipefail
task_home=$1
package=$2
inputs=$3
output=$4
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
exec "$task_home/env/bin/python" -B "$package/scan_partition.py" "$package" "$inputs" "$output" "$SLURM_ARRAY_TASK_ID"
