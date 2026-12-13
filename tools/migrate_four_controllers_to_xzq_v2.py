"""Checkpoint two owned incremental streams and resume with xzq as cwd.

No old evidence is removed or overwritten. In-flight cases may be rerun;
completed lifecycle-bound cases are carried through the existing resume tools.
"""

import argparse
from datetime import UTC, datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time

BASE = Path('/home/amax/xzq')
PYTHON = '/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12'
BOOT = 'e54ff058-bbb3-49d4-baa4-a5be866519f4'
SOFT = '2026-09-06T22:02:00Z'
HARD = '2026-09-06T22:03:00Z'
FINAL = '2026-09-06T22:08:00Z'
ROWS = [('r9',2590683,141246785,2620423,142239612,'1,5,6,9','--four-rank-max','749'),
        ('r10',2590747,141247838,2620434,142240338,'8,14','--four-rank-min','750')]
GUARDIAN_PATH = BASE/'guard_four_cwd_migration_v1.py'
GUARDIAN_SHA = '4c5657ad212341d2ea1c106fc761a316fa94d066e989b7449eec6d3d9beb7910'
NEW_ROOTS = []


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open('x') as f:
        json.dump(value,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())


def proc(pid):
    p=Path('/proc')/str(pid)
    try:
        f=(p/'stat').read_text().rsplit(')',1)[1].split()
        return {'pid':pid,'state':f[0],'ppid':int(f[1]),'pgid':int(f[2]),
                'ticks':int(f[19]),'cwd':str((p/'cwd').resolve()),
                'argv':[x.decode() for x in (p/'cmdline').read_bytes().split(b'\0') if x]}
    except OSError:
        return None


def matches(row):
    p=proc(row['pid'])
    return p is not None and p['state']!='Z' and p['ticks']==row['ticks'] and p['argv']==row['argv']


def exact_signal(row, signum):
    fd=os.pidfd_open(row['pid'])
    try:
        if not matches(row):
            raise RuntimeError('registered process identity changed before signal')
        signal.pidfd_send_signal(fd,signum)
    finally:
        os.close(fd)


