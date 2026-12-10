"""Hash-checked streaming transport of immutable native checkpoints.

This is storage orchestration only. It neither asserts child completeness nor
changes native/campaign identities. The original native replay remains required.
"""
import argparse,contextlib,fcntl,hashlib,json,os,re,shutil,signal,sys,tarfile,tempfile,time
from pathlib import Path

INDEX='0b4677592adb47e7b81d890882e50bd43acee2337f06b7a74afff7dae92a6e2a'
CAMPAIGN='b04651e754e3bfcc605d4ec2b6d826893997a236abac7fd1a42152a3cd3afae9'
STORAGE='c365d8383013ca72b20acfdbeba2076da3677e6d31f149d86e352682bcc4455b'
PATTERN=re.compile(r'[0-9]{9}-[0-9]{5}\.jsonl\.(?:zst|receipt\.json)\Z')
def sha(path):
    with Path(path).open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def packed(value):return(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
def checked_campaign(path):
    if sha(path/'q11-parent-index.json')!=INDEX or sha(path/'campaign.json')!=CAMPAIGN:raise ValueError('Wrong original campaign')
    return json.loads((path/'q11-parent-index.json').read_bytes()),json.loads((path/'campaign.json').read_bytes())
def inventory(a):
    index,campaign=checked_campaign(a.campaign);rows=[];files={};missing=[]
    if len(set(a.lanes))!=len(a.lanes)or not a.lanes or any(x<0 or x>=16 for x in a.lanes):raise ValueError('Invalid selected lanes')
    eligible={i for i in range(len(index['ranges']))if i%16 in a.lanes}
    if a.range_ids is not None:
        if len(set(a.range_ids))!=len(a.range_ids)or not set(a.range_ids)<=eligible:raise ValueError('Selected ranges outside owned lanes')
        eligible=set(a.range_ids)
    folder=a.campaign/'q11-parts-zstd'
    for i,entry in enumerate(index['ranges']):
        if i not in eligible:continue
        name=f"{entry['start']:09}-{entry['count']:05}.jsonl.zst";file=folder/name;receipt=file.with_suffix('.receipt.json')
        if not receipt.exists():missing.append(i);continue
        value=json.loads(receipt.read_bytes())
        expected=dict(domain=campaign['domain'],start=entry['start'],count=entry['count'],payload_sha256=entry['payload_sha256'])
        if value['schema']!='d2-projective-native-zstd-v1'or value['native']['inputs']!=expected or value['storage_source_sha256']!=STORAGE:raise ValueError('Wrong checkpoint source binding')
        if value['storage']['codec']!='zstandard'or value['storage']['level']!=3 or file.stat().st_size!=value['storage']['compressed_bytes']:raise ValueError('Wrong compressed object metadata')
        files[name]=dict(bytes=file.stat().st_size,sha256=value['storage']['compressed_sha256'],kind='native_zstd')
        files[receipt.name]=dict(bytes=receipt.stat().st_size,sha256=sha(receipt),kind='native_receipt')
        rows.append(dict(range_id=i,start=entry['start'],count=entry['count'],file=name,receipt=receipt.name,native_stdout_sha256=value['native']['output_sha256']))
    result=dict(schema='d2-native-checkpoint-transport-v1',scope='Selected immutable checkpoints only; no completeness claim.',index_sha256=INDEX,campaign_sha256=CAMPAIGN,transport_source_sha256=sha(__file__),lanes=sorted(a.lanes),selected_range_ids=sorted(eligible),ranges=rows,missing_range_ids=missing,files=files,total_bytes=sum(x['bytes']for x in files.values()))
    sys.stdout.buffer.write(packed(result))
def load_inventory(a):
    if sha(a.inventory)!=a.expected_inventory_sha256:raise ValueError('Caller-pinned transport inventory changed')
    result=json.loads(a.inventory.read_bytes())
    if result['schema']!='d2-native-checkpoint-transport-v1'or result['index_sha256']!=INDEX or result['campaign_sha256']!=CAMPAIGN or result['transport_source_sha256']!=sha(__file__):raise ValueError('Wrong transport identity')
    if not result['lanes']or len(set(result['lanes']))!=len(result['lanes'])or any(type(x)is not int or not 0<=x<16 for x in result['lanes']):raise ValueError('Invalid transport lanes')
    if any(not PATTERN.fullmatch(name)or not 0<record['bytes']<2**32 or len(record['sha256'])!=64 for name,record in result['files'].items()):raise ValueError('Unsafe transport object')
    if any(record['kind']!=('native_zstd'if name.endswith('.zst')else'native_receipt')for name,record in result['files'].items()):raise ValueError('Wrong transport object type')
    if result['total_bytes']!=sum(x['bytes']for x in result['files'].values())or result['total_bytes']>2**41:raise ValueError('Invalid transport size bound')
    return result
def send(a):
    checked_campaign(a.campaign);value=load_inventory(a);folder=a.campaign/'q11-parts-zstd'
    # Files are already atomically published and immutable. The receiver hashes
    # the actual data while writing, so no second source-side bulk read is needed.
    with tarfile.open(fileobj=sys.stdout.buffer,mode='w|')as archive:
        for name,record in value['files'].items():
            file=folder/name
            if not file.is_file()or file.is_symlink()or file.stat().st_size!=record['bytes']:raise ValueError('Source object changed')
            archive.add(file,arcname=name,recursive=False)
def receive(a):
    checked_campaign(a.campaign);value=load_inventory(a)
    # These are exactly the original native lane locks. A queued job or another
    # receiver cannot race the collision checks or publication.
    with contextlib.ExitStack()as stack:
        for lane in sorted(value['lanes']):
            lock=stack.enter_context((a.campaign/f'lane-{lane:04}-of-0016.lock').open('a'))
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        receive_locked(a,value)
def receive_locked(a,value):
    folder=a.campaign/'q11-parts-zstd';folder.mkdir(exist_ok=True)
    if shutil.disk_usage(a.campaign).free<value['total_bytes']+2**30:raise ValueError('Insufficient transfer staging space')
    deadline=time.monotonic()+a.seconds;private=Path(tempfile.mkdtemp(prefix='.transport-',dir=a.campaign));seen=set();started=time.monotonic()
    try:
        with tarfile.open(fileobj=sys.stdin.buffer,mode='r|')as archive:
            for member in archive:
                if time.monotonic()>=deadline:raise TimeoutError('Finite transfer deadline')
                name=member.name
                if name in seen or name not in value['files']or not member.isfile()or member.size!=value['files'][name]['bytes']:raise ValueError('Unexpected archive member')
                digest=hashlib.sha256();size=0
                with archive.extractfile(member)as source,(private/name).open('xb')as out:
                    while block:=source.read(1<<20):
                        if time.monotonic()>=deadline:raise TimeoutError('Finite transfer deadline')
                        size+=len(block)
                        if size>member.size:raise ValueError('Oversize member')
                        digest.update(block);out.write(block)
                if size!=member.size or digest.hexdigest()!=value['files'][name]['sha256']:raise ValueError('Transferred object hash mismatch')
                seen.add(name)
        if seen!=set(value['files']):raise ValueError('Incomplete transfer object set')
        # Validate every destination collision before publishing any new receipt.
        for name in seen:
            destination=folder/name
            if destination.exists()and sha(destination)!=value['files'][name]['sha256']:raise ValueError('Conflicting original checkpoint')
        if time.monotonic()>=deadline:raise TimeoutError('Finite transfer deadline before publication')
        for kind in ('native_zstd','native_receipt'):
            for name,record in value['files'].items():
                if record['kind']!=kind:continue
                destination=folder/name
                if destination.exists():(private/name).unlink()
                else:(private/name).replace(destination)
        result=dict(schema='d2-native-checkpoint-transfer-verified-v1',inventory_sha256=a.expected_inventory_sha256,transport_source_sha256=sha(__file__),index_sha256=INDEX,campaign_sha256=CAMPAIGN,verified_objects=len(seen),verified_bytes=value['total_bytes'],ranges=len(value['ranges']),elapsed_seconds=time.monotonic()-started,scope='Exact compressed/receipt bytes verified. Original native replay and final union audit remain required.')
        proof=a.campaign/('transport-'+a.expected_inventory_sha256+'.json')
        if proof.exists():
            previous=json.loads(proof.read_bytes())
            for key in ('inventory_sha256','verified_objects','verified_bytes','ranges'):
                if previous[key]!=result[key]:raise ValueError('Changed transfer result')
        else:
            temporary=private/'transport-proof.json';temporary.write_bytes(packed(result));temporary.replace(proof)
        sys.stdout.buffer.write(packed(result))
    finally:
        # This private directory contains only this invocation's unpublished copies.
        shutil.rmtree(private)
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='mode',required=True)
    x=sub.add_parser('inventory');x.add_argument('campaign',type=Path);x.add_argument('--lanes',nargs='+',type=int,required=True);x.add_argument('--range-ids',nargs='+',type=int)
    for mode in ('send','receive'):
        x=sub.add_parser(mode);x.add_argument('campaign',type=Path);x.add_argument('inventory',type=Path);x.add_argument('--expected-inventory-sha256',required=True)
        x.add_argument('--seconds',type=int,default=7200)
    a=p.parse_args()
    if a.mode=='inventory':inventory(a);return
    if not 1<=a.seconds<=14400:raise ValueError('Invalid finite transport deadline')
    def expire(*_):raise TimeoutError('Finite transport deadline')
    previous={sig:signal.signal(sig,expire)for sig in(signal.SIGALRM,signal.SIGTERM,signal.SIGINT)};signal.alarm(a.seconds)
    try:globals()[a.mode](a)
    finally:
        signal.alarm(0)
        for sig,handler in previous.items():signal.signal(sig,handler)
if __name__=='__main__':main()
