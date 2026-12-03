"""Save a completed private station run into a new evidence directory.

Every input is checked before the new output directory is created. Besides the
run directory it reads hand-made inputs: .work/station-regression-systems-lab.log
(systems lab run) and .work/station-integration/ with yaml.log and sprites.log
(saved outputs of `OpenRA.Utility.dll pvphit --check-yaml` / `--check-missing-sprites`)
and FC.FACILITY/FC.SCOUT -before/-after.yaml resolved-rule dumps.
"""
from pathlib import Path
import argparse
import datetime
import json
import shutil
import subprocess
import tempfile
from review_emplacement import sha

MOD=Path(__file__).resolve().parents[1]
ROOT=MOD.parents[1]
INTEGRATION=('yaml.log','sprites.log','FC.FACILITY-before.yaml','FC.FACILITY-after.yaml',
             'FC.SCOUT-before.yaml','FC.SCOUT-after.yaml')


def require(*paths):
    """Fail before creating output: a partial evidence directory blocks reruns."""
    missing=[str(p) for p in paths if not Path(p).is_file()]
    if missing:raise ValueError('Missing collector inputs: '+', '.join(missing))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    parser.add_argument('--output',type=Path,default=MOD/'docs/validation/station')
    args=parser.parse_args()
    run=args.run.resolve();out=args.output.resolve()
    require(run/'checks.json',run/'game.log',MOD/'.work/station-regression-systems-lab.log')
    checks=json.loads((run/'checks.json').read_text());log=(run/'game.log').read_text()
    systems=(MOD/'.work/station-regression-systems-lab.log').read_text()
    if not checks.get('complete') or 'STATION PASSED: suite complete' not in log or 'FAILED:' in log:
        raise ValueError('Station suite did not pass')
    if 'FURNACE CHECK PASSED: systems suite complete' not in systems or 'FAILED:' in systems:
        raise ValueError('Systems regression did not pass')
    source_fixture=run/'support/maps/pvphit/{DEV_VERSION}/foundry-station-lab'
    require(run/'review.mkv',*(run/(item['name']+'.png') for item in checks['captures']),
            *(MOD/'.work/station-integration'/name for name in INTEGRATION),source_fixture/'map.yaml')
    integration=MOD/'.work/station-integration'
    for name in ('FC.FACILITY','FC.SCOUT'):
        if (integration/(name+'-before.yaml')).read_bytes()!=(integration/(name+'-after.yaml')).read_bytes():
            raise ValueError('Runtime rule changed: '+name)
    out.mkdir(parents=True,exist_ok=False)
    times={item['name']:item['wall_seconds'] for item in checks['captures']}
    for name in times:shutil.copy2(run/(name+'.png'),out/(name+'.png'))
    (out/'station-checks.log').write_text('\n'.join(l for l in log.splitlines() if 'STATION' in l)+'\n')
    (out/'systems-checks.log').write_text('\n'.join(l for l in systems.splitlines() if 'FURNACE CHECK' in l or 'Power:' in l)+'\n')
    for name in INTEGRATION:
        shutil.copy2(MOD/'.work/station-integration'/name,out/name)
    for name,event,before,duration in [('capture-transfer','blue-recaptured',7,10),
                                       ('damaged-operation','captured-damaged',0,1.5)]:
        subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',str(max(0,times[event]-before)),
                        '-i',str(run/'review.mkv'),'-t',str(duration),
                        '-vf','fps=15,crop=390:180:450:380,split[a][b];[a]palettegen[p];[b][p]paletteuse',
                        '-loop','0',str(out/(name+'.gif'))],check=True)
    with tempfile.TemporaryDirectory(prefix='station-captures-') as temporary:
        panels=[]
        for name,label in [('red-captured','Neutral station captured by red'),
                           ('blue-recaptured','Same station recaptured by blue'),
                           ('captured-damaged','Blue and red stations / damaged'),
                           ('captured-restored','Blue and red stations / restored')]:
            panel=Path(temporary)/(name+'.png');panels.append(panel)
            subprocess.run(['magick',str(out/(name+'.png')),'-crop','390x180+450+380','+repage',
                            '-background','#252c2d','-gravity','south','-splice','0x28',
                            '-font',str(MOD.parent/'common/FreeSans.ttf'),'-fill','#e1dfd1','-pointsize','14',
                            '-annotate','+0+5',label,str(panel)],check=True)
        subprocess.run(['magick','montage',*map(str,panels),'-background','#252c2d',
                        '-tile','2x2','-geometry','+8+8',str(out/'native-state-review.png')],check=True)
    shutil.copytree(source_fixture,out/'fixture')
    for name in ('check_station.py','station_lab.lua','pack_station.py'):
        shutil.copy2(MOD/'tools'/name,out/name)
    runtime=MOD/'art/stations/pressure-meter-runtime'
    manifest={'recorded_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'base_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
              'run':str(run.relative_to(MOD)),'run_checks':checks,
              'raw_log_sha256':sha(run/'game.log'),'recording_sha256':sha(run/'review.mkv'),
              'source_sha256':sha(MOD/'art/source/stations/pressure-meter.blend'),
              'runtime_manifest_sha256':sha(runtime/'export-manifest.json'),
              'sequences_sha256':sha(MOD/'sequences/station.yaml'),
              'resolved_rules_unchanged':['FC.FACILITY','FC.SCOUT'],
              'fixture_sha256':{str(p.relative_to(out)):sha(p) for p in sorted((out/'fixture').iterdir())},
              'files':{p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file()},
              'limits':['Linux Xvfb/software rendering with null audio',
                        'Scripted scout capture orders; no human input acceptance or multiplayer/replay run',
                        'Damage and health restoration seeded through Lua',
                        'Only display clones remove CashTrickler; functional actors retain live rules',
                        'Step 7 environment failure and unapplied patch unchanged']}
    (out/'checks.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(out)


if __name__=='__main__':main()