def inventory(row):
    stream,pid,ticks,super_pid,super_ticks,cores,rankflag,rankvalue=row
    c=proc(pid);s=proc(super_pid)
    assert c and c['ticks']==ticks and s and s['ticks']==super_ticks
    assert c['cwd']=='/home/amax' and s['cwd']=='/home/amax'
    oldroot=BASE/f'connectplay-four-batch-incremental-autocontroller-v4-20260906-{stream}'
    assert str(oldroot) in c['argv']
    builder=Path(c['argv'][1]).parents[1]
    assert builder.parent==BASE and c['argv'][1].endswith('/tools/run_four_batch_forcing_incremental_hourly_controller_v2.py')
    source=BASE/f'connectplay-four-batch-incremental-autoresume-v1-{stream}-g03-20260906-2100'
    run=Path(str(source)+'-run');launch=read(run/'launch.json')
    events=[json.loads(line) for line in (oldroot/'events.jsonl').read_text().splitlines()]
    continuation=[e for e in events if e.get('event')=='continuation_launched'][-1]
    assert continuation['source']==str(source) and continuation['run']==str(run)
    assert continuation['job_sha256']==launch['job_sha256']
    assert continuation['launch_pid']==super_pid and continuation['launch_pid_start_ticks']==super_ticks
    assert continuation['hard_stop_utc']==launch['hard_stop_utc']=='2026-09-06T21:00:00Z'
    assert continuation['source_manifest_sha256']==launch['source_manifest_sha256']==digest(source/'source-manifest.json')
    generation=continuation['generation']
    deployment=oldroot/'deployments'/f'{stream}-g{generation:02d}-2100'
    assert digest(deployment/'deployment.json')==continuation['deployment_sha256']
    dep=read(deployment/'deployment.json')
    assert dep['archive_sha256']==continuation['archive_sha256']==digest(deployment/'source.tar.gz')
    assert launch['pid']==super_pid and launch['pid_start_ticks']==super_ticks
    assert str(source) in s['argv'] and str(run/'screen-v1') in s['argv']
    processes=[p for d in Path('/proc').iterdir() if d.name.isdigit() for p in [proc(int(d.name))] if p]
    runners=[p for p in processes if p['ppid']==super_pid and any(a.endswith('/tools/run_four_batch_forcing_incremental_manifest.py') for a in p['argv'])]
    assert len(runners)==1
    runner=runners[0];group=[p for p in processes if p['pgid']==runner['pid'] and p['state']!='Z']
    assert len(group)==len(launch['cpus'])+1
    assert all(p['argv']==runner['argv'] and p['cwd']=='/home/amax' for p in group)
    assert runner['pgid']==runner['pid'] and str(source/'prepared/job.json.gz') in runner['argv']
    source_manifest_sha=c['argv'][c['argv'].index('--builder-manifest-sha256')+1]
    assert digest(builder/'source-manifest.json')==source_manifest_sha
    assert all(digest(builder/p)==sha for p,sha in read(builder/'source-manifest.json').items())
    assert digest(source/'prepared/job.json.gz')==launch['job_sha256']
    return {'stream':stream,'controller':c,'supervisor':s,'runner':runner,'group':group,
            'builder':str(builder),'source':str(source),'run':str(run),'launch':launch,
            'continuation_event':continuation,'old_events_sha256':digest(oldroot/'events.jsonl'),
            'candidate_cores':cores,'rank_flag':rankflag,'rank_value':rankvalue}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    assert Path.cwd()==BASE and os.getuid()==1000
    assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==BOOT
    assert datetime.now(UTC)<datetime.fromisoformat('2026-09-06T21:50:00+00:00')
    os.setpriority(os.PRIO_PROCESS,0,19);os.sched_setaffinity(0,{0})
    resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
    plans=[inventory(row) for row in ROWS]
    assert digest(GUARDIAN_PATH)==GUARDIAN_SHA
    spec=importlib.util.spec_from_file_location('four_cwd_guardian',GUARDIAN_PATH)
    guardian_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(guardian_module)
    state=BASE/'connectplay-four-cwd-migration-v1'
    assert not state.exists()
    for p in plans:
        stream=p['stream']
        for name in [f'connectplay-four-cwd-{stream}-20260906-v1',f'connectplay-four-cwd-{stream}-20260906-v1-run',f'connectplay-four-batch-incremental-autocontroller-v5-xzq-20260906-{stream}']:
            assert not (BASE/name).exists()
    if not args.apply:
        print(json.dumps({'verified_plan':True,'plans':plans,'new_window_soft':SOFT,'new_window_hard':HARD,'final':FINAL}));return
    state.mkdir();write(state/'preflight.json',{'utc':datetime.now(UTC).isoformat(),'plans':plans,'migration_source_sha256':digest(Path(__file__))})
    completed=[]
    for plan in plans:
        stream=plan['stream'];work=state/stream;work.mkdir()
        assert next(int(x.split()[1])*1024 for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:'))>=128*1024**3
        disk=os.statvfs(BASE);assert disk.f_bavail*disk.f_frsize>=101*1024**3
        exact_signal(plan['controller'],signal.SIGTERM)
        # Freeze only exact registered identities; never signal an inherited group.
        assert all(matches(p) for p in plan['group'])
        exact_signal(plan['runner'],signal.SIGSTOP)
        census=[p for d in Path('/proc').iterdir() if d.name.isdigit() for p in [proc(int(d.name))] if p and p['pgid']==plan['runner']['pid'] and p['state']!='Z']
        key=lambda p:(p['pid'],p['ticks'],tuple(p['argv']))
        assert sorted(map(key,census))==sorted(map(key,plan['group']))
        for p in plan['group']:
            if p['pid']!=plan['runner']['pid']:exact_signal(p,signal.SIGSTOP)
        for p in plan['group']:
            exact_signal(p,signal.SIGTERM)
            exact_signal(p,signal.SIGCONT)
        deadline=time.monotonic()+30
        while time.monotonic()<deadline and any(matches(p) for p in plan['group']):time.sleep(.2)
        for p in plan['group']:
            if matches(p):exact_signal(p,signal.SIGKILL)
        deadline=time.monotonic()+15
        while time.monotonic()<deadline and matches(plan['supervisor']):time.sleep(.2)
        assert not any(matches(p) for p in [*plan['group'],plan['supervisor'],plan['controller']])
        write(work/'retired-processes.json',{'reason':'cwd_authorization_repair','controller':plan['controller'],'group':plan['group'],'supervisor':plan['supervisor'],'all_registered_processes_exited':True,'inflight_case_state_preserved':False,'completed_evidence_preserved':True})
        builder=Path(plan['builder']);source=Path(plan['source']);run=Path(plan['run'])
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',PYTHONPATH=os.pathsep.join([str(builder/'src'),str(builder/'vendor'),str(builder)]))
        commands=[]
        def checked(command):
            result=subprocess.run(command,cwd=BASE,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,check=True,timeout=240)
            commands.append({'command':command,'stdout':result.stdout[-4000:]});return result.stdout
        snapshot=work/'checkpoint'
        checked([PYTHON,str(builder/'tools/snapshot_four_batch_incremental_partial.py'),str(source/'prepared/job.json.gz'),str(run/'screen-v1'),str(snapshot),'--job-sha256',plan['launch']['job_sha256']])
        summary=read(snapshot/'summary.json');newjob=work/'remaining-job.json.gz'
        checked([PYTHON,str(builder/'tools/prepare_four_batch_forcing_incremental_resume.py'),str(source/'prepared/job.json.gz'),str(snapshot/'summary.json'),str(newjob),'--parent-sha256',plan['launch']['job_sha256'],'--snapshot-sha256',digest(snapshot/'summary.json'),'--four-rank-order','ascending',plan['rank_flag'],plan['rank_value']])
        newsource=BASE/f'connectplay-four-cwd-{stream}-20260906-v1';newrun=Path(str(newsource)+'-run');deployment=work/'deployment'
        checked([PYTHON,str(builder/'tools/freeze_four_batch_forcing_incremental_screen.py'),str(newjob),str(deployment),'--remote-source',str(newsource),'--remote-run',str(newrun),'--candidate-physical-cores',plan['candidate_cores'],'--soft-stop-utc',SOFT,'--hard-stop-utc',HARD,'--boot-id',BOOT])
        dep=read(deployment/'deployment.json');newsource.mkdir()
        checked(['tar','-xzf',str(deployment/'source.tar.gz'),'--strip-components=1','-C',str(newsource)])
        checked([PYTHON,str(newsource/'tools/launch_four_batch_forcing_incremental_guarded_v2.py'),'--source-manifest-sha256',dep['source_manifest_sha256']])
        launch=read(newrun/'launch.json');assert proc(launch['pid'])['cwd']==str(BASE)
        NEW_ROOTS.append(proc(launch['pid']))
        cr=BASE/f'connectplay-four-batch-incremental-autocontroller-v5-xzq-20260906-{stream}'
        cmd=[PYTHON,str(newsource/'tools/run_four_batch_forcing_incremental_hourly_controller_v2.py'),'--stream',stream,'--controller-root',str(cr),'--initial-source',str(newsource),'--initial-run',str(newrun),'--initial-job-sha256',digest(newjob),'--builder-manifest-sha256',dep['source_manifest_sha256'],'--candidate-physical-cores',plan['candidate_cores'],plan['rank_flag'],plan['rank_value'],'--four-rank-order','ascending','--initial-hard-stop-utc',HARD,'--final-hard-stop-utc',FINAL]
        with (work/'controller.stdout').open('xb') as stdout,(work/'controller.stderr').open('xb') as stderr:
            controller=subprocess.Popen(cmd,cwd=BASE,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True)
        NEW_ROOTS.append(proc(controller.pid))
        deadline=time.monotonic()+20;started=None
        while time.monotonic()<deadline and controller.poll() is None:
            try:
                events=[json.loads(x) for x in (cr/'events.jsonl').read_text().splitlines()]
                if events:
                    started=events[0]
                    if started.get('event')=='controller_started' and started.get('pid')==controller.pid:break
            except (OSError,json.JSONDecodeError):pass
            time.sleep(.2)
        assert controller.poll() is None and proc(controller.pid)['cwd']==str(BASE)
        assert started and started['event']=='controller_started' and started['pid']==controller.pid
        assert started['initial_job_sha256']==launch['job_sha256'] and started['builder']==str(newsource)
        assert proc(launch['pid'])['ticks']==launch['pid_start_ticks']
        assert proc(launch['pid'])['cwd']==str(BASE)
        census=[p for d in Path('/proc').iterdir() if d.name.isdigit() for p in [proc(int(d.name))] if p]
        runners=[p for p in census if p['ppid']==launch['pid'] and any(a.endswith('/tools/run_four_batch_forcing_incremental_manifest.py') for a in p['argv'])]
        assert len(runners)==1
        newgroup=[p for p in census if p['pgid']==runners[0]['pid'] and p['state']!='Z']
        assert len(newgroup)==len(launch['cpus'])+1
        assert all(p['cwd']==str(BASE) and p['argv']==runners[0]['argv'] for p in newgroup)
        # Independent deadline guardian must publish ready before migration completes.
        guarded_pids=[launch['pid'],controller.pid,*[p['pid'] for p in newgroup]]
        guardian_config={'schema':'connectplay-four-cwd-migration-guardian-config-v1',
            'authorized_host':'amax77','boot_id':BOOT,'base_cwd':str(BASE),
            'output':str(work/'guardian'),'authorized_source_roots':[str(newsource),str(cr)],
            'registered_roots':[guardian_module.canonical_identity(guardian_module.process_identity(pid)) for pid in guarded_pids],
            'memory_floor_bytes':128*1024**3,'disk_floor_bytes':100*1024**3,
            'nice':19,'no_delete_operations':True,
            'term_cutoff_utc':'2026-09-06T22:07:50Z','final_kill_utc':'2026-09-06T22:07:59.500000Z'}
        guard_config_path=work/'guardian-config.json';write(guard_config_path,guardian_config)
        guard_config_sha=digest(guard_config_path)
        checked([PYTHON,str(GUARDIAN_PATH),str(guard_config_path),guard_config_sha])
        ready_path=work/'guardian/ready.json';deadline=time.monotonic()+20;ready=None
        while time.monotonic()<deadline:
            try:
                ready=read(ready_path)
                if ready.get('config_sha256')==guard_config_sha:break
            except (OSError,json.JSONDecodeError):pass
            time.sleep(.2)
        assert ready and ready['config_sha256']==guard_config_sha and ready['ppid_is_1']
        assert ready['registered_authorization_roots']==guardian_config['registered_roots']
        assert ready['authorized_source_roots']==guardian_config['authorized_source_roots']
        guard=proc(ready['guardian']['pid'])
        assert guard and guard['ticks']==ready['guardian']['start_ticks'] and guard['ppid']==1 and guard['cwd']==str(BASE)
        result={'stream':stream,'completed_cases_preserved':summary['completed'],'unfinished_cases_rescheduled':summary['failed'],'checkpoint_sha256':digest(snapshot/'summary.json'),'new_launch':launch,'new_controller':proc(controller.pid),'new_controller_root':str(cr),'new_source':str(newsource),'new_run':str(newrun),'source_manifest_sha256':dep['source_manifest_sha256'],'commands':commands,'compute_soft_stop_utc':SOFT,'compute_hard_stop_utc':HARD,'finalization_hard_stop_utc':FINAL}
        result.update(guardian_config_sha256=guard_config_sha,guardian_ready_sha256=digest(ready_path),guardian=ready['guardian'],guardian_source_sha256=GUARDIAN_SHA)
        write(work/'migration.json',result);completed.append(result)
    write(state/'migration-complete.json',{'verified':True,'recorded_utc':datetime.now(UTC).isoformat(),'streams':completed,'all_new_cwds':str(BASE),'boundary':'Completed case evidence retained; interrupted in-flight cases rerun in a fresh immutable window. All mathematical results retain their original structural scope.'})
    print(json.dumps({'migration_complete':True,'state':str(state),'streams':[p['stream'] for p in completed]}))


if __name__=='__main__':
    try:
        main()
    except BaseException:
        # If post-launch readiness fails, retire only newly started, exact owned
        # identities and their currently observable descendants. Preserve files.
        owned={p['pid']:p for p in NEW_ROOTS if p is not None and matches(p)}
        for _ in range(4):
            snapshot=[p for d in Path('/proc').iterdir() if d.name.isdigit() for p in [proc(int(d.name))] if p]
            added=0
            for p in snapshot:
                if p['ppid'] in owned and p['pid'] not in owned and p['cwd']==str(BASE):
                    owned[p['pid']]=p;added+=1
            if not added:break
        for p in owned.values():
            if matches(p):exact_signal(p,signal.SIGSTOP)
        for p in owned.values():
            if matches(p):exact_signal(p,signal.SIGTERM)
            if matches(p):exact_signal(p,signal.SIGCONT)
        deadline=time.monotonic()+2
        while time.monotonic()<deadline and any(matches(p) for p in owned.values()):time.sleep(.1)
        for p in owned.values():
            if matches(p):exact_signal(p,signal.SIGKILL)
        raise
