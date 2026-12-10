`seal_ten_chain.py` adds a separately typed closure for nested physical source sets while retaining the original q10 bounds, scan, positive-witness and minimum-table checks. The original `seal_ten.py`, partition producer, independent partition auditor and scientific scan collector remain unchanged and are SHA-authenticated before use.

For the planned three scans, write `A` for the original 23-million-parent cohort, `U` for its certified union with the larger Engaging component, and `F` for the final complete corpus. Scan **A**, **U minus A**, and **F minus U**. These are disjoint sets of canonical physical parents even though children from different original native ranges may coincide. All coincidences in the frozen partition audit compare the complete canonical key and automorphism bytes.

```sh
python -B verification/frontier30/seal_ten_chain.py \
  CHAIN.json TARGETS_DIRECTORY BASE_BOUNDS_DIRECTORY POSITIVES_DIRECTORY NEW_DESTINATION \
  --chain-sha256 CHAIN_SHA256
```

`CHAIN.json` uses repository-relative paths and this shape:

```json
{
  "schema": "d2-ten-nested-scan-chain-plan-v1",
  "index": "results/unit30-q11-complete/parent-index.json",
  "index_sha256": "PIN",
  "stages": [
    {
      "partition": "data/PARTITION_A",
      "partition_sha256": "PIN",
      "partition_audit_sha256": "PIN",
      "scan": "results/SCAN_A",
      "scan_sha256": "PIN",
      "ancestry": "results/ANCESTRY_A.json",
      "ancestry_sha256": "PIN"
    },
    {
      "partition": "data/PARTITION_U_MINUS_A",
      "partition_sha256": "PIN",
      "partition_audit_sha256": "PIN",
      "scan": "results/SCAN_U_MINUS_A",
      "scan_sha256": "PIN",
      "ancestry": "results/ANCESTRY_U.json",
      "ancestry_sha256": "PIN"
    },
    {
      "partition": "data/PARTITION_F_MINUS_U",
      "partition_sha256": "PIN",
      "partition_audit_sha256": "PIN",
      "scan": "results/SCAN_F_MINUS_U",
      "scan_sha256": "PIN",
      "ancestry": "results/ANCESTRY_F.json",
      "ancestry_sha256": "PIN"
    }
  ]
}
```

The gate permits 1–64 ordered stages. The first partition must exclude nothing. Each subsequent `excluded_cohort` must equal the entire preceding source metadata, including source manifest/key-stream hashes, original ranges, cardinality and physical audit hash. Every partition/scan must be independently complete for its exact difference. Source range authorities strictly increase; the last source alone must be independently complete over all **7,529** original ranges.

Every stage is linked to the same original parent index, campaign, native identity, parent ancestry, ledger and proof. The index independently binds each stage's selected parent mass/incidence and the final expected child projective mass. All difference counts must telescope exactly to the final number of unique physical parents. The old scan checker verifies target/bounds/source identities and every observed target index; the old positive-witness and minimum-table logic is unchanged.

The final output retains `d2-alternating10-through30-certification-v1` for existing table/merger compatibility. It adds `scan-closure.json`, schema `d2-ten-nested-physical-scan-closure-v1`, and binds its SHA in `physical_scan_closure`. Each stage's exact counts, source hashes, scan/partition/ancestry pins and final mass remain explicit. `evidence` retains all actual input paths and hashes. The original two-scan gate remains available.

This gate composes independently certified source ancestry and exact slice partitions; it does not replace those physical/native replays with scalar counts. The final full ancestry, full index, every partition audit and every completed scan must already exist and be externally pinned in the chain plan. It cannot admit a positive cohort as complete.

`chain-controls-v1/audit.json` tests 1,024 actual canonical parent records with exact 256/512/256 disjoint projected differences, thirteen gap/duplicate/source/ancestry faults, and equality of the frozen old scan/witness/bounds/verdict checks. Synthetic small ancestry metadata stays in memory and is never published as a production certificate. `actual-partial-rejection.json` confirms the real 23,391,008-record partial source plus the 15,728,640-record Engaging scan cannot publish a complete sector.
