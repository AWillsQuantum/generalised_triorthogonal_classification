"""Seal the exact earlier-dominance proof at check ranks eight and nine, length 34."""
from array import array
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations_with_replacement
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/"results/high-rank34-bilinear"
sys.path.insert(0,str(ROOT/"verification"))
from audit_cutoff import verify_matrix
sys.path.insert(0,str(ROOT/"analysis"))
from propose_logical_pruning import basis, nullspace
spec=importlib.util.spec_from_file_location("tensor_basis_check",ROOT/"baseline/projective_processing/verify.py")
verify=importlib.util.module_from_spec(spec);spec.loader.exec_module(verify)


def read(p): return json.loads(p.read_bytes())


def span(generators):
    words=[0]
    for x in generators: words += [y^x for y in words]
    return words


def syndrome_dimension(h,support):
    return len(basis([x&support for x in h]))


def main():
    assert __debug__
    evidence={}
    def bind(p):
        with p.open("rb") as f: value=hashlib.file_digest(f,"sha256").hexdigest()
        evidence[str(p.relative_to(ROOT))]=value
        return value
    directory=ROOT/"results/check-shorten34-r8-r9"
    admission=read(directory/"admission.json")
    assert bind(directory/"admission.json")=="3f5e2f1d1a03fa59ba00091758ae5dabe5b517ab4f0f4c4c296007c81a7bf5db"
    assert admission["status"]=="PASS" and bind(directory/"census.json")==admission["files"]["results/check-shorten34-r8-r9/census.json"]
    control=read(directory/"census.json")
    totals={}; outside={}
    for r in [8,9]:
        level=control["rank_results"][str(r)]
        p=directory/level["file"]
        assert bind(p)==level["sha256"]
        c=OUT/f"rank-0{r}-coefficients-u16be.bin";bind(c)
        run=subprocess.check_output([str(HERE/"replay"),str(r),str(p),str(c)],text=True)
        check=OUT/f"replay-r{r}.json";bind(check)
        s=json.loads(run);assert s==read(check)
        assert s["classes"]==level["records"] and s["eligible"]==level["physical_audit"]["distance_two_eligible"]
        coeff=array("H");coeff.frombytes(c.read_bytes())
        if sys.byteorder=="little":coeff.byteswap()
        assert len(coeff)==s["classes"] and coeff.count(65534)==s["outside_test"]
        with p.open("rb") as f:
            for i,value in enumerate(coeff):
                if value==65534:
                    assert r==8
                    f.seek(i*8*r);outside[i]=list(struct.unpack(">8Q",f.read(8*r)))
        totals[r]=s
    early9=ROOT/"results/alternating-nine-global-pareto.json";m9=read(early9);bind(early9)
    early8=ROOT/"verification/alternating_mass/audit-through8.json";m8=read(early8);bind(early8)
    assert m9["status"]=="PASS" and m9["complete_for_all_input_lengths"] and m9["output_classes"]==317
    assert len(m9["protocols"])==317 and all(v["n"]<=32 and v["N"]==v["w"]==10 for v in m9["protocols"])
    assert m8["status"]=="PASS" and all(x["saturated"] for x in m8["levels"]) and len(m8["records"])==31
    assert all(x["n"]<34 and x["N"]==x["w"]==x["q"]+1 for x in m8["records"])
    for p in ["analysis/SHORTENED_CHECKS.md","verification/alternating_reduction/PROOF.md",
              "verification/alternating_mass/independent-group-orders-through8.json","results/through24-certification.json"]:
        bind(ROOT/p)
    early=ROOT/"results/frontier-through24.json"
    assert bind(early)==read(ROOT/"results/through24-certification.json")["evidence"]["results/frontier-through24.json"]
    priors={}
    for v in read(early)["protocols"]:
        if v["intrinsic_k"]>4:continue
        key=(v["intrinsic_k"],tuple(v["output_words"]))
        if key not in priors or v["w"]<priors[key]["w"]:priors[key]=v
    worker=ROOT/"baseline/length30_31/build-local/tensor-worker-length31"
    assert bind(worker)==read(worker.with_suffix(".build.json"))["binary_sha256"];bind(worker.with_suffix(".build.json"))
    known={};class_refs={}
    def identify(rows):
        physical_key=(len(rows),tuple((a&b&c).bit_count()&1 for a,b,c in combinations_with_replacement(rows,3)))
        if physical_key not in known:
            result=json.loads(subprocess.check_output([str(worker),"--witness",str(len(rows)),*map(str,rows)]))
            assert result["intrinsic_k"]==len(rows)
            known[physical_key]=(result["intrinsic_k"],tuple(result["output_words"]),result["witness"]["basis_in_logical_rows"])
        q,words,change=known[physical_key]
        verify.replay_basis(dict(logical_rows=rows,intrinsic_k=q),change,q,list(words))
        v=priors[q,words]
        if v["output_id"] not in class_refs:
            verify_matrix(v)
            old=[int(s[::-1],2) for s in v["generator_matrix_rows"][:v["k"]]]
            ans=json.loads(subprocess.check_output([str(worker),"--witness",str(v["k"]),*map(str,old)]))
            verify.replay_basis(dict(logical_rows=old,intrinsic_k=q),ans["witness"]["basis_in_logical_rows"],q,list(words))
            class_refs[v["output_id"]]=dict(earlier_protocol=v,basis=ans["witness"]["basis_in_logical_rows"])
        return v
    group_file=OUT/"residual-domain.json";groups=read(group_file);bind(group_file)
    assert {v["index"]:v["check_rows"] for v in groups}==outside and len(groups)==len(outside)
    labelled_file=OUT/"labelled-census.json";reports={v["index"]:v for v in read(labelled_file)};bind(labelled_file)
    assert set(reports)=={v["index"] for v in groups if v["retained"]}
    label_counts=Counter();orbits=Counter();witness_examples={};collision_exclusions=0;noncollision_empty=[]
    for g in groups:
        h=g["check_rows"];idx=g["index"]
        v=nullspace([a&b for a,b in combinations_with_replacement(h,2)],34)
        q=g["analysis"]["quotient_basis"]
        assert basis(v)==basis(h+q) and len(v)==len(h)+len(q)
        if not g["retained"]:
            collision=g["analysis"]["collision"]
            if collision:
                i,j=collision["positions"];assert i!=j and all(((x>>i)^(x>>j))&1==0 for x in h+v)
                collision_exclusions+=1
            else:
                noncollision_empty.append(idx)
            continue
        info=reports[idx]
        checks=span(h);lifts=span(q);n=34
        @lru_cache(maxsize=None)
        def minimum_syndrome_rank(x):
            return min(syndrome_dimension(h,z^x) for z in checks if z!=x)
        rows_file=ROOT/info["physical_coefficients"];bind(rows_file)
        data=rows_file.read_bytes();p=0;count=Counter();output_counts=Counter()
        def audit(rows):
            assert len(basis(rows+h))==len(rows)+8
            assert all((a&b&z).bit_count()&1==0 for a,b in combinations_with_replacement(rows,2) for z in h)
            columns=[sum((x>>j&1)<<i for i,x in enumerate(rows+h)) for j in range(n)]
            assert len(set(columns))==n and len({c>>len(rows) for c in columns})<n and all(c>>len(rows) for c in columns)
            earlier=identify(rows)
            # At the first full prefix rank, its strict predecessor lies in a
            # hyperplane. The suffix contains the support of its nonzero word.
            lb=len(rows)+min(minimum_syndrome_rank(x) for x in span(rows))
            assert earlier["n"]<34 and earlier["N"]<=len(rows)+8 and earlier["w"]<=lb
            witness_examples.setdefault(earlier["output_id"],dict(check_index=idx,logical_rows=rows,
                                        input_lower_bound_on_width=lb))
            return earlier["output_id"]
        while p<len(data):
            k=data[p];p+=1;assert 1<=k<=4
            xs=struct.unpack_from(">"+str(k)+"H",data,p);p+=2*k
            assert all(0<x<len(lifts) for x in xs)
            rows=[lifts[x] for x in xs];oid=audit(rows)
            count[k]+=1;label_counts[oid]+=1;output_counts[oid]+=1
        assert count=={int(k):c for k,c in info["projective_by_dimension"].items()}
        native=OUT/"residual-native"/f"h{idx:08d}.jsonl"
        assert bind(native)==read(native.with_suffix(".receipt.json"))["output_sha256"];bind(native.with_suffix(".receipt.json"))
        weighted=Counter()
        for row in map(json.loads,native.open()):
            if row["kind"]=="raw_candidate":
                oid=audit(row["logical_rows"]);orbits[oid]+=1;weighted[oid]+=row["orbit_size"]
        assert output_counts==weighted
    assert not noncollision_empty and collision_exclusions+len(reports)==len(outside)
    assert sum(label_counts.values())==11928 and sum(orbits.values())==61
    for name in ("replay","scan","replay.cpp","scan.cpp","residual.py","labelled.py","certify.py","build/build.json"):
        bind(HERE/name)
    result=dict(status="PASS",n=34,distance=2,check_ranks=[8,9],rank_totals=totals,
                eligible_check_spaces=sum(s["eligible"] for s in totals.values()),
                residual_rank8_checks=len(outside),unavoidable_collision_checks=collision_exclusions,
                residual_fully_labelled_checks=len(reports),labelled_positives=sum(label_counts.values()),
                native_physical_orbits=sum(orbits.values()),native_by_output=orbits,labelled_by_output=label_counts,
                earlier_witnesses=class_refs,original_examples=witness_examples,new_pareto_rows=0,evidence=evidence)
    (OUT/"certificate.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(result["eligible_check_spaces"],sum(orbits.values()),sum(label_counts.values()),len(class_refs),flush=True)


if __name__=="__main__":
    main()
