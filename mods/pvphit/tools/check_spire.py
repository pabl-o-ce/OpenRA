"""Private lab for the Crucible Spire (GitHub #22 step G).

Static: the resolved FC.SPIRE and FCSpireArc equal the owner-accepted step R table (2026-12-24) and the
G wiring (AttackTesla, WithTeslaChargeAnimation, TeslaZap image, impact, placeholder sounds).
Live (tools/spire_lab.lua): building-queue production for 1200, 80 power, out-of-range check, 10200 per arc
vs Heavy in volleys of 3 with the AttackTesla recharge, K-6 dies on hit 5, Line Trooper 3400 per arc and
dies on hit 2, damaged state still fires, no fire without power. Only ignored .work fixtures are generated.
Pattern and runner: tools/check_flue.py, tools/check_aircraft_lab.py run().
"""
import argparse
import datetime
import os
import subprocess

import check_aircraft_lab as lab
import check_mobile_hq
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD
ROOT = MOD.parent.parent

EXPECTED = {
    ('--resolved-rules', 'FC.SPIRE'): [
        'Buildable:', '\tQueue: Defense', '\tBuildPaletteOrder: 50', '\tPrerequisites: fc.factory, ~fc.hq',
        '\tDescription: actor-fc-spire.description', 'Valued:', '\tCost: 1200', 'Tooltip:', '\tName: actor-fc-spire.name',
        'Health:', '\tHP: 40000', 'Armor:', '\tType: Concrete', 'Power:', '\tAmount: -80', 'RevealsShroud:', '\tRange: 9c512',
        '\tDimensions: 1,1', '\tFootprint: x', 'Armament:', '\tWeapon: FCSpireArc', '\tLocalOffset: 0,0,1110',
        'AttackTesla:', '\tMaxCharges: 3', '\tReloadDelay: 120',
        '\tPauseOnCondition: disabled || build-incomplete || being-demolished', 'WithTeslaChargeAnimation:',
        '\tImage: fc-spire', '\tWeapon: FCVehicleDeath', '\tCategories: Defense'],
    ('--resolved-weapons', 'FCSpireArc'): [
        'ReloadDelay: 3', 'Range: 8c512', 'Report: pvphit|audio/induction.wav', 'ValidTargets: Ground, GroundActor',
        'Projectile: TeslaZap', '\tImage: fc-spire-arc', '\tSpread: 64', '\tDamage: 8500', '\t\tNone: 40', '\t\tWood: 50',
        '\t\tLight: 90', '\t\tHeavy: 120', '\t\tConcrete: 40', '\tDamageTypes: ElectricityDeath',
        '\tImage: fc-spire-impact', '\tImpactSounds: pvphit|audio/impact.wav'],
}
FORBIDDEN = {('--resolved-rules', 'FC.SPIRE'): ['Turreted:', 'AttackTurreted:', 'MustBeDestroyed:']}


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
    (path/'map.yaml').write_text((path/'map.yaml').read_text().replace('Mobile HQ Laboratory', 'Crucible Spire Laboratory')
                                 .replace('Scripts: mobile-hq.lua', 'Scripts: spire.lua')
                                 .replace('Mobile HQ and building armour checks.', 'Crucible Spire checks.'))
    (path/'mobile-hq.lua').unlink()
    (path/'spire.lua').write_text((MOD/'tools/spire_lab.lua').read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':153')
    parser.add_argument('--seconds', type=int, default=420)
    args = parser.parse_args()
    work = MOD/'.work'/('spire-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    static = static_checks(work)
    lab.run(work, 'spire-lab', fixture, args.display, args.seconds,
            {'static_values_checked': static,
             'scope': 'Private Linux Xvfb lab; live rules; owner step R values 2026-12-24 (#22)'})
    print(work/'checks.json')


if __name__ == '__main__': main()
