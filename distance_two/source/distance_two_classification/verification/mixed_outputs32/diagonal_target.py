"""Complete a single check space under the original registered length-32 lane identity."""
import argparse
from pathlib import Path
import sys


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','scratch'):p.add_argument(name,type=Path)
    p.add_argument('threads',type=int);a=p.parse_args()
    sys.path.insert(0,str(a.source));import capture
    assert __debug__ and a.source.name=='wide-2bb344195307ba38'
    assert capture.sha(a.source/'manifest.sha256').startswith('2bb344195307ba38')
    lane=a.source/'engaging-heavy-10.json';plan=capture.json.loads(lane.read_bytes())
    target=next(g for g in plan['groups'] if g['check_space_id']=='n32-r3-d580c67c6c25f55e')
    exe=a.scratch/'build'/a.source.name/'raw-projective-wide';build=exe.with_suffix('.build.json')
    assert capture.sha(exe)==capture.json.loads(build.read_bytes())['binary_sha256']
    common=dict(domain_sha256=plan['domain_sha256'],lane_sha256=capture.sha(lane),binary_sha256=capture.sha(exe),
                build_sha256=capture.sha(build),driver_sha256=capture.sha(a.source/'capture.py'))
    capture.capture(target,exe,a.scratch/'results'/(a.source.name+'-'+lane.stem),common,a.threads)


if __name__=='__main__':main()
