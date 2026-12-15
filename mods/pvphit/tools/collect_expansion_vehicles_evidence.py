"""Retain the captures and checks of a successful Cinder/Lance lab run; never copies support profiles.

Every input is checked before the new output directory is created (pattern:
collect_gatewatch_evidence.py). The yaml/sprites logs come from the run directory, where
check_expansion_vehicles.py saved them before launching the game.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import shutil
import subprocess

MOD = Path(__file__).resolve().parents[1]
RUNTIME = MOD/'art/directorate-expansion-runtime'
CLIPS = ('moving', 'fc.cinder-aim', 'fc.lance-aim', 'fc.lance-firing')


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--output', type=Path, default=MOD/'docs/validation/expansion-vehicles',
                        help='New evidence directory; existing evidence is never replaced')
    args = parser.parse_args()
    run = args.run.resolve()
    checks = json.loads((run/'checks.json').read_text())
    log = (run/'game.log').read_text()
    if not checks.get('complete') or 'EXPVEH PASSED: suite complete' not in log or 'EXPVEH FAILED:' in log:
        raise ValueError('Only a successful run may supply final evidence')
    timing = {r['name']: r['wall_seconds'] for r in checks['captures']}
    fixture = run/'support/maps/pvphit/{DEV_VERSION}/expansion-vehicles-lab'
    inputs = [run/'review.mkv', run/'yaml.log', run/'sprites.log', *(run/(n+'.png') for n in timing),
              *(fixture/n for n in ('map.yaml', 'map.bin', 'expansion-vehicles.lua'))]
    missing = [str(p) for p in inputs if not p.is_file()]
    if missing: raise ValueError('Missing collector inputs: '+', '.join(missing))
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for name in timing:
        shutil.copy2(run/(name+'.png'), out/(name+'.png'))
    (out/'expansion-vehicles-checks.log').write_text('\n'.join(l for l in log.splitlines() if 'EXPVEH' in l)+'\n')
    for name in ('yaml.log', 'sprites.log'):
        shutil.copy2(run/name, out/name)
    for name in CLIPS:
        # Native game pixels around the duel origin; window and camera are fixed by the lab.
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(max(0, timing[name]-3)),
                        '-i', str(run/'review.mkv'), '-t', '3',
                        '-vf', 'fps=15,crop=480:300:400:340,split[a][b];[a]palettegen[p];[b][p]paletteuse',
                        '-loop', '0', str(out/(name+'.gif'))], check=True)
    snapshot = out/'fixture'; snapshot.mkdir()
    for name in ('map.yaml', 'map.bin', 'expansion-vehicles.lua'):
        shutil.copy2(fixture/name, snapshot/name)
    files = lambda *ps: {str(p.relative_to(MOD)): sha(p) for p in ps}
    manifest = {
        'recorded_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'base_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True, cwd=MOD).strip(),
        'local_run': str(run.relative_to(MOD)), 'run_checks': checks,
        'raw_log_sha256': sha(run/'game.log'), 'recording_sha256': sha(run/'review.mkv'),
        'values': 'Owner-accepted provisional table (2026-12-03), scaled from the K-6; playtest tunes it',
        'export_manifests': files(RUNTIME/'cinder/export-manifest.json', RUNTIME/'lance/export-manifest.json'),
        'runtime_definition_hashes': files(MOD/'rules/expansion-vehicles.yaml', MOD/'weapons/expansion-vehicles.yaml',
                                           MOD/'sequences/expansion-vehicles.yaml', MOD/'fluent/furnace.ftl',
                                           MOD/'mod.yaml'),
        'harness_hashes': files(MOD/'tools/check_expansion_vehicles.py', MOD/'tools/expansion_vehicles_lab.lua',
                                Path(__file__).resolve()),
        'fixture_hashes': {str(p.relative_to(out)): sha(p) for p in sorted(snapshot.iterdir())},
        'captures': {p.name: sha(p) for p in sorted(out.iterdir()) if p.suffix in ('.png', '.gif', '.log')},
        'limits': ['Linux Xvfb/llvmpipe with null audio; no listening or hardware acceptance',
                   'No multiplayer/replay or human balance run; values are provisional',
                   'Weapon sounds and the Cinder impact image are placeholders (S3/S4)',
                   'Move animation is shown in captures, not asserted frame by frame',
                   'Lance timing bound: 1 order tick + FireDelay + whole-tick travel from the muzzle offset']}
    (out/'checks.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(out)


if __name__ == '__main__': main()
