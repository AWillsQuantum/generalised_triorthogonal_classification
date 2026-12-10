The Perlmutter connection and `m5306` association are working. The completed scheduler inspection at **2026-12-09 07:05 UTC / 2026-12-08 23:05 PST** shows queue contention and dependencies, rather than an authentication failure or an account-limit rejection. No jobs were submitted, modified, or cancelled for this review. The complete nine-command read-only batch is preserved in [perlmutter-queue-review-20261209.json](perlmutter-queue-review-20261209.json); there was no subsequent scheduler poll.

| Job | Purpose | Queue / request | Snapshot state |
| --- | --- | --- | --- |
| 62908243 | Build and self-test | debug, one node | Completed in 338 seconds |
| 62906606 | Lengths 18–20 replay | regular, one node, 10 minutes | Completed in 74 seconds |
| 62907273 | Data verification | shared, 2 Slurm CPUs | Completed in 8 seconds |
| 62906607 | Through-16 replay | shared, 4 Slurm CPUs, 5 minutes | Pending; no estimated start |
| 62907093 | Lengths 21–24 replay | regular, one node, 1 hour | Pending; estimated start 23:05:02 PST |
| 62907094 | Check-domain length 30 | shared, 64 Slurm CPUs, 15 minutes | Pending; no estimated start |
| 62908109 | Lengths 25–26 light prefix | regular, one node, 4 hours | Pending; estimated start 23:05:02 PST |
| 62908223 | Length-26 heavy prefix | regular, one node, 4 hours | Pending; no estimated start |
| 62909407 | Length-26 unit raw enumeration | regular, one node, 2 hours | Pending: Priority |
| 62909408 | Length-26 unit candidate processing | regular, one node, 4 hours | Pending: Dependency on 62909407 |
| 62909409 | Length-27 raw enumeration | regular, one node, 1 hour | Pending: Priority |
| 62909410 | Length-27 candidate processing | regular, one node, 4 hours | Pending: Dependency on 62909409 |

The two estimated starts were effectively immediate at inspection time, but they are estimates, not evidence that execution had begun. Preserve these aged jobs unless their work becomes redundant. NERSC rebuilds its schedule repeatedly; requested duration and size influence backfilling, and only a limited number of a user's jobs gain age priority. Our `sprio` snapshot showed age contributions 30 and 9 for the two older regular jobs, and zero for the newer heavy/staged jobs. The fair-share contribution to their actual priority was zero, so the displayed account fair-share score is not the explanation for their relative order. [NERSC scheduling](https://docs.nersc.gov/jobs/scheduling/)

The shared CPU pool was especially constrained: **60 of its 70 nodes were `drng@`, and the remaining 10 were allocated**. The regular pool had 3,002 nodes: 2,123 allocated, 827 draining, 24 booting, five idle, two planned, and 21 otherwise drained/down. This establishes little immediately usable capacity, but does not establish the administrative cause of the draining states. The separate urgent partitions are not evidence that ordinary batch jobs can use their idle nodes. Smaller shared requests may be cheaper, but the snapshot does not support a promise that they will start sooner.

The association permits `regular_0`, `regular_1`, `shared`, `preempt`, `debug`, `debug_preempt`, `interactive`, and `shared_interactive`, among other specialist QOSes. **It does not permit `premium`.** Requested `regular` jobs have been mapped to `regular_1`; regular, shared, and preempt all had base priority 67,679. No returned pending reason was a QOS, association, or allocation limit. The account's total remaining allocation was not queried; acceptance and successful execution establish that the current campaign is usable, not its full remaining balance.

