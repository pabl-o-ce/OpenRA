"""Retain selected local Gatewatch captures and checks; never copies support profiles.

Every input is checked before the new output directory is created. Besides the
run directory, it reads .work/gatewatch-yaml.log and .work/gatewatch-sprites.log
(hand-saved outputs of `OpenRA.Utility.dll pvphit --check-yaml` and
`--check-missing-sprites`) and .work/gatewatch-regression-systems-lab.log.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import shutil
import subprocess

MOD=Path(__file__).resolve().parents[1]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def require(*paths):
    """Fail before creating output: a partial evidence directory blocks reruns."""
    missing=[str(p) for p in paths if not Path(p).is_file()]
    if missing:raise ValueError('Missing collector inputs: '+', '.join(missing))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    parser.add_argument('--output',type=Path,default=MOD/'docs/validation/gatewatch',
                        help='New evidence directory; existing evidence is never replaced')
    args=parser.parse_args()
    run=args.run.resolve()
    checks=json.loads((run/'checks.json').read_text())
    log=(run/'game.log').read_text()
    if not checks.get('complete') or 'GATEWATCH PASSED: suite complete' not in log or 'GATEWATCH FAILED:' in log:
        raise ValueError('Only a successful run may supply final captures')
    out=args.output.resolve()
    timing={r['name']:r['wall_seconds'] for r in checks['captures']}
    fixture=run/'support/maps/pvphit/{DEV_VERSION}/foundry-gatewatch-lab'
    systems=MOD/'.work/gatewatch-regression-systems-lab.log'
    require(run/'review.mkv',*(run/(name+'.png') for name in timing),
            *(fixture/name for name in ('map.yaml','map.bin','gatewatch.lua')),
            MOD/'.work/gatewatch-yaml.log',MOD/'.work/gatewatch-sprites.log',systems)
    system_lines=[l for l in systems.read_text().splitlines() if 'FURNACE CHECK' in l or 'Power:' in l]
    if not any('systems suite complete' in l for l in system_lines):
        raise ValueError('Systems regression lab did not complete')
    if checks.get('controls'):
        required=('repair UI spends credits','repair cancellation stops healing and charges',
                  'resumed paid repair reaches full health','manual power-off prevents firing',
                  'manual power-on restores consumption and firing')
        if not all('GATEWATCH PASSED: '+message in log for message in required):
            raise ValueError('Control checks are incomplete')
    out.mkdir(parents=True,exist_ok=False)
    for name in timing:
        shutil.copy2(run/(name+'.png'),out/(name+'.png'))
    lines=[l for l in log.splitlines() if 'GATEWATCH' in l]
    (out/'gatewatch-checks.log').write_text('\n'.join(lines)+'\n')
    clips=[('construction',timing['construction']-1.5,3.2),
           ('intact-firing',timing['intact-firing']-4,4),
           ('damaged-firing',timing['damaged-firing']-4,4)]
    if checks.get('controls'):
        clips += [(name,timing[name]-4,4) for name in ('repair-active','manual-power-off','manual-power-on')]
    for name,seconds,duration in clips:
        # Crop native game pixels without scaling. The window, display and camera
        # framing are fixed by check_gatewatch.py; these are not render previews.
        subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',str(max(0,seconds)),
                        '-i',str(run/'review.mkv'),'-t',str(duration),
                        '-vf','fps=15,crop=310:210:520:380,split[a][b];[a]palettegen[p];[b][p]paletteuse',
                        '-loop','0',str(out/(name+'.gif'))],check=True)
    prior=[]
    for tag in ('local','placement','target-order'):
        path=MOD/'.work'/('gatewatch-'+tag)/'game.log'
        if path.exists():
            excerpt=[line for line in path.read_text().splitlines() if 'GATEWATCH' in line]
            (out/('failed-'+tag+'.log')).write_text('\n'.join(excerpt)+'\n')
            prior.append({'tag':tag,'raw_log_sha256':sha(path)})
    for name,source in [('yaml.log','gatewatch-yaml.log'),('sprites.log','gatewatch-sprites.log')]:
        shutil.copy2(MOD/'.work'/source,out/name)
    (out/'systems-checks.log').write_text('\n'.join(system_lines)+'\n')
    runtime=MOD/'art/emplacements/gatewatch-runtime'
    snapshot=out/'fixture';snapshot.mkdir()
    for name in ('map.yaml','map.bin','gatewatch.lua'):
        shutil.copy2(fixture/name,snapshot/name)
    for name in ('check_gatewatch.py','gatewatch_lab.lua'):
        shutil.copy2(MOD/'tools'/name,out/name)
    manifest={
        'recorded_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'base_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True,cwd=MOD).strip(),
        'local_run':str(run.relative_to(MOD)), 'run_checks':checks,
        'raw_log_sha256':sha(run/'game.log'),'recording_sha256':sha(run/'review.mkv'),
        'failed_runs_retained':prior,
        'source_sha256':sha(MOD/'art/source/emplacements/gatewatch-sentry-animated.blend'),
        'export_manifest_sha256':sha(runtime/'export-manifest.json'),
        'source_reproduction_sha256':sha(runtime/'reproduction-check.json'),
        'runtime_definition_hashes':{str(p.relative_to(MOD)):sha(p) for p in
            (MOD/'rules/emplacement.yaml',MOD/'weapons/emplacement.yaml',MOD/'sequences/emplacement.yaml')},
        'harness_hashes':{str(p.relative_to(MOD)):sha(p) for p in
            (MOD/'tools/check_gatewatch.py',MOD/'tools/gatewatch_lab.lua')},
        'fixture_hashes':{str(p.relative_to(out)):sha(p) for p in sorted(snapshot.iterdir())},
        'captures':{p.name:sha(p) for p in sorted(out.iterdir()) if p.suffix in ('.png','.gif','.log')},
        'limits':['Linux Xvfb/llvmpipe with null audio; no listening or hardware acceptance',
                  'No multiplayer/replay or human balance run',
                  ('Damage was seeded through Lua; repair and power orders used real UI input'
                   if checks.get('controls') else
                   'Repair state was restored through Lua; paid repair-button input was not tested'),
                  'Air exclusion uses a private AirborneActor-category target',
                  'Step 7 environment failure and unapplied fixture patch unchanged']}
    (out/'checks.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(out)


if __name__=='__main__':main()
