"""Reverse kernel regressions including independent literal-basis checks and proof replay."""
import importlib.util
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from test_width import allowed_bases, interval_width, linear_span, WITNESS_15

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "verification"))
from width import reverse_decision, schedule


class ReverseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.binary = Path(cls.tmp.name)/"reverse"
        cls.profile = Path(cls.tmp.name)/"profile"
        for src, dest in (("reverse.cpp",cls.binary),("test_reverse_profile.cpp",cls.profile)):
            subprocess.run([os.environ.get("CXX","c++"), "-std=c++17","-O2",
                            str(HERE/src),"-o",str(dest)],check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self,rows,k,w,*limits):
        return json.loads(subprocess.check_output([str(self.binary),"--outputs",str(k),
                                                   "--threshold",str(w),*limits],text=True,
                                                  input="\n".join(rows)+"\n"))

    def test_profile(self):
        subprocess.run([str(self.profile)],check=True)

    def test_batch_basis_oracle_and_python(self):
        rng=random.Random(771210)
        jobs=[]
        for n in range(3,6):
            for level in range(6):
                rank=1+level%3
                while True:
                    ws=[rng.randrange(1,1<<n) for _ in range(rank)]
                    if len(linear_span(ws))==1<<rank:
                        break
                rows=[f"{w:0{n}b}" for w in ws]
                k=level%(rank+1)
                bases=list(allowed_bases(rows,k))
                optimum=min(interval_width(b,k,o) for b in bases
                            for o in itertools.permutations(range(n)))
                for w in range(rank+1): jobs.append((rows,k,w,optimum))
        command="".join(f"@ {k} {w}\n"+"\n".join(rows)+"\n" for rows,k,w,_ in jobs)
        res=subprocess.check_output([str(self.binary),"--batch"],text=True,input=command)
        decisions=[json.loads(r) for r in res.splitlines()]
        self.assertEqual(len(decisions),len(jobs))
        for (rows,k,w,opt),q in zip(jobs,decisions):
            with self.subTest(rows=rows,k=k,w=w):
                truth="NO" if w<opt else "YES"
                self.assertEqual(q["status"],truth)
                self.assertEqual(reverse_decision(rows,k,w)["status"],truth)
                if truth=="YES":
                    self.assertEqual(schedule(rows,k,q["order_1based"])["width"],q["width_of_order"])
                    self.assertLessEqual(q["width_of_order"],w)

    def test_deterministic_limits_and_receipt(self):
        no=self.run_case(WITNESS_15,1,3)
        self.assertEqual(no["status"],"NO")
        unknown=self.run_case(WITNESS_15,1,3,"--max-hyperplanes",str(no["hyperplanes_examined"]-1))
        self.assertEqual((unknown["status"],unknown["limit"]),("UNKNOWN","hyperplane_limit"))
        self.assertNotIn("order_1based",unknown)
        mod=importlib.util.spec_from_file_location("reverse_replay",HERE/"reverse.replay.py")
        replay=importlib.util.module_from_spec(mod)
        mod.loader.exec_module(replay)
        proof=replay.receipt(WITNESS_15,no)
        replay.replay(self.binary,proof)
        proof["decision"]["trace64"]="incorrect"
        with self.assertRaises(ValueError): replay.replay(self.binary,proof)
        with self.assertRaises(ValueError): replay.receipt(WITNESS_15,unknown)

    def test_state_and_time_limits_fail_closed(self):
        rows=["1111111001","1111000010","1111101101","0101101001","0001101111"]
        q=self.run_case(rows,0,2,"--max-states","1")
        self.assertEqual((q["status"],q["limit"],q["visited_states"]),("UNKNOWN","state_limit",1))
        self.assertNotIn("order_1based",q)
        ident=["0"*i+"1"+"0"*(53-i) for i in range(54)]
        q=self.run_case(ident,0,0,"--seconds","0.001")
        self.assertEqual((q["status"],q["limit"]),("UNKNOWN","time_limit"))
        self.assertNotIn("order_1based",q)

    def test_validation(self):
        for args,text in [(["--batch"],"@ 1 4\n@ 1 3\n100\n"),
                          (["--outputs","1","--threshold","3","--max-hyperplanes","0"],"1\n")]:
            proc=subprocess.run([str(self.binary),*args],input=text,text=True,capture_output=True)
            self.assertEqual(proc.returncode,2)


if __name__=="__main__":
    unittest.main()
