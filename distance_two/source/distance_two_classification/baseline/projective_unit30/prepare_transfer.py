"""Bind completed q12 native lanes to an exact immutable transfer inventory."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campaign', type=Path)
    parser.add_argument('--index', type=Path, required=True)
    parser.add_argument('--shards', type=int, nargs='+', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or len(set(args.shards)) != len(args.shards) or any(x not in range(4) for x in args.shards):
        raise ValueError('Wrong transfer scope or existing immutable output')
    index_hash = sha(args.index)
    if index_hash != '8ccf9c7307803889fc6ce4b5f0de43754eeec6ea9559030336643f940279b906':
        raise ValueError('Wrong caller-selected complete parent index')
    index = json.loads(args.index.read_bytes())
    files = []
    reports = {}
    byte_count = parent_count = occurrences = 0
    for shard in sorted(args.shards):
        candidates = sorted(args.campaign.glob(f'q12-ranges-{shard:04}-of-0004-pilot0-*.json'))
        if not candidates:
            raise ValueError(f'Missing completed native lane {shard}')
        path = candidates[-1]
        report = json.loads(path.read_bytes())
        ids = list(range(shard, len(index['ranges']), 4))
        if (report['schema'] != 'd2-projective-native-range-report-v1' or report['index_sha256'] != index_hash
                or report['shard'] != shard or report['shards'] != 4 or report['pilot_ranges'] != 0
                or report['selected_range_ids'] != ids or [x['range_id'] for x in report['ranges']] != ids
                or report['domain']['n'] != 30 or report['domain']['k'] != 12
                or report['domain']['source'] != index['source']
                or report['domain']['worker_sha256'] != '98e37345dea1b234c8f8a7b68e41b1e4387d406d7b780f4b58e149ac24f8ca5b'):
            raise ValueError('Native range report does not cover its exact assigned lane')
        reports[path.name] = sha(path)
        for row in report['ranges']:
            entry = index['ranges'][row['range_id']]
            if row['start'] != entry['start'] or row['count'] != entry['count']:
                raise ValueError('Changed parent range')
            prefix = f"q12-parts/{row['start']:09}-{row['count']:05}"
            files += [dict(file=prefix+'.jsonl', sha256=row['output_sha256']),
                      dict(file=prefix+'.receipt.json', sha256=row['receipt_sha256'])]
            byte_count += row['bytes']
            parent_count += row['count']
            occurrences += row['footer']['distinct_projective_orbits']
    manifest = dict(schema='d2-native-evidence-transfer-v1', campaign=args.campaign.name,
                    index_sha256=index_hash, n=30, k=12, shards=sorted(args.shards), shards_total=4,
                    native_ranges=len(files)//2, parent_count=parent_count, native_bytes=byte_count,
                    native_occurrences=occurrences, report_sha256=reports, archive_files=files,
                    preparer_sha256=sha(Path(__file__).resolve()),
                    scope='Complete assigned native lanes only; final union and ancestry certification remain separate')
    with args.output.open('x') as stream:
        stream.write(json.dumps(manifest, sort_keys=True, separators=(',', ':'))+'\n')
    print(json.dumps(dict(manifest_sha256=sha(args.output), files=len(files), native_bytes=byte_count,
                          parents=parent_count, native_occurrences=occurrences)), flush=True)


if __name__ == '__main__':
    main()
