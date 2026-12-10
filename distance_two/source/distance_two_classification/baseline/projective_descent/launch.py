"""Register finite independent n28 projective-descent campaigns on both sites."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path.insert(0, str(D2/'cluster'))
from submit_recorded import submit, save_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot')
    args = parser.parse_args()
    snapshot = args.snapshot
    if not (D2/'staging'/(snapshot+'.manifest.json')).exists():
        raise ValueError('Missing immutable snapshot')
    record = HERE/'production-jobs.json'
    if record.exists():
        raise ValueError('Campaign already registered')
    settings = json.loads((D2/'cluster/config.json').read_bytes())['clusters']
    result = dict(snapshot=snapshot, n=28, jobs=[])
    save_json(record, result)

    def job(site, k, workers, memory, minutes, dependency=None):
        home = settings[site]['home']
        name = f'd2-proj28-q{k}'
        command = ['sbatch', '--parsable', '--job-name='+name, '--chdir='+home,
                   '--output='+home+'/logs/'+name+'-%j.log', '-N', '1', '-n', '1',
                   '-t', f'{minutes//60:02}:{minutes%60:02}:00']
        if dependency:
            command += ['--dependency=afterok:'+str(dependency)]
        if site == 'engaging':
            command += ['-p', 'mit_normal', '-A', 'mit_amf_advanced_cpu', '--qos=mit_amf_advanced_cpu',
                        '-c', str(workers), '--mem='+str(memory)+'G']
        else:
            cpus = max(2*workers, 2*((memory*1024+2*1905-1)//(2*1905)))
            command += ['-A', 'm5306', '-C', 'cpu', '-q', 'shared', '-c', str(cpus), '--mem='+str(memory)+'G']
        command += [home+'/source/'+snapshot+'/distance_two_classification/baseline/projective_descent/cluster.sbatch',
                    site, snapshot, '28', str(k), str(workers), str(minutes*60-90), '8']
        number = submit(site, snapshot, command)
        result['jobs'].append(dict(cluster=site, k=k, job_id=number, command=command,
                                   workers=workers, memory_gib=memory, minutes=minutes,
                                   campaign=settings[site]['scratch']+'/results/'+snapshot+'-n28'))
        save_json(record, result)
        print(site, k, number, flush=True)
        return number

    parent = None
    for k, workers, memory, minutes in [(13, 2, 8, 5), (12, 8, 16, 10), (11, 24, 64, 45), (10, 24, 64, 90)]:
        parent = job('engaging', k, workers, memory, minutes, parent)
    parent = None
    for k, workers, memory, minutes in [(13, 2, 8, 5), (12, 8, 20, 10), (11, 16, 48, 45)]:
        parent = job('perlmutter', k, workers, memory, minutes, parent)


if __name__ == '__main__':
    main()
