"""Build a fresh rational-pricing runtime overlay; this command does not launch jobs."""

import argparse
import hashlib
import io
import json
import tarfile
from datetime import UTC, datetime
from pathlib import Path

from tools.prepare_anchored_coverage import read_bound

BASE = '/home/amax/xzq/connectplay-local-capacity96-v1-20260906'
BASE_SHA = 'e1c2a08a26a854c3327c6fbfeb25a085d450c7c048b5764580a80ee75e5a41c1'
PYTHON = '/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12'
MODEL_SHA = '354d8a5efe93eaf8dee3d203399e0b1f2464312a6ad6480201a3ac2ff50beae5'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--prepared', type=Path, required=True)
    parser.add_argument('--prepared-sha256', required=True)
    parser.add_argument('--selection-audit', type=Path, required=True)
    parser.add_argument('--extended-source-directory', type=Path, required=True)
    parser.add_argument('--remote-root', required=True)
    parser.add_argument('--cpu-candidates', type=int, nargs='+', required=True)
    parser.add_argument('--max-seconds', type=int, default=2400)
    parser.add_argument('--search-seconds', type=int, choices=(300, 600, 900, 1200), default=1200)
    parser.add_argument('--deadline-utc', default='2026-09-06T00:30:00+00:00')
    args = parser.parse_args()
    remote = Path(args.remote_root)
    if (args.output.exists() or not remote.is_relative_to('/home/amax/xzq')
            or len(set(args.cpu_candidates)) < 2):
        parser.error('fresh local output, xzq remote root, and >=2 CPU candidates are required')
    deadline = datetime.fromisoformat(args.deadline_utc)
    if (deadline.tzinfo is None or deadline > datetime(2026, 9, 6, 0, 55, tzinfo=UTC)
            or not args.search_seconds + 900 <= args.max_seconds <= 2400):
        parser.error('whole budget must retain600 final+300 preload and end by08:55Beijing')
    matrix, _ = read_bound(args.prepared / 'matrix.json', args.prepared_sha256)
    weights_ref = matrix['files']['periodic_weights']
    bound, bound_sha = read_bound(args.prepared / weights_ref['path'], weights_ref['sha256'])
    if (len(matrix['cases']) != 2
            or not bound['extended_proof_binding']['exact_verification']['verified']):
        raise ValueError('two kinds and checked extended source are required')
    selection, _ = read_bound(args.selection_audit)
    if selection['bound_sha256'] != bound_sha:
        raise ValueError('selection audit belongs to another weight identity')
    files = {}
    for path in args.prepared.iterdir():
        if path.is_file():
            files['prepared/' + path.name] = path.read_bytes()
    files['evidence/initial-selection.json'] = args.selection_audit.read_bytes()
    for source, sha in bound['extended_proof_binding']['input_files'].items():
        path = args.extended_source_directory / Path(source).name
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError('extended source bytes differ from the exact wrapper')
        files['evidence/extended/' + path.name] = raw
    for name in ('src/connectplay/rational_weighted_capacity.py',
                 'tools/search_rational_weighted_capacity.py',
                 'tools/verify_rational_weighted_capacity.py',
                 'tools/prepare_rational_weighted_round.py',
                 'tools/run_rational_weighted_round.py',
                 'tools/freeze_rational_weighted_round.py'):
        files[name] = Path(name).read_bytes()
    if (hashlib.sha256(files['src/connectplay/rational_weighted_capacity.py']).hexdigest()
            != MODEL_SHA):
        raise ValueError('rational model differs from the reviewed source')
    copies, refs = {}, {}
    for role, source, size, sha in (
        ('predecessor', 'result/result.json.gz', 7663506,
         'f4d3a7a5634b9b4e6877e43d49c52f5e6771d34441eb25a62600e6fc8df51d2a'),
        ('predecessor_replay', 'result/verification.json', 879,
         '40a0ea8530a97f3af75ef25abdfba0a3afc0c3b10f6fa30b39c4767981a0e4d1'),
    ):
        name = 'inputs/' + role + ('.json.gz' if source.endswith('.gz') else '.json')
        copies[name] = {'source': BASE + '/' + source, 'bytes': size, 'sha256': sha}
        refs[role] = {'path': str(remote / name), 'sha256': sha,
                      'original_path': BASE + '/' + source}
    refs['matrix'] = {'path': str(remote / 'prepared/matrix.json'),
                      'sha256': args.prepared_sha256}
    binding = {'schema': 'connectplay-rational-weighted-round-inputs-v1', 'files': refs,
        'search_seconds': args.search_seconds, 'verification_seconds': 600,
        'predecessor_runtime_sha256': BASE_SHA, 'bound_sha256': bound_sha,
        'output_directory': 'rational-weighted-output',
        'scope': 'New exact rational weights and complete actual-intersection candidate domain; '
                 'only ordinary independently replayed initial defenses and full replayed attacks; '
                 'no raw-capacity floor. The input extended bound covers its explicit literal '
                 'source families and all block-local static pairings; '
                 'no claim of dynamic closure.'}
    files['input-binding.json'] = json.dumps(binding, separators=(',', ':')).encode()
    binding_sha = hashlib.sha256(files['input-binding.json']).hexdigest()
    launch = {'root': str(remote), 'name': remote.name, 'max_seconds': args.max_seconds,
        'cpu_count': 2, 'virtual_memory_gib': 32,
        'command': [PYTHON, '-m', 'tools.run_rational_weighted_round',
                    str(remote / 'input-binding.json'), '--binding-sha256', binding_sha,
                    '--native', str(remote / 'native/local_game_residual')],
        'environment': {'PYTHONPATH': str(remote / 'src') + ':' + str(remote / 'vendor')},
        'cpu_candidate_affinity': sorted(set(args.cpu_candidates)),
        'cpu_candidate_affinity_enforced_by': 'bootstrap before supervisor exec',
        'additional_absolute_deadline_utc': deadline.isoformat(),
        'deadline_enforcement': 'bootstrap checks full max_seconds ends by the explicit cutoff',
        'scope': binding['scope']}
    files['launch-config.json'] = (json.dumps(launch, indent=2) + '\n').encode()
    manifest = {'schema': 'connectplay-rational-weighted-overlay-v1', 'root': str(remote),
        'base_root': BASE, 'base_manifest_sha256': BASE_SHA, 'remote_copies': copies,
        'files': {name: {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
                  for name, raw in sorted(files.items())}}
    files['overlay-manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    args.output.mkdir(parents=True)
    with tarfile.open(args.output / 'overlay.tar.gz', 'x:gz', compresslevel=3) as tar:
        for name, raw in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(raw), 0o644, 0
            tar.addfile(info, io.BytesIO(raw))
    for name, raw in files.items():
        path = args.output / 'source' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
    archive = args.output / 'overlay.tar.gz'
    summary = {'archive_bytes': archive.stat().st_size,
        'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
        'binding_sha256': binding_sha, 'matrix_sha256': args.prepared_sha256,
        'bound_sha256': bound_sha, 'files': len(files), 'remote_copies': len(copies),
        'thresholds': [row['threshold'] for row in matrix['cases']],
        'max_seconds': args.max_seconds,
        'search_seconds': args.search_seconds, 'verification_seconds': 600,
        'absolute_deadline_utc': deadline.isoformat(),
        'cpu_candidate_affinity': launch['cpu_candidate_affinity']}
    with (args.output / 'payload-summary.json').open('x') as stream:
        json.dump(summary, stream, indent=2)
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
