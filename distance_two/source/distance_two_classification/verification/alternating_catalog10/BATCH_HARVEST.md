`fetch_partition_batches.py` harvests completed restriction parts while their registered array is still running. It authenticates the frozen tar helper, probes only completion seals for unharvested parts, and transfers at most two batches concurrently by default. Each batch normally contains four parts. The producer/native/scientific collector is unchanged.

```sh
python -B verification/alternating_catalog10/fetch_partition_batches.py \
  cluster/ENGAGING_REGISTRATION.json cluster/PERLMUTTER_REGISTRATION.json \
  --registration-sha256 ENGAGING_REGISTRATION_SHA PERLMUTTER_REGISTRATION_SHA \
  --watch --workers 2 --batch-parts 4
```

Registrations and staged plans must match exactly. Each remote completion seal must have the expected part, plan, partition and target identities. The tar transport checks its declared original files, and the batch verifier requires the received seal's SHA to equal the probed seal. There is no scheduler polling; remaining completion files are probed at most once per minute by default. Transfers, probes and the whole watcher have finite deadlines.

For each registered job, immutable checkpoints live in `results/SITE/SOURCE.harvest/`. A batch is reusable only after every original file and seal has been verified against its tar receipt and pre-transfer gate. A transfer completed just before interruption is recovered automatically. Interrupted temporary payloads stay explicitly unadmitted. Resuming reuses committed batches without retransferring them. A completed invocation verifies the local checkpoint and destination chain and returns without any remote probe or transfer.

The final `results/SITE/SOURCE/` directory is admitted atomically only when every registered part is covered exactly once. Assembly uses hardlinks when available, preserves the batch evidence, and verifies the resulting files. Existing destinations without this checkpoint authority are rejected; live rsync trees are never merged or overwritten. Memory and per-batch inventories remain bounded as the number of parts grows. The final completion receipt contains batch references instead of duplicating the entire per-file inventory.

`finish_ten.py` now uses this authenticated watcher by default for **new final residual scans**. `--legacy-fetch` selects the original whole-job rsync path. The original 23-million-record cohort watcher and scientific collectors are unchanged. Root owns restarting the already running gated `finish_ten.py` process.

`--local-root` and a single explicit `--destination` support controls without network traffic. `--maximum-new-batches` deliberately stops at a finite checkpoint for testing and never claims completeness. Do not pass it in final production collection.

`batch-harvest-controls-v2/audit.json` verifies all 30 archived Engaging parts /15,510 files: two-batch checkpoint, resume, unchanged checkpoint hashes/mtimes, zero-network completed reuse, genuine SIGTERM/resume, hostile cached/file/seal/source/overlap cases and resistant-grandchild cleanup. The original collector produces byte-identical `search.json` and `hits.txt` to the separately audited archive. `finish-integration.json` records default and explicit-legacy dispatch controls.
