"""Combine pinned positive range inventories, retaining one exact replica per interval."""
import argparse,json
from pathlib import Path
from prepare import read,save,sha
from extract_ranges import local

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--bundle',nargs=2,action='append',required=True);a=p.parse_args()
    common=None;entries={};sources=[]
    for filename,pin in a.bundle:
        path=Path(filename);assert sha(path)==pin;v=read(path);assert v['schema']=='d2-q11-completed-ranges-positive-bundle-v1'
        authority={k:v[k]for k in('schema','physical','proof','proof_sha256','audit','audit_sha256')}
        if common is None:common=authority
        else:assert common==authority
        sources.append(dict(file=str(path),sha256=pin))
        for entry in v['ranges']:
            receipt=local(entry['receipt']);assert sha(receipt)==entry['receipt_sha256'];r=read(receipt);interval=r['inputs']['range'];key=(interval['first'],interval['count'])
            if key in entries:
                old=read(local(entries[key]['receipt']));assert old['inputs']['range']==interval
                # No complete-domain claim is made by choosing a source replica.
                # The full scientific collector independently checks all replicas.
                if entry['receipt']<entries[key]['receipt']:entries[key]=entry
            else:entries[key]=entry
    ranges=[entries[k]for k in sorted(entries)];end=0
    for first,count in sorted(entries):assert first>=end and count>0;end=first+count
    value=dict(common,ranges=ranges,source_bundles=sources,producer_sha256=sha(Path(__file__)),scope='Selected completed intervals only; one pinned exact source per interval. No complete output coverage assertion.')
    a.output.parent.mkdir(parents=True,exist_ok=True);save(a.output,value);print(json.dumps(dict(output=str(a.output),sha256=sha(a.output),ranges=len(ranges))),flush=True)

if __name__=='__main__':main()
