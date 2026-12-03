"""Retain a completed native battlefield presentation tour without altering its captures.

Every input is checked before the new output directory is created. Inputs from
the run directory: checks.json, game.log, review.mkv, replay-metadata.txt, the
eleven capture PNGs and the support map fixture. yaml.log is hand-made, not
written by review_battlefield.py: save the output of
`OpenRA.Utility.dll pvphit --check-yaml` as <run>/yaml.log before collecting.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from review_battlefield import MOD, ROOT, MAP
from pack_slag import sha

def require(*paths):
    """Fail before creating output: a partial evidence directory blocks reruns."""
    missing=[str(p) for p in paths if not Path(p).is_file()]
    if missing:raise ValueError('Missing collector inputs: '+', '.join(missing))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=MOD/'docs/validation/battlefield-art')
    args = parser.parse_args()
    run, output = args.run.resolve(), args.output.resolve()
    checks = json.loads((run/'checks.json').read_text())
    log = (run/'game.log').read_text()
    if not checks['complete'] or len(checks['captures']) != 11 or 'BATTLEFIELD PASSED: review tour complete' not in log:
        raise ValueError('Incomplete review tour')
    if any(s in log for s in ('FAILED:', 'Fatal Lua Error', 'Exception of type')):
        raise ValueError('Review tour failed')
    baseline = json.loads(args.baseline.read_text())
    changed = [name for name,digest in baseline.items() if not (MOD/name).is_file() or sha(MOD/name) != digest]
    if changed:
        raise ValueError('Preexisting file changed: '+str(changed))
    fixture = run/'support/maps/pvphit/{DEV_VERSION}'/MAP
    if (fixture/'map.bin').read_bytes() != (MOD/'maps/pressure-station-nine/map.bin').read_bytes():
        raise ValueError('Original battlefield terrain/resources changed')
    original_actors = (MOD/'maps/pressure-station-nine/map.yaml').read_text().split('Actors:')[1].split('\nRules:')[0]
    if original_actors not in (fixture/'map.yaml').read_text():
        raise ValueError('Original battlefield actor block changed')
    require(run/'review.mkv', run/'replay-metadata.txt', run/'yaml.log', fixture/'map.yaml',
            *(run/(c['name']+'.png') for c in checks['captures']))
    output.mkdir(parents=True, exist_ok=False)
    for capture in checks['captures']:
        name = capture['name']+'.png'
        shutil.copy2(run/name, output/name)
    shutil.copytree(fixture, output/'fixture')
    shutil.copy2(run/'replay-metadata.txt', output/'replay-metadata.txt')
    shutil.copy2(run/'yaml.log', output/'yaml.log')
    (output/'tour.log').write_text('\n'.join(line for line in log.splitlines() if 'BATTLEFIELD' in line)+'\n')
    # These crops retain native pixel scale. Labels occupy added margins only.
    panels = []
    for name, crop, label in (
        ('west-base-intact','480x430+410+290','West base / intact / native'),
        ('east-base-intact','480x430+355+290','East base / intact / native'),
        ('north-station-captured','480x430+410+330','North station and contested slag / native'),
        ('west-base-damaged','480x430+410+290','West base / staged damage / native')):
        panel = output/(name+'-crop.png')
        subprocess.run(['magick',str(output/(name+'.png')),'-crop',crop,'+repage',
            '-background','#252c2d','-gravity','north','-splice','0x28',
            '-font',str(MOD.parent/'common/FreeSans.ttf'),'-fill','#e1dfd1','-pointsize','16',
            '-annotate','+0+5',label,str(panel)],check=True)
        panels.append(panel)
    subprocess.run(['magick','montage',*map(str,panels),'-tile','2x2','-geometry','+8+8',
                    '-background','#252c2d',str(output/'native-overview.png')],check=True)
    times = {c['name']:c['wall_seconds'] for c in checks['captures']}
    subprocess.run(['ffmpeg','-n','-loglevel','error','-ss',str(times['central-moving']-2.5),
        '-i',str(run/'review.mkv'),'-t','7','-vf',
        'fps=15,crop=760:420:280:300,split[a][b];[a]palettegen[p];[b][p]paletteuse',
        '-loop','0',str(output/'central-movement.gif')],check=True)
    report = {'base_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
              'run':str(run.relative_to(MOD)), 'run_checks':checks,
              'raw_log_sha256':sha(run/'game.log'), 'recording_sha256':sha(run/'review.mkv'),
              'preservation':{'baseline_sha256':sha(args.baseline),'preexisting_files':len(baseline),
                              'unchanged_files':len(baseline),'changed_preexisting_files':[]},
              'manifest_sha256':sha(MOD/'mod.yaml'),
              'sequences':{p.name:sha(p) for p in sorted((MOD/'sequences').glob('*.yaml'))},
              'tools':{n:sha(MOD/'tools'/n) for n in ('review_battlefield.py','battlefield_review.lua','collect_battlefield_review.py','check_slag.py')},
              'evidence':{str(p.relative_to(output)):sha(p) for p in sorted(output.rglob('*')) if p.is_file()},
              'limits':['Linux Xvfb software rendering, native zoom and UI scale 1, null audio',
                        'Private map: review players, preplaced roster, camera/capture/movement/health staging, no fog or victory',
                        'Not a human match, combat stress test, final listening or hardware/accessibility acceptance',
                        'Not the Step 7 environment lab; its original failure and unapplied correction are untouched']}
    (output/'checks.json').write_text(json.dumps(report,indent=2)+'\n')
    print(f'Retained eleven native captures; all {len(baseline)} preexisting files unchanged: {output}')


if __name__ == '__main__':
    main()
