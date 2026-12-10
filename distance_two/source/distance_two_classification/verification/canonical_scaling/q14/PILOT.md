# Prepared cluster pilot; not submitted

`pilot.sbatch` and `pilot.py` prepare one serial, one-hour Slurm experiment on
the reviewed real length-30, intrinsic-q14 fixture. They do not enumerate codes,
extend a classification certificate, or submit any job. No q14 graph has been
run on the laptop. The intended result is the common eight-word key of the
fixture and a basis-changed, coordinate-permuted copy, with graph timing, peak
RSS, and peak checked-certificate size. A timeout or failed comparison remains
explicitly incomplete.

The batch script requests one node, one task, one CPU per task, 128 GiB memory,
and one hour. The Python guard checks the actual Slurm memory request and job
time limit before building or launching the graph. It refuses local/non-Slurm
execution, less than 128 GiB, multiple tasks/nodes, and time limits over one
hour. All numerical library thread settings are one. A separate timeout stops
the benchmark before the allocation ends, leaving time to save partial logs.
The wrapper validates the pinned native sources and the checked Bliss archive.
It can reuse a checked build in task scratch supplied as its optional third
argument, or build a fresh checked library in the pilot's output directory.

Stage every file named by `pilot-readiness.json` in a new task source snapshot,
along with the usual pinned native dependency build and task Python/GMP
environment. The graph header is the parent-directory `tensor_line_graph.hpp`.
The optional checked build is an existing `libbliss-checked.a` plus its copied
headers/sources and `build.json`, with the production certificate limit.

The submission must supply account/partition and scheduler log paths. For
Engaging, the user context specifies the advanced CPU account and QOS with
`mit_normal`; the general batch resource flags follow the
[ORCD scheduler documentation](https://orcd-docs.mit.edu/running-jobs/overview/).
Run these only when the root agent schedules the pilot, replacing SNAPSHOT:

```bash
mkdir -p "$HOME/distance_two_classification/logs"
sbatch --account=mit_amf_advanced_cpu --qos=mit_amf_advanced_cpu --partition=mit_normal \
  --output="$HOME/distance_two_classification/logs/q14-%j.slurm.log" \
  "$HOME/distance_two_classification/source/SNAPSHOT/distance_two_classification/verification/canonical_scaling/q14/pilot.sbatch" \
  engaging SNAPSHOT
```

For Perlmutter, use account `m5306`, CPU constraint, and regular or shared QOS.
The [NERSC examples](https://docs.nersc.gov/jobs/examples/#shared) permit serial
shared jobs with an explicit memory request; the memory request also affects
allocated/billed cores. The root agent must include the pilot in its existing
node-hour accounting before submission.

```bash
mkdir -p "$HOME/distance_two_classification/logs"
sbatch --account=m5306 --qos=shared --constraint=cpu \
  --output="$HOME/distance_two_classification/logs/q14-%j.slurm.log" \
  "$HOME/distance_two_classification/source/SNAPSHOT/distance_two_classification/verification/canonical_scaling/q14/pilot.sbatch" \
  perlmutter SNAPSHOT
```

The Slurm [sbatch reference](https://slurm.schedmd.com/sbatch.html) documents
`SLURM_MEM_PER_NODE`, the projected job-end timestamp, and command-line
overrides. The wrapper verifies the resulting allocation, so changing a
directive at submission cannot silently bypass its bounds.

Outputs go only to task scratch:
`distance_two_classification/benchmarks/q14-SNAPSHOT-JOBID/`. They include the
fixture/source hashes, compile command, native object/library hashes, Slurm job
record, scientific stdout, stderr, GNU `time -v` resource report, and a final
`pilot-result.json`. Successful JSON is published as `benchmark.json`; failed
or timed-out stdout remains `benchmark.partial.stdout`. Build diagnostics and
the pilot summary go to task home `logs/q14-JOBID.log`. The scheduler log also
stays in task home when submitted as shown above. Existing output directories
and logs are never overwritten.

Readiness checks performed locally are syntax validation, allocation-rejection
validation, and source/hash checks only. A cluster execution is still needed
to establish q14 runtime, memory, and actual canonical keys.
