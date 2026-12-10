# Lossless canonical-file transfer

The official fixed-width canonical file remains unchanged. This transport
reorders the 72 byte positions **within each independently compressed chunk**:
byte position zero from every record, then position one, and so on. Decoding
inverts that transpose exactly. No scientific field is interpreted or omitted.

On three real 1,048,576-record chunks from the first, middle and end of the
23,391,008-record local canonical file, byte shuffle plus zstd level 1 averaged
27.707 bytes per record, compared with 38.560 for direct zstd level 1. Bit
shuffle averaged 28.400. Every result was restored byte-for-byte and SHA-checked.
Local encoding/decoding including transpose measured 641/653 MiB/s; these are
laptop timings, not promised cluster rates. At the measured 4.34 MB/s network
rate, 100 million records would transfer in about 10.6 rather than 14.8 minutes.
`benchmark.json` records all measurements, compiler, library and source hashes.

Dependencies are Python 3 with `zstandard`, a C++17 compiler, and POSIX file locks.
The native transpose library has no external link dependencies. Build separately
on each platform; the restored bytes, not platform-specific binaries, are the
cross-platform identity.

```sh
python -B build.py build/shuffle.so
python -B codec.py prepare ORIGINAL_CANONICAL_FILE NEW_TRANSPORT_FOLDER --source-sha256 ORIGINAL_SHA256
python -B codec.py encode ORIGINAL_CANONICAL_FILE NEW_TRANSPORT_FOLDER --identity-sha256 IDENTITY_SHA256 --library build/shuffle.so
python -B codec.py seal NEW_TRANSPORT_FOLDER --identity-sha256 IDENTITY_SHA256 --library build/shuffle.so
```

On macOS the same builder may use a `.dylib` output name. `prepare` checks the
whole original SHA once and prints the immutable identity pin. `encode` accepts
`--first CHUNK --count COUNT` for disjoint finite workers. The default is
1,048,576 records, or 72 MiB of raw data, per chunk. A single process uses roughly
a few hundred MiB; do not start one encoder per core without a memory allowance.

Completed chunks have separate immutable receipts binding exact offsets, record
counts, raw and compressed hashes, and the actual encoder build. Repeated
encoding validates and reuses them unchanged. An interrupted uncommitted payload
is retained with an `.uncommitted-...` suffix before recreation. No completed
receipt is overwritten. `seal` decodes every gap-free chunk, restores the
original order, and requires the **entire original SHA256** before publishing a
complete transport manifest. This is transport completeness only, not a new
classification or ancestry claim.

Transfer `identity.json`, `manifest.json`, and `chunk-*.zst`/`chunk-*.json`.
Temporary, lock and uncommitted files need not be transferred. Immutable chunks
can be copied as they finish; the receiver must wait for the externally pinned
complete manifest before publishing reconstructed canonical data. Standard
rsync partial-file resume is compatible with the independent hash checks.

```sh
python -B codec.py restore RECEIVED_TRANSPORT_FOLDER NEW_RESTORED_FILE --manifest-sha256 MANIFEST_SHA256 --library build/shuffle.so
```

The destination is a **new** file. An already existing exact match is reused;
a different existing file is rejected. A durable chunk checkpoint allows a
partially restored file to resume after all committed prefix hashes are checked.
Only uncommitted tail bytes in that derived temporary file are discarded.
The final filename appears only after its complete byte count and full SHA match.

`controls/audit.json` covers 50,003 real canonical records, finite interruption
and exact resume, missing chunks, preserved orphan payloads, wrong external pins,
corrupted compressed data, coherently changed raw digests, corrupted committed
prefixes and source changes. The original canonical file's hash remains equal
to its original manifest.