For future submissions, retain regular CPU batch as the default. Shared is supported for requests up to half a node. Preempt is useful for long, resumable processing, with a two-hour minimum charge and protection interval, then half-rate CPU charging; it is not a higher-priority route in the observed configuration. Short validation jobs would waste allocation there. [NERSC queues and charges](https://docs.nersc.gov/jobs/policy/)

Debug remains appropriate for build/regression development tests; production classification is excluded. Interactive requires an actual interactive workflow rather than unattended batch production. Consequently neither is recommended as a queue bypass for these production jobs. [NERSC resource usage policies](https://docs.nersc.gov/policies/resource-usage/)

The following profiles are concrete **future alternatives**, conditional on observed peak memory and runtime. No current job needs to be cancelled to adopt them later. Slurm CPUs here are hardware threads: two per physical core. Shared allocation is determined jointly by CPU and memory requests. The live partition reports **1,905 MiB per Slurm CPU**, slightly below the documentation's 1,952 MB example; the profiles below fit the live limit. [NERSC shared-job examples](https://docs.nersc.gov/jobs/examples/#shared)

| Work | Supported resource profile | Pipeline configuration and condition |
| --- | --- | --- |
| One raw check space | `-A m5306 -C cpu -q shared -N 1 -n 1 -c 32 --mem=48G -t 02:00:00` | `--raw-workers 1 --augmentation-threads 16`; use after confirming raw peak memory below 48 GiB. Current full-node job uses at most 16 native augmentation threads, so this reduces its allocated CPU footprint by eightfold. |
| Many raw check spaces | `-A m5306 -C cpu -q shared -N 1 -n 1 -c 128 --mem=224G -t 01:00:00` | `--raw-workers 64 --augmentation-threads 1`; require aggregate peak below 224 GiB. Length 27 has 69 surviving check spaces, so its present 64-worker setting already runs almost all groups simultaneously. |
| Memory-heavy candidate processing | `-A m5306 -C cpu -q shared -N 1 -n 1 -c 128 --mem=224G -t 04:00:00` | `--canonical-workers 32 --width-workers 4 --memory-gib 192`; permits at most 16 simultaneous intrinsic-dimension-12 or eight dimension-13 canonicalizations under the adapter's reservations, with 32 GiB outside that budget. Keep full-node/448-GiB processing when greater memory concurrency is useful. |
| Longer resumable candidate processing | `-A m5306 -C cpu -q preempt -N 1 -n 1 -c 256 -t 04:00:00 --requeue` | Reuse the immutable staged source and the same complete-cache directory. Only adopt after checking the job restart path and accounting for every allocation attempt. A four-hour uninterrupted CPU run costs three charged node-hours; a run ending before two hours still costs two. |

Reducing `-c` inside regular does not release its exclusive node or lower its node-hour charge. Increasing native threads also does not guarantee proportional speedup. Keep the current jobs with estimated starts, obtain their CPU/RSS measurements, and use the alternative shared profiles for subsequent well-measured work. The current separate raw/process jobs have sound dependencies; their processing jobs have not yet begun accruing eligible wait time. For future small validation work, packing it into a relevant existing allocation avoids another queue round trip. [NERSC dependency examples](https://docs.nersc.gov/jobs/examples/#dependencies)

The captured registered campaign had consumed **0.116667 allocated node-hours**, conservatively counting the eight-second shared job as a whole node. Its nine pending requests reserved at most **20.333333 additional node-hours**. Thus completed plus full requested pending durations total **20.45**, leaving **7,479.55 node-hours** under the 7,500 ceiling at this snapshot. This is a campaign ledger, not the project's available balance. For the present regular/shared/debug mix, counting shared allocations as whole nodes is conservative. Before adopting preempt, account for the minimum two-hour charge on **every** attempt; the existing `cluster/accounting.py` elapsed-time calculation alone can undercount a preempt attempt that ends early. No QOS change or budget expansion is needed to resolve the current queue state.

For length 28, the immutable `baseline/tasks27-28.json` domain and bound survivor/pruning files identify **441 check spaces and 2,961 retained tasks**. A useful split for full regular CPU nodes is:

| Quotient dimension filter | Check spaces | Retained tasks | Initial raw packing |
| --- | ---: | ---: | --- |
| 0–20 | 404 | 2,650 | 64 independent groups × 1 thread initially; increase to 128 after aggregate memory measurement |
| 21–24 | 36 | 302 | 16 independent groups × 8 threads, subject to aggregate memory measurement |
| 25–26 | 1 | 9 | One unit-check group × 16 threads; isolate its tail from the other groups |

These are scheduling partitions of the existing certified survivor set, not new mathematical exclusions. The available minimum/maximum quotient-dimension arguments select them without changing task identities. The three bands can publish to separate campaign directories, which the merger accepts together. For each band, launch the processing phase independently once its raw levels are available; keep canonicalization and width caches so a long final level does not discard completed work. A whole-node processing profile of `--canonical-workers 120 --width-workers 8 --memory-gib 448` has at most 128 concurrent CPU workers and uses many cores for small tensors while the memory gate limits simultaneous intrinsic-dimension-12 tensors to 37 and dimension-13 tensors to 18. The unit raw phase cannot fill a whole node with its present 16-thread setting; packing unrelated processing into spare resources requires an explicit combined CPU/memory budget, rather than independently giving both pipelines the whole node. No new job was submitted for these recommendations.
