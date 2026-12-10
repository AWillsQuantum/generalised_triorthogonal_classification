"""Parse the two n32 Magma catalogues as data and validate physical seeds."""
from collections import Counter
from itertools import combinations_with_replacement
import hashlib
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[1]/'verification/selfdual-seeds/n32'


def rank(rows):
    pivots={}
    for v in rows:
        while v:
            p=(v&-v).bit_length()-1
            if p not in pivots:pivots[p]=v;break
            v^=pivots[p]
    return len(pivots)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def parse(path,expected):
    compact=re.sub(r'\s','',path.read_text())
    assert compact.startswith('codes:=[PowerStructure(CodeLinFld)|') and compact.endswith('];')
    body=compact[len('codes:=[PowerStructure(CodeLinFld)|'):-2]
    codes=body.split('>,LinearCode<');output=[]
    for index,code in enumerate(codes):
        if index==0:assert code.startswith('LinearCode<');code=code[len('LinearCode<'):]
        if index==len(codes)-1:assert code.endswith('>');code=code[:-1]
        assert code.startswith('GF(2),32|');encoded=code[len('GF(2),32|'):]
        vectors=re.findall(r'\[(?:GF\(2\)\|)?([01](?:,[01])*)\]',encoded)
        # Accept the two literal vector syntaxes used by the database, and
        # reject every other Magma expression rather than executing it.
        normalized=encoded.replace('GF(2)|','')
        assert ','.join('['+v+']' for v in vectors)==normalized
        rows=[]
        for v in vectors:
            bits=list(map(int,v.split(',')));assert len(bits)==32
            rows.append(sum(b<<j for j,b in enumerate(bits)))
        assert len(rows)==16 and rank(rows)==16
        assert all((a&b).bit_count()%2==0 for a,b in combinations_with_replacement(rows,2))
        assert rank(rows+[(1<<32)-1])==16
        output.append(rows)
    assert len(output)==expected
    return output


def write(path,data):
    if path.exists():assert path.read_bytes()==data
    else:path.write_bytes(data)


def main():
    OUT.mkdir(parents=True,exist_ok=True);allcodes=[];metadata=[];hist=Counter();early=[];inputs=[]
    for name,count in [('32-I.magma',3210),('32-II.magma',85)]:
        path=HERE/'catalogues'/name;codes=parse(path,count)
        for index,rows in enumerate(codes):
            assert all(v.bit_count()%4==0 for v in rows)==(name=='32-II.magma')
            full=[(1<<32)-1];logical=[]
            for row in rows:
                if rank(full+[row])>len(full):full.append(row);logical.append(row)
            assert len(logical)==15
            columns={tuple((v>>j)&1 for v in full) for j in range(32)}
            projective=len(columns)==32
            pairs=list(combinations_with_replacement(logical,2))
            intrinsic=rank(sum(((v&a&b).bit_count()%2)<<i for i,(a,b) in enumerate(pairs)) for v in logical)
            hist[('projective' if projective else 'nonprojective',intrinsic)]+=1
            record=dict(n=32,k=15,r=1,logical_rows=logical,check_rows=[(1<<32)-1],intrinsic_k=intrinsic,
                        projective=projective,source_file=name,source_index=index)
            inputs.append(record)
            if projective and intrinsic==15 and len(early)<3:early.append(record)
        allcodes+=codes;metadata.append(dict(file=name,sha256=sha(path),codes=len(codes),
            url='https://www.math.is.tohoku.ac.jp/~munemasa/research/codes/data/2/'+name))
    assert len(early)==3
    combined='codes:=\n[PowerStructure(CodeLinFld)|\n'+',\n'.join('LinearCode<GF(2),32|'+','.join('[GF(2)|'+','.join(str(row>>j&1) for j in range(32))+']' for row in rows)+'>' for rows in allcodes)+'\n];\n'
    destination=HERE/'catalogues/32-combined.magma';write(destination,combined.encode())
    write(OUT/'input-codes.jsonl',''.join(json.dumps(x,separators=(',',':'))+'\n' for x in inputs).encode())
    write(OUT/'early-intrinsic15-projective.jsonl',''.join(json.dumps(x)+'\n' for x in early).encode())
    report=dict(schema='d2-n32-selfdual-catalogue-input-v1',codes=len(inputs),sources=metadata,combined_sha256=sha(destination),
                input_jsonl_sha256=sha(OUT/'input-codes.jsonl'),early_examples_sha256=sha(OUT/'early-intrinsic15-projective.jsonl'),
                projectivity_and_intrinsic_counts={f'{kind}-q{q}':count for (kind,q),count in sorted(hist.items())},
                parser_sha256=sha(Path(__file__)),database_page='https://www.math.is.tohoku.ac.jp/~mharada/research/codes/sd2.htm',
                completeness_status='Input validity only; exact flag uniqueness and orbit mass require the subsequent native/independent audits.')
    write(OUT/'inputs.json',(json.dumps(report,indent=2)+'\n').encode());print(json.dumps(report))


if __name__=='__main__':main()
