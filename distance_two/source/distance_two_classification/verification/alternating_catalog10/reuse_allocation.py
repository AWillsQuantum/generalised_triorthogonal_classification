"""Run an already staged Perlmutter deep-search lane on explicitly released physical cores."""
import argparse
import json
from pathlib import Path
import shlex
import subprocess

from launch import D2, digest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('registration',type=Path)
    parser.add_argument('--allocation',required=True,type=int)
    parser.add_argument('--first',required=True,type=int)
    parser.add_argument('--last',required=True,type=int)
    parser.add_argument('--minutes',required=True,type=int)
    args=parser.parse_args()
    prior=json.loads(args.registration.read_bytes());stem=prior['source']
    assert prior['cluster']=='perlmutter' and stem.startswith('ten-deep-') and 0<=args.first<=args.last<128
    stemdir=D2/'staging'/stem;assert digest(stemdir/'manifest.json')==prior['manifest_sha256']
    conf=json.loads((D2/'cluster/config.json').read_bytes())['clusters']['perlmutter']
    home=conf['home'];src=home+'/source/'+stem
    out=conf['scratch']+'/results/within-'+str(args.allocation)+'/'+stem
    cores=f'{args.first}-{args.last}';workers=args.last-args.first+1
    log=home+'/logs/'+stem+'-within-'+str(args.allocation)+'.log'
    ssh=['ssh','-S',str(Path.home()/'.ssh/perlmutter-adam.sock'),'-o','BatchMode=yes','-o','ProxyCommand=false','adam@perlmutter.nersc.gov']
    def remote(fields):
        return subprocess.check_output([*ssh,shlex.join(fields)],text=True).strip()
    ownership=remote(['squeue','-h','-j',str(args.allocation),'-o','%u %a %T %l'])
    assert ownership.split()[:3]==['adam',conf['account'],'RUNNING']
    pending=remote(['squeue','-h','-j',str(prior['job']),'-o','%u %a %T'])
    assert pending.split()==['adam',conf['account'],'PENDING']
    assert remote(['sha256sum',src+'/manifest.json']).split()[0]==prior['manifest_sha256']
    command=['srun','--jobid='+str(args.allocation),'--overlap','-N','1','-n','1','-c','256','--cpu-bind=none',
             '--time='+str(args.minutes),'bash','-c','echo D2_STEP=$SLURM_JOB_ID.$SLURM_STEP_ID; exec taskset -c "$@"',
             'd2-search',cores,home+'/env/bin/python','-B',src+'/packed_excursions.py',src,out,'--workers',str(workers)]
    rec=D2/'cluster'/(stem+'-within-'+str(args.allocation)+'.json')
    with rec.open('x') as f:
        json.dump(dict(allocation=args.allocation,account=conf['account'],source=stem,original_job=prior['job'],
                       workers=workers,physical_cpus=cores,output=out,remote_log=log,upper_bound_new_node_hours=0,
                       manifest_sha256=prior['manifest_sha256'],command=command),f,indent=2);f.write('\n')
    subprocess.run([*ssh,shlex.join(command)+' > '+shlex.quote(log)+' 2>&1'],check=True)
    print(stem,workers,out,flush=True)


if __name__=='__main__':
    main()
