This is a separate length-29 build of the audited marked-layer raw enumerator. It preserves the `k<=13` implementation limit and the existing tensor and width pipeline. The only C++ changes from `../marked_layers/` are the accepted input-length cap (28 to 29) and the executable name in the usage message. Both canonicalizer source files are byte-identical copies. No length-28 production source or binary is replaced.

`production-source-manifest.json` binds the unchanged parent snapshot, new sources and portable builder. `build.py` validates those sources and the original native dependency build, creates the separately named `raw-worker-layers-n29`, and records source, compiler, library and executable hashes. Existing mismatched build artifacts cause failure rather than replacement. The checked tensor worker remains the existing `tensor-worker-q13`; its output-key scheme is unchanged.

The complete length-29 manifest contains 4,448 tasks from 513 check spaces. Independent exclusions leave 958 tasks in 177 check spaces. Actual required physical and intrinsic dimensions are at most ten, with full matrix dimension at most fourteen and quotient dimension at most fifteen. The implementation cap of thirteen therefore omits no required logical dimension. This domain preparation and the small pilot do not establish a completed length-29 classification.

From a repository source snapshot, build with the pinned upstream native objects and GMP. The variables below identify existing dependency builds and a fresh output directory; the builder accepts an explicit compiler on either macOS or Linux:

```sh
"$TASK_PY" -B distance_two_classification/baseline/marked_layer_n29/build.py \
  --native "$TASK_NATIVE_SOURCE" --native-build "$TASK_NATIVE_BUILD" \
  --output-dir "$TASK_BUILD29" --cxx "$TASK_CXX" \
  --gmp-include "$TASK_GMP_INCLUDE" --gmp-library "$TASK_GMP_LIBRARY"
```

For the existing laptop dependency installation, the tested command is:

```sh
/tmp/gt-coverage-venv/bin/python -B distance_two_classification/baseline/marked_layer_n29/build.py \
  --native code/code/native --native-build /tmp/gt-coverage-original-compile \
  --output-dir distance_two_classification/baseline/marked_layer_n29/build --cxx clang++ \
  --gmp-include /tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2 \
  --gmp-library /tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs/libgmp.10.dylib
```

Set the platform's library search path to the GMP library directory before invoking native executables. Use the existing checked tensor binary with its build provenance. Inside an already allocated compute job, run the raw and processing phases separately, using a fresh result directory because the raw worker's identity differs from earlier builds:

```sh
"$TASK_PY" -B distance_two_classification/baseline/staged_production/pipeline.py \
  distance_two_classification/baseline/tasks29.json "$TASK_RESULTS29" \
  --selection distance_two_classification/baseline/logical-survivors29.json \
  --pruning-certificates distance_two_classification/baseline/logical-pruning29.json \
  --raw-worker "$TASK_BUILD29/raw-worker-layers-n29" --tensor-worker "$TASK_CHECKED_TENSOR" \
  --phase raw --minimum-length 29 --maximum-length 29 \
  --raw-workers 64 --augmentation-threads 1 --raw-seconds 3300

"$TASK_PY" -B distance_two_classification/baseline/staged_production/pipeline.py \
  distance_two_classification/baseline/tasks29.json "$TASK_RESULTS29" \
  --selection distance_two_classification/baseline/logical-survivors29.json \
  --pruning-certificates distance_two_classification/baseline/logical-pruning29.json \
  --raw-worker "$TASK_BUILD29/raw-worker-layers-n29" --tensor-worker "$TASK_CHECKED_TENSOR" \
  --phase process --minimum-length 29 --maximum-length 29 \
  --canonical-workers 120 --width-workers 8 --memory-gib 448 --candidate-seconds 3600
```

Those worker settings assume a whole Perlmutter CPU node. Reduce them to match smaller allocations; the 7,500-node-hour campaign ceiling remains in force. The raw phase's duration must fit the job walltime with startup and shutdown margin. The processing phase may be repeated as more complete raw levels become available. A timeout or nonzero exit remains incomplete work.

The pilot selection at `analysis/n29-native-pilot/selection.json` retains 18 tasks across five check spaces, including quotient dimensions 3, 6, 8, 10 and 15. Its five nonzero candidates have physical logical dimensions three and four, intrinsic dimensions one, three and four, and independently verified distance two and optimal compressed width. `receipt-audit.json` binds every task and cache; `independent-width-audit-reproducible.json` contains forward-solver `NO`/`YES` certificates at `w-1`/`w`. The separate `regression.py` compares native output bytes with the frozen length-28 marked-layer worker at one and two threads, and checks the source change and task mask bounds.

Ship the new variant directory, unchanged audited parent/dependency sources identified by its source manifest, the staged Python adapter, the complete check-space source, the length-29 manifest/pruning/selection files, and the checked tensor build or its portable source/build recipe. `deployment-manifest.json` binds these dependencies and the local evidence. No cluster job is submitted by this directory's build or verification scripts.
