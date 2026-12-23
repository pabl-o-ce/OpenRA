"""Private lab for the Flue Battery Carrier (GitHub #24 step G) and the Flak Stack airburst.

Static: the resolved FC.FLUE, FCFlueAA, FCFlueAG, FCFlueDeath and FCFlakGun equal the owner-accepted
step R table (2026-12-22) and the step A geometry. Live (tools/flue_lab.lua): production for 650,
anti-air kill and burst timing, ground fallback range and damage vs Light/Heavy, turret traverse,
move, wreck, Flak Stack kill with the new airburst. Only ignored .work fixtures are generated.
Pattern and runner: tools/check_mobile_hq.py, tools/check_aircraft_lab.py run().
"""
import argparse
import datetime
import json
import os
import subprocess

import check_aircraft_lab as lab
import check_mobile_hq
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD
ROOT = MOD.parent.parent

# (definition, required lines with their resolved indentation)
EXPECTED = {
    ('--resolved-rules', 'FC.FLUE'): [
        'Buildable:', '\tBuildPaletteOrder: 45', '\tPrerequisites: ~fc.vehicles', 'Valued:', '\tCost: 650',
        'Health:', '\tHP: 16000', 'Armor:', '\tType: Light', '\tLocomotor: wheeled', '\tSpeed: 96', '\tTurnSpeed: 32',
        'RevealsShroud:', '\tRange: 7c0', 'Turreted:', '\tTurnSpeed: 40', '\tOffset: -105,0,0',
        'Armament@AA:', '\tWeapon: FCFlueAA', 'Armament@AG:', '\tWeapon: FCFlueAG',
        '\tLocalOffset: 559,90,872, 559,-90,872', '\tRecoil: 85', '\tRecoilRecovery: 9', '\tMuzzleSequence: muzzle',
        '\tImage: fc-flue', '\tActor: fc.flue.husk', '\tWeapon: FCFlueDeath',
        '\tValidTargets: Infantry, Vehicle, Ship, Underwater, AirborneActor, Defense, Mine'],
    ('--resolved-rules', 'FC.FLUE.HUSK'): ['\tImage: fc-flue-wreck', '\tLocomotor: wheeled'],
    ('--resolved-weapons', 'FCFlueAA'): [
        'Burst: 2', 'BurstDelays: 3', 'ReloadDelay: 14', 'Range: 7c0', 'ValidTargets: AirborneActor',
        '\tDamage: 900', '\tImage: fc-flue-burst', '\tExplosions: idle'],
    ('--resolved-weapons', 'FCFlueAG'): [
        'ReloadDelay: 14', 'Range: 5c0', '\tBlockable: true', '\tDamage: 1600', '\t\tNone: 50', '\t\tWood: 10',
        '\t\tLight: 60', '\t\tHeavy: 10', '\t\tConcrete: 10', '\tImage: fc-flue-burst'],
    ('--resolved-weapons', 'FCFlueDeath'): ['\tImage: fc-scout-death'],
    ('--resolved-weapons', 'FCFlakGun'): [
        'Burst: 2', 'BurstDelays: 3', 'ReloadDelay: 12', 'Range: 8c0', '\tDamage: 900', '\tImage: fc-flue-burst'],
}
FORBIDDEN = {('--resolved-rules', 'FC.FLUE'): ['Armament:'], ('--resolved-rules', 'FC.FLUE.HUSK'): []}


def static_checks(work):
    env = dict(os.environ, ENGINE_DIR=str(ROOT), XDG_CONFIG_HOME=str(MOD/'.work/config'))
    results = {}
    for (flag, name), lines in EXPECTED.items():
        text = subprocess.check_output([str(MOD/'.work/dotnet/dotnet'), str(ROOT/'bin/OpenRA.Utility.dll'), 'pvphit',
                                        flag, name], cwd=ROOT, env=env, text=True)
        (work/f'resolved-{name}.yaml').write_text(text)
        have = set(text.splitlines())
        missing = [l for l in lines if l not in have]
        present = [l for l in FORBIDDEN.get((flag, name), []) if l in have]
        if missing or present:
            raise RuntimeError(f'{name}: missing {missing}, unexpected {present}')
        results[name] = len(lines)
        print(f'STATIC PASSED: {name} ({len(lines)} values)', flush=True)
    return results


def fixture(path):
    check_mobile_hq.fixture(path)
    (path/'map.yaml').write_text((path/'map.yaml').read_text().replace('Mobile HQ Laboratory', 'Flue Laboratory')
                                 .replace('Scripts: mobile-hq.lua', 'Scripts: flue.lua')
                                 .replace('Mobile HQ and building armour checks.', 'Flue Battery Carrier checks.'))
    (path/'mobile-hq.lua').unlink()
    (path/'flue.lua').write_text((MOD/'tools/flue_lab.lua').read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':152')
    parser.add_argument('--seconds', type=int, default=240)
    args = parser.parse_args()
    work = MOD/'.work'/('flue-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    static = static_checks(work)
    lab.run(work, 'flue-lab', fixture, args.display, args.seconds,
            {'static_values_checked': static,
             'scope': 'Private Linux Xvfb lab; live rules; owner step R values 2026-12-22 (#24)'})
    print(work/'checks.json')


if __name__ == '__main__': main()
