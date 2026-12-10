This separate publisher retains every scientific check from the frozen `publish.py`. It only schedules the fresh legacy graph calls for new anchors concurrently. The original source, original output IDs, per-ordinal maps and final fallback stream schema remain unchanged.

Run from `distance_two_classification` after the complete resolution database is available:

```sh
DYLD_LIBRARY_PATH=/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs \
/tmp/gt-coverage-venv/bin/python -B verification/frontier30/fallback11/publish_parallel_v2.py \
  --publisher-manifest-sha256 1db3ef5e3cfda520e7986f176064d5ce518ca029caf0e2aa183dad16d7a1966c \
  --groups GROUPS_JSON --expected-sha256 GROUPS_SHA \
  --workers 4 --anchor-memory-mib 5120 --total-memory-mib 20480 \
  PHYSICAL_U32BE RESOLUTIONS_DIRECTORY NEW_OUTPUT_DIRECTORY
```

The defaults reserve 20 GiB for four graph processes. Coordinate other laptop jobs before using four workers. Linux applies a strict address-space cap; macOS monitors each native process's resident memory every 0.25 seconds because dyld address reservations make `RLIMIT_AS` unsuitable. A timeout, memory-limit failure, signal, malformed result or changed pin produces no output publication and leaves the resolution database unchanged. The process group is terminated through SIGKILL even if a descendant ignores SIGTERM.

`resolution.json` keeps the original schema. Its `verifier_sha256` identifies the actual parallel implementation, with `original_verifier_sha256`, the qualified six-file `source_sha256` closure, `publisher_manifest_sha256` and bounded `parallel_execution` metadata added. The frozen serial gate remains unchanged. Use the new `verification/unit_native_output/certify_sector_parallel_v2.py` for final admission, adding:

```sh
--fallback-publisher-manifest verification/frontier30/fallback11/parallel-publisher-source-manifest-v2.json \
--fallback-publisher-manifest-sha256 1db3ef5e3cfda520e7986f176064d5ce518ca029caf0e2aa183dad16d7a1966c
```

`parallel-publish-controls-v2-final/audit.json` compares all 28 real unsupported occurrences, 13 classes and five fresh new graph anchors against the frozen publisher. `fallback.jsonl` is byte-identical. Nine hostile controls reject forged anchors, incorrect physical rows/maps/ordinals and source/resource faults, including resistant-child timeout and successful-leader cleanup. The separate gate's 13 admission controls are in `verification/unit_native_output/parallel-publisher-gate-controls-v2/audit.json`.

The v1 parallel publisher and manifest remain preserved. V2 additionally kills any surviving owned process group after a successful graph leader, before untracking that group. Native graph workers do not normally spawn children; this hardening closes the hostile successful-leader case without changing scientific results.
