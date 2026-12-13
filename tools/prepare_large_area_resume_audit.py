"""Read a stopped server queue without creating files there; freeze its recovery ledger locally."""

import argparse
import gzip
import hashlib
import json
import shlex
import subprocess
from collections import Counter
from pathlib import Path

REMOTE_PROBE = r'''
from pathlib import Path
import datetime,gzip,hashlib,json,os,sys
os.nice(19)
root=Path.cwd()
guard=Path('/home/amax/xzq/connectplay-guard-v1-20260905')
small={}
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()
def keep(path,name):
    if path.exists():
        if path.stat().st_size>512000:
            raise ValueError('small-file audit refused a large file: '+str(path))
        raw=path.read_bytes()
        small[name]={'sha256':hashlib.sha256(raw).hexdigest(),'text':raw.decode()}
for name in ['results/batch.json','results/matrix.json','runtime-source.json','pid','run.log']:
    keep(root/name,name)
for name in ['cpu-queue.json','launch.json','guard-run.log']:
    keep(guard/name,'guard/'+name)
batch=json.loads((root/'results/batch.json').read_text())
matrix=json.loads((root/'results/matrix.json').read_text())
frontier_path=root/'certificates/defense-large-area-v1/frontier.json'
frontier=json.loads(frontier_path.read_text())
assert digest(frontier_path)==matrix['frontier_sha256']
completed={row['index']:row for row in batch['results']}
rows=[]
for index,case in enumerate(frontier['cases']):
    directory=root/'results'/f'case-{index:03d}'
    entries={p.name:{'bytes':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns}
             for p in directory.iterdir() if p.is_file()} if directory.exists() else {}
    row={'index':index,'name':case['name'],'area':case['area'],'tiling':case['tiling'],
         'parent':case['parent'],'files':entries,'directory':str(directory)}
    for name in ['summary.json','verification.json']:
        keep(directory/name,f'results/case-{index:03d}/'+name)
    keep(root/'results'/f'case-{index:03d}.log',f'results/case-{index:03d}.log')
    if (directory/'config.json').exists():
        config=json.loads((directory/'config.json').read_text())
        row['configuration_sha256']=digest(directory/'config.json')
        row['configuration']={k:v for k,v in config.items()
                              if k not in ('baseline_certificates','baseline_coverage')}
        row['initial_coverage']={k:config['baseline_coverage'][k] for k in ('covered','total')}
    if index in completed:
        summary=json.loads((directory/'summary.json').read_text())
        verification=json.loads((directory/'verification.json').read_text())
        assert verification['verified'] is True
        assert summary['sha256']==verification['result_sha256']==completed[index]['sha256']
        assert summary['parent_sha256']==matrix['frontier_sha256']
        row.update(status='verified_complete',summary=summary,verification=verification)
        row['reusable_source']={'path':str(directory/'result.json.gz'),
                                'sha256':summary['sha256'],
                                'sha256_basis':'matching_prior_summary_verification_and_batch',
                                'fresh_proof_replay_performed':False}
    elif 'result.json.gz' in entries:
        row['status']=('verify_saved_result_after_memory_error' if index==22
                       else 'verify_saved_result')
        row['reusable_source']={'path':str(directory/'result.json.gz'),
                                'sha256':digest(directory/'result.json.gz'),
                                'sha256_basis':'fresh_streaming_file_hash',
                                'fresh_proof_replay_performed':False}
    elif 'checkpoint.json.gz' in entries:
        row['status']='resume_unverified_checkpoint'
        row['reusable_source']={'path':str(directory/'checkpoint.json.gz'),
                                'sha256':digest(directory/'checkpoint.json.gz'),
                                'sha256_basis':'fresh_streaming_file_hash',
                                'fresh_proof_replay_performed':False}
    elif entries:
        row['status']='started_without_saved_search'
    else:
        row['status']='not_started'
    if 'reusable_source' in row:
        row['reusable_source']['bytes']=Path(row['reusable_source']['path']).stat().st_size
    rows.append(row)
events_path=guard/'events.jsonl'
events=[json.loads(line) for line in events_path.read_text().splitlines()]
stops=[row for row in events if row['event']=='stop_requested']
stop_time=stops[-1]['time_utc'] if stops else ''
terminal=[row for row in events if row['time_utc']>=stop_time]
active=[]
for path in Path('/proc').iterdir():
    if not path.name.isdigit():continue
    try:
        stat=(path/'stat').read_text(); values=stat[stat.rfind(')')+2:].split()
        if int(values[3])==1778269 and values[0]!='Z':
            active.append({'pid':int(path.name),'state':values[0],'session':int(values[3])})
    except (OSError,ValueError):pass
record={'schema':'connectplay-large-area-recovery-audit-v1',
        'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'remote_root':str(root),'matrix':matrix,'batch_completed':batch['completed'],
        'batch_failures':batch['failures'],'rows':rows,'small_files':small,
        'guard':{'events_sha256':digest(events_path),'terminal_events':terminal,
                 'active_queue_session_processes':active,
                 'queue_exit_json_exists':(root/'exit.json').exists(),
                 'guard_exit_json_exists':(guard/'exit.json').exists()}}
sys.stdout.buffer.write(gzip.compress(json.dumps(record,separators=(',',':')).encode(),mtime=0))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output directory must be new")
    args.output.mkdir(parents=True)
    root = "/home/amax/xzq/connectplay-large-area-v1-20260905"
    python = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
    command = "cd " + shlex.quote(root) + " && env PYTHONDONTWRITEBYTECODE=1 " + python
    command += " -c " + shlex.quote(REMOTE_PROBE)
    archive = args.output / "remote-audit.json.gz"
    with archive.open("xb") as stream:
        subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
                        "-o", "LogLevel=ERROR", "amax78", command],
                       stdout=stream, check=True, timeout=120)
    record = json.loads(gzip.decompress(archive.read_bytes()))
    for relative, entry in record["small_files"].items():
        data = entry["text"].encode()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("downloaded small-file digest mismatch")
        path = args.output / "downloaded" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    inventory = {key: value for key, value in record.items() if key != "small_files"}
    with (args.output / "inventory.json").open("x") as stream:
        json.dump(inventory, stream, indent=2)
        stream.write("\n")
    categories = {}
    for row in record["rows"]:
        categories.setdefault(row["status"], []).append(row["index"])
    sizes = Counter()
    for row in record["rows"]:
        for name, entry in row["files"].items():
            sizes[name] += entry["bytes"]
    plan = {"schema": "connectplay-large-area-continuation-plan-v1",
            "audit_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            "frontier_sha256": record["matrix"]["frontier_sha256"],
            "native_sha256": record["matrix"]["native_sha256"],
            "categories": categories, "size_totals_bytes": dict(sizes),
            "validation_only": [row for row in record["rows"]
                                if row["status"].startswith("verify_saved")],
            "resume_after_validation": [row for row in record["rows"]
                                        if row["status"] == "resume_unverified_checkpoint"],
            "start_fresh": [row for row in record["rows"] if row["status"] == "not_started"],
            "mathematical_exclusions_from_interruptions": [],
            "remote_writes_performed": False, "new_search_started": False}
    with (args.output / "continuation-plan.json").open("x") as stream:
        json.dump(plan, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"audit": str(archive), "sha256": plan["audit_sha256"],
                      "bytes": archive.stat().st_size, "categories": categories,
                      "size_totals_bytes": dict(sizes),
                      "downloaded_small_files": len(record["small_files"]),
                      "active_queue_processes": record["guard"]["active_queue_session_processes"]}))


if __name__ == "__main__":
    main()
