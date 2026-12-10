"""Positive and adversarial controls for independent bidirectional comparison."""
import hashlib,importlib.util,json,shutil,sqlite3,subprocess,sys
from pathlib import Path
H=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('compare_pm',H/'compare_pm_final.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rejects(f):
 try:f()
 except ValueError:return True
 raise AssertionError('Invalid map accepted')
control=H/'pm-final-cohort-control-v1';rows=json.loads((control/'comparisons.json').read_bytes());assert len(rows)==189
row=rows[0];raw=row['raw_words'];target=row['official_words'];basis=row['official_basis'];checks={}
checks['genuine_189_bidirectional_maps']=all(x['exact_canonical_key_equal']and x['both_directions_replayed']for x in rows)
transvection=[1<<i for i in range(11)];transvection[0]^=2
changed=v.transform(target,transvection)
assert tuple(target)!=changed
changed_basis=[v.linear(basis,x)for x in transvection]
result=v.compare_maps(raw,changed,changed_basis,target,basis)
checks['valid_equivalent_noncanonical_key_detected']=not result['exact_canonical_key_equal']and result['both_directions_replayed']
checks['singular_basis_rejected']=rejects(lambda:v.verify_map(raw,target,[basis[0],basis[0],*basis[2:]]))
checks['out_of_range_basis_rejected']=rejects(lambda:v.verify_map(raw,target,[2048,*basis[1:]]))
checks['changed_canonical_word_rejected']=rejects(lambda:v.verify_map(raw,[target[0]^1,*target[1:]],basis))
checks['changed_raw_word_rejected']=rejects(lambda:v.verify_map([raw[0]^1,*raw[1:]],target,basis))
checks['tensor_padding_rejected']=rejects(lambda:v.transform([*raw[:3],raw[3]|(1<<39)],basis))
# A coherently rebound copied DB cannot turn an invalid map into a passing audit.
O=H/'pm-final-comparison-controls-v1';O.mkdir(exist_ok=False)
publication=v.D/'results/unit30-q11-cohort-a985d61b18e4e02b/fallback/resolution.json';pub=json.loads(publication.read_bytes())
original=v.D/pub['per_ordinal_basis_database'];oldpin=sha(original);copied=O/'corrupt-copy.sqlite';shutil.copyfile(original,copied)
with sqlite3.connect(copied)as db:
 db.execute('UPDATE maps SET basis=? WHERE raw=?',(v.BASIS.pack(basis[0],basis[0],*basis[2:]),v.WORDS.pack(*raw)))
pub['per_ordinal_basis_database']=str(copied.relative_to(v.D));pub['per_ordinal_basis_database_sha256']=sha(copied)
shutil.copyfile(publication.parent/pub['records']['file'],O/pub['records']['file'])
fake=O/'resolution.json';fake.write_text(json.dumps(pub)+'\n')
cmd=[sys.executable,'-B',str(H/'compare_pm_final.py'),'--resolution',str(fake),'--resolution-sha256',sha(fake),
 '--physical',str(v.D/'data/unit30-q11-positive-cohort/q11-logical-u32be.bin'),'--output',str(O/'rejected')]
p=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
assert p.returncode!=0 and 'Dependent basis' in p.stderr and not(O/'rejected/audit.json').exists()
checks['coherently_rebound_invalid_official_basis_rejected']=True
checks['official_database_unchanged']=sha(original)==oldpin
assert all(checks.values())
proof=dict(schema='d2-pm-final-comparison-controls-v1',status='PASS',checks=checks,
 sources={p.name:sha(p)for p in(Path(__file__),H/'compare_pm_final.py')},
 genuine_control_sha256=sha(control/'audit.json'),original_database_sha256=oldpin,
 negative_canonical_comparison=result)
(O/'audit.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(dict(status='PASS',checks=len(checks),sha256=sha(O/'audit.json'))))
