"""Extract one fully reconstructible q12 witness from the sealed indexed stream."""
import argparse,json,pathlib,sqlite3,sys
import collect
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sys.path.insert(0,str(D.parent/'research/verification'));from width import schedule
sha=collect.sha;read=collect.read;encode=collect.encode

def extract(directory,output_id,expected_identity):
 ip=directory/'identity.json';assert sha(ip)==expected_identity;identity=read(ip);assert identity['schema']=='d2-unit30-alternating12-streamed-identity-v1'and identity['alternating_only']and identity['maximum_input_length']==31
 index=directory/identity['index_file'];classes=directory/identity['classes_file'];assert sha(index)==identity['index_sha256']and sha(classes)==identity['classes_sha256']
 with sqlite3.connect('file:'+str(index.resolve())+'?mode=ro',uri=True)as db:
  rows=db.execute('SELECT offset,bytes,representative_idx,occurrences,dominated FROM classes WHERE output_id=?',(output_id,)).fetchall();assert len(rows)==1;offset,size,idx,count,dominated=rows[0]
 with classes.open('rb')as stream:stream.seek(offset);body=stream.read(size)
 row=json.loads(body);assert row['output_id']==output_id and row['representative_raw_index']==idx and row['physical_occurrences']==count and row['dominated_by_prior_n28']==bool(dominated)
 L=row['logical_rows'];Hh=row['check_rows'];R=L+Hh;assert(row['n'],row['r'],row['k'],row['intrinsic_k'],row['N'],row['w'])==(30,1,12,12,13,13)and Hh==[(1<<30)-1]and collect.rank(R)==13
 assert all(type(x)is int and 0<x<1<<30 for x in R)and all((x&y).bit_count()%2==0 for x in R for y in R)and collect.physical_intrinsic(L)==12
 assert len({sum(((x>>j)&1)<<i for i,x in enumerate(L))for j in range(30)})==30 and row['d_Z']==2 and row['error_coefficient']==435
 basis=row['basis_in_logical_rows'];assert len(basis)==collect.rank(basis)==12 and all(0<x<4096 for x in basis)and collect.physical_words([collect.combine(L,x)for x in basis])==row['output_words']
 width=read(directory/'width-certificate.json');assert width['column_order']==list(range(1,31))and width['N']==width['w']==13
 matrix=[format(x,'030b')[::-1]for x in R];timing=schedule(matrix,12,width['column_order']);assert timing['width']==13
 candidate=dict(row,kind='candidate',generator_matrix_rows=matrix,schedule=timing)
 return dict(schema='d2-extracted-unit30-alternating12-witness-v1',passed=True,candidate=candidate,identity_sha256=expected_identity,index_sha256=identity['index_sha256'],class_file_sha256=identity['classes_sha256'],class_record_sha256=__import__('hashlib').sha256(body).hexdigest(),width_certificate_sha256=sha(directory/'width-certificate.json'),source_sha256=sha(pathlib.Path(__file__)),independent_parity_helper_sha256=sha(H/'collect.py'),schedule_source_sha256=sha(D.parent/'research/verification/width.py'))

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=pathlib.Path);p.add_argument('output_id');p.add_argument('--identity-sha256',required=True);p.add_argument('--output',type=pathlib.Path);a=p.parse_args();result=extract(a.directory,a.output_id,a.identity_sha256)
 if a.output:assert not a.output.exists();a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_bytes(encode(result));print(json.dumps(dict(passed=True,output=str(a.output),sha256=sha(a.output))))
 else:print(json.dumps(result,indent=2))
if __name__=='__main__':main()
