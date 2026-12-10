"""Independent staged/monolithic scientific-receipt and cache-chain comparison."""
import argparse
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def value_hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('staged',type=Path)
    parser.add_argument('--domain',type=Path,default=ROOT/'baseline/staged-regression-domain.json')
    parser.add_argument('--reference',type=Path,default=ROOT/'baseline/staged-reference-receipts')
    parser.add_argument('--output',type=Path,default=HERE/'receipt-comparison.json')
    parser.add_argument('--indices',help='Optional comma-separated manifest task indices')
    args=parser.parse_args()
    domain=json.loads(args.domain.read_text());total=radical=0;verified={}
    chosen=[domain['tasks'][int(i)] for i in args.indices.split(',')] if args.indices else domain['tasks']
    for task in chosen:
        name=f'task-{task["index"]:06d}-orbits.json'
        expected_path=args.reference/name;actual_path=args.staged/name
        expected=json.loads(expected_path.read_text());actual=json.loads(actual_path.read_text())
        assert actual['inputs']['task']==expected['inputs']['task']==task
        assert actual['inputs']['domain_sha256']==digest(args.domain)
        assert actual['census']==expected['census']
        assert actual['candidates']==expected['candidates']
        inventory=actual['staged_evidence']['candidate_caches']
        assert len(inventory)==len(actual['candidates'])
        receipt_path=args.staged/actual['staged_evidence']['raw_level_receipt']
        assert digest(receipt_path)==actual['staged_evidence']['raw_level_receipt_sha256']
        receipt=json.loads(receipt_path.read_text())
        raw_path=receipt_path.with_name(receipt_path.name.replace('.receipt.json','.jsonl'))
        assert digest(raw_path)==receipt['stdout_sha256']==actual['worker_stdout_sha256']
        raw_records=[json.loads(line) for line in raw_path.read_text().splitlines()]
        assert raw_records[-1]==actual['census']
        for index,(candidate,item,raw) in enumerate(zip(actual['candidates'],inventory,raw_records[:-1])):
            assert item['candidate_index']==index
            assert candidate['k']==len(candidate['logical_rows'])
            assert candidate['N']==len(candidate['logical_rows'])+len(candidate['check_rows'])
            assert all(candidate[key]==value for key,value in raw.items() if key!='kind')
            assert candidate['kind']=='candidate' and raw['kind']=='raw_candidate'
            for operation in ('canonical','width'):
                path=args.staged/item[operation+'_path']
                assert digest(path)==item[operation+'_sha256']
                cached=json.loads(path.read_text());identity=cached['inputs']
                assert cached['result_sha256']==value_hash(cached['result'])
                assert all(candidate[key]==value for key,value in cached['result'].items())
                assert identity['raw_record_sha256']==value_hash(raw)
                assert identity['full_matrix_sha256']==value_hash({k:raw[k] for k in ('n','k','r','logical_rows','check_rows')})
                assert identity['raw_level_stdout_sha256']==receipt['stdout_sha256']
                assert identity['raw_worker_sha256']==actual['inputs']['worker_sha256']
                assert identity['domain_sha256']==digest(args.domain)
                if operation=='canonical':
                    assert identity['tensor_worker_sha256']==actual['inputs']['execution']['tensor_worker_sha256']
                else:
                    assert 'tensor_worker_sha256' not in identity
            total+=1;radical+=candidate['intrinsic_k']<candidate['k']
        verified[name]=dict(reference_sha256=digest(expected_path),staged_sha256=digest(actual_path))
    result=dict(status='PASS',tasks=len(chosen),candidates=total,
                candidates_with_physical_radical_directions=radical,
                equality='Exact census and candidate dictionaries, including output IDs, all physical rows, N,w and every schedule field',
                stage_cache_chain_verified=True,domain_sha256=digest(args.domain),
                verifier_sha256=digest(Path(__file__)),receipts=verified)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='receipts'}))


if __name__=='__main__':main()
