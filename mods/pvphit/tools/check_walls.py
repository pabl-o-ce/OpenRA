"""Private lab for the Kiln walls (GitHub #23 step G): Baffle Wall and Kiln Fender.

Static: the resolved FC.BAFFLE and FC.FENDER equal the owner-accepted step R table (2026-12-28) and the G
wiring (RA line building with Range 8, own connection types, optional build-up, burst for the Baffle only).
Live (tools/walls_lab.lua), three parts side by side in private displays:
  build  production cost, placement with real clicks, free line filling
  looks  build-up and damage looks next to RA's concrete wall, destruction, selling for 0, crushing,
         whose shots a wall stops, prerequisites
  break  hits to break a segment, no auto-targeting
Only ignored .work fixtures are generated. Pattern and runner: tools/check_spire.py, check_aircraft_lab.run().
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime
import os
import subprocess

import check_aircraft_lab as lab
import check_mobile_hq
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD
ROOT = MOD.parent.parent
PARTS = ['build', 'looks', 'break']

SHARED = ['Buildable:', '\tQueue: Building', 'CustomSellValue:', '\tValue: 0', '\tDimensions: 1,1', '\tRange: 8',
          '\tTargetTypes: GroundActor, DetonateAttack, Wall, NoAutoTarget', '\tMakeSequence: make', '\tMakeInterval: 2',
          '\tPlayerPalette: furnace-player', '\tDestroyedSounds: pvphit|audio/impact.wav']
EXPECTED = {
    'FC.BAFFLE': SHARED + ['\tBuildPaletteOrder: 14', '\tPrerequisites: fc.generator, ~fc.hq', '\tCost: 200', '\tHP: 40000',
                           '\tType: Concrete', '\tCrushClasses: heavywall', 'BlocksProjectiles:', '\tNodeTypes: fc-baffle',
                           '\tTypes: fc-baffle', '\tType: fc-baffle', '\tImage: fc-baffle', '\tWeapon: FCVehicleDeath',
                           '\tName: actor-fc-baffle.name', '\tDescription: actor-fc-baffle.description'],
    'FC.FENDER': SHARED + ['\tBuildPaletteOrder: 12', '\tPrerequisites: ~fc.hq', '\tCost: 30', '\tHP: 15000',
                           '\tType: Wood', '\tCrushClasses: wall', '\tNodeTypes: fc-fender', '\tTypes: fc-fender',
                           '\tType: fc-fender', '\tImage: fc-fender', '\tName: actor-fc-fender.name',
                           '\tDescription: actor-fc-fender.description'],
}
FORBIDDEN = {'FC.BAFFLE': ['Power:', 'WithShadow:', '\tPalette: effect', 'WithMakeAnimation:'],
             'FC.FENDER': ['Power:', 'WithShadow:', '\tPalette: effect', 'WithMakeAnimation:', 'BlocksProjectiles:', 'FireWarheadsOnDeath:']}

BRACED = '''\tDUEL.SIEGE:
\t\tInherits: FC.SIEGE
\t\t-Buildable:
\t\t-GrantConditionOnDeploy:
\t\tGrantCondition@BRACED:
\t\t\tCondition: braced
\t\tMapEditorData:
\t\t\tCategories: System
'''


def static_checks(work):
    env = dict(os.environ, ENGINE_DIR=str(ROOT), XDG_CONFIG_HOME=str(MOD/'.work/config'))
    results = {}
    for name, lines in EXPECTED.items():
        text = subprocess.check_output([str(MOD/'.work/dotnet/dotnet'), str(ROOT/'bin/OpenRA.Utility.dll'), 'pvphit',
                                        '--resolved-rules', name], cwd=ROOT, env=env, text=True)
        (work/f'resolved-{name}.yaml').write_text(text)
        have = set(text.splitlines())
        missing = [l for l in lines if l not in have]
        present = [l for l in FORBIDDEN[name] if l in have]
        if missing or present:
            raise RuntimeError(f'{name}: missing {missing}, unexpected {present}')
        results[name] = len(lines)
        print(f'STATIC PASSED: {name} ({len(lines)} values)', flush=True)
    return results


def fixture(part):
    def write(path):
        check_mobile_hq.fixture(path)
        (path/'map.yaml').write_text((path/'map.yaml').read_text().replace('Mobile HQ Laboratory', 'Kiln Walls Laboratory')
                                     .replace('Scripts: mobile-hq.lua', 'Scripts: walls.lua')
                                     .replace('Mobile HQ and building armour checks.', 'Kiln wall checks.')
                                     # Lua cannot issue the Siege's deploy order: same braced lab actor as check_duel_table.py
                                     .replace('Rules: pvphit|rules/slice.yaml\n', 'Rules: pvphit|rules/slice.yaml\n' + BRACED))
        (path/'mobile-hq.lua').unlink()
        (path/'walls.lua').write_text(f'PART = "{part}"\n' + (MOD/'tools/walls_lab.lua').read_text())
    return write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--displays', nargs=3, default=[':177', ':178', ':179'])
    parser.add_argument('--parts', nargs='+', choices=PARTS, default=PARTS)
    parser.add_argument('--seconds', type=int, default=150)
    args = parser.parse_args()
    work = MOD/'.work'/('walls-lab-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    static = static_checks(work)

    def play(part, display):
        folder = work/part; folder.mkdir()
        lab.run(folder, 'walls-lab', fixture(part), display, args.seconds,
                {'part': part, 'static_values_checked': static,
                 'scope': 'Private Linux Xvfb lab; live rules; owner step R values 2026-12-28 (#23)'})

    failures = []
    with ThreadPoolExecutor(3) as pool:
        jobs = {part: pool.submit(play, part, display) for part, display in zip(args.parts, args.displays)}
        for part, job in jobs.items():
            try:
                job.result()
                print(f'{part}: PASSED', flush=True)
            except Exception as error:
                failures.append(part)
                print(f'{part}: FAILED\n{str(error)[-2500:]}', flush=True)
    if failures:
        raise SystemExit('FAILED: ' + ', '.join(failures))
    print(work)


if __name__ == '__main__': main()
