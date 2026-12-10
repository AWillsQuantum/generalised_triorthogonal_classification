The separate `fetch_partition_tar.py` transport replaces many small rsync operations with one gzip-level-1 tar stream. It reads only the selected completed parts, verifies their existing seals before sending, and rechecks every file's SHA256 and all transport-relevant seals after receiving. The unchanged `collect_partition.py` remains the scientific auditor.

Use a **new** destination; existing paths are rejected. No remote installation or source mutation is needed. The exact local Python source is sent as an SSH command and runs read-only. The registration and staged plan are externally pinned, and optional `--parts` must be an explicit subset of the registered parts.

```sh
python -B verification/alternating_catalog10/fetch_partition_tar.py fetch \
  cluster/ten-parts-IDENTITY-job.json results/engaging/NEW_ARCHIVE \
  --registration-sha256 REGISTRATION_SHA256 --seconds 600
```

For Perlmutter the site and socket are selected from the registered job. The result includes `transport-receipt.json` with every member's original SHA256/length, compressed-stream SHA256, registration/plan/partition bindings, selected part IDs and source hash. This is transport evidence, not a classification or complete-partition certificate.

The tar reader never uses `extractall`: only expected regular members are written inside a fresh temporary directory. Absolute paths, traversal, aliases, symlinks, hardlinks, duplicate/missing members, changed payloads, wrong authorities, malformed gzip trailers and incomplete seals are rejected. A full inventory and existing seals are replayed before atomic directory admission. Interrupted derived files remain in an explicitly `.unadmitted-*` directory. A retry uses a fresh temporary directory; this small-file transfer does not claim byte-resume. A finite deadline terminates the SSH process group. Existing live rsync destinations remain separate.

Then run the original collector. For a complete staged plan that covers only part of the global partition, use `--allow-selected-parts`; its report keeps `complete_partition=false`.

```sh
python -B verification/alternating_catalog10/collect_partition.py \
  data/restriction30-pm62920946-parts results/alternating10-targets-pm62918485 \
  results/NEW_AUDIT \
  --source staging/ten-parts-IDENTITY results/engaging/NEW_ARCHIVE \
  --allow-selected-parts
```

The actual Engaging part-zero control transferred 517 files, 277,349 uncompressed bytes and 108,658 compressed bytes in 9.0 seconds, matching every local rsync byte. `tar-fetch-controls/audit.json` records that real cross-site comparison and 13 rejection/timeout controls. `test_fetch_partition_tar.py` reproduces the local checks using those retained control files.
