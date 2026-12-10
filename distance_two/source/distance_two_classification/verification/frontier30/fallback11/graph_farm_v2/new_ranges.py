"""Avoid re-extracting exact physical intervals whose graph tasks are already registered.

This is an execution worklist only. A registered job may still be unresolved;
its original query package and checkpoints remain the retry authority. No
physical protocol or output class is excluded by this worklist.
"""
import argparse,json
from pathlib import Path
from prepare import D2,read,sha,save
from extract_ranges import local

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('bundle',type=Path);p.add_argument('bundle_sha256');p.add_argument('output',type=Path);a=p.parse_args();assert sha(a.bundle)==a.bundle_sha256
    body=read(a.bundle);assert body['schema']=='d2-q11-completed-ranges-positive-bundle-v1';proof=read(local(body['proof']));assert sha(local(body['proof']))==body['proof_sha256'];rawpin=proof['logical_records']['sha256']
    processed={};registrations=[]
    for path in sorted((D2/'cluster').glob('q11-graph-farm-v2-*-regular.json')):
        r=read(path);assert r['schema']=='d2-q11-positive-graph-farm-submission-v2'and r['registered']is True
        stage=D2/'staging'/r['snapshot'];assert sha(stage/'manifest.json')==r['manifest_sha256'];m=read(stage/'manifest.json');assert sha(stage/'queries.json')==m['files']['queries.json'];query=read(stage/'queries.json')
        assert query['schema']=='d2-q11-sparse-graph-queries-v2'and query['purpose']=='fresh-positive-fallback-maps'
        for evidence in query.get('range_evidence',[]):
            key=(evidence['source_input_sha256'],evidence['range']['first'],evidence['range']['count'],evidence['range']['sha256'])
            processed[key]=dict(registration_sha256=sha(path),manifest_sha256=r['manifest_sha256'])
        if query.get('range_evidence'):registrations.append(dict(file=str(path.relative_to(D2)),sha256=sha(path),manifest_sha256=r['manifest_sha256']))
    keep=[];earlier=[]
    for entry in body['ranges']:
        receipt=local(entry['receipt']);assert sha(receipt)==entry['receipt_sha256'];value=read(receipt)['inputs']['range'];key=(rawpin,value['first'],value['count'],value['sha256'])
        if key in processed:earlier.append(dict(range=value,**processed[key]))
        else:keep.append(entry)
    output=dict(body,ranges=keep,source_inventory_sha256=a.bundle_sha256,already_extracted_registered_intervals=earlier,registration_pins=registrations,
                worklist_producer_sha256=sha(Path(__file__)),scope='Execution worklist only. Previously extracted positive graph queries remain in their original registered packages, including unresolved or pending cases. No physical/output exclusion or completeness claim.')
    save(a.output,output);print(json.dumps(dict(ranges=len(keep),previously_extracted=len(earlier),sha256=sha(a.output))),flush=True)

if __name__=='__main__':main()
