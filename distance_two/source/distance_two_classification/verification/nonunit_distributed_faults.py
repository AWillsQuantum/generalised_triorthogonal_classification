"""Independent hostile checks of the new nonunit index geometry boundary."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile

HERE=Path(__file__).resolve().parent;BASE=HERE.parent/'baseline/nonunit_distributed'
sys.path.insert(0,str(BASE));import indexed
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,value):path.write_text(json.dumps(value)+'\n')
def main():
    source=BASE/'local-control-v3/index01';output=HERE/'nonunit-distributed-fault-audit.json';assert not output.exists()
    original=json.loads((source/'index.json').read_bytes());checks=[]
    assert indexed.read_index(source/'index.json')==original
    with tempfile.TemporaryDirectory(prefix='nonunit-index-test-',dir=HERE) as temp:
        root=Path(temp)
        for field in ('support_order','quotient_dimension'):
            folder=root/field;shutil.copytree(source,folder);value=copy.deepcopy(original);value['parent_header'][field]+=1
            receipt=json.loads((folder/'parent.receipt.original.json').read_bytes());receipt['header']=value['parent_header'];write(folder/'parent.receipt.original.json',receipt)
            value['parent_receipt_sha256']=sha(folder/'parent.receipt.original.json');write(folder/'index.json',value)
            try:indexed.read_index(folder/'index.json')
            except AssertionError:checks.append(dict(case='coherent_'+field,status='rejected'))
            else:raise AssertionError('Incorrect independent geometry admitted')
        folder=root/'changed_geometry';folder.mkdir();shutil.copyfile(BASE/'driver.py',folder/'driver.py');(folder/'geometry.py').write_bytes((BASE/'geometry.py').read_bytes()+b'\n# altered installed source\n')
        old=indexed.HERE;indexed.HERE=folder
        try:
            try:indexed.read_index(source/'index.json')
            except ValueError as error:assert 'Changed independent geometry' in str(error);checks.append(dict(case='changed_installed_geometry',status='rejected'))
            else:raise AssertionError('Changed source admitted')
        finally:indexed.HERE=old
        for segment in (-1,len(original['segments'])):
            try:indexed.shard(Path('/must-not-execute'),source/'index.json',segment,root/'must-not-publish.jsonl')
            except ValueError as error:assert str(error)=='Invalid segment ID';checks.append(dict(case=f'bad_segment_{segment}',status='rejected'))
            else:raise AssertionError('Invalid range admitted')
        assert not (root/'must-not-publish.jsonl').exists()
    hashes={str(p.relative_to(HERE.parent)):sha(p) for p in [Path(__file__),BASE/'geometry.py',BASE/'driver.py',BASE/'indexed.py',BASE/'import_level.py',BASE/'resource_runner.py',BASE.parent/'staged_production/process_control.py',source/'index.json']}
    write(output,dict(status='PASS',checks=checks,sources=hashes,scope='Independent geometry and source/range boundary tests; native scientific enumeration is covered by the separate full-level controls.'))
    print(json.dumps(dict(status='PASS',tests=len(checks))))
if __name__=='__main__':main()
