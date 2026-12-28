"""Private lab for the Sagger Troop Carrier (GitHub #25 step G).

Static: the resolved FC.SAGGER, its husk and FCSaggerGun equal the owner-accepted step R table
(2026-12-24). Live (tools/sagger_lab.lua): production for 800, five soldiers aboard and the sixth
refused, ramp states, drive empty and loaded, unload, gun damage/cadence/range, no fire at aircraft,
turret traverse, passengers dying with it, wreck. Ramp and track images are judged on review.mkv.
Only ignored .work fixtures are generated. Pattern: tools/check_flue.py.
"""
import argparse
import datetime

import check_aircraft_lab as lab
import check_flue
import check_mobile_hq
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD

EXPECTED = {
    ('--resolved-rules', 'FC.SAGGER'): [
        '\tQueue: Vehicle', '\tBuildPaletteOrder: 25', '\tPrerequisites: ~fc.vehicles', '\tCost: 800',
        '\tHP: 32000', '\tType: Heavy', '\tLocomotor: tracked', '\tSpeed: 100', '\tTurnSpeed: 28',
        '\tPauseOnCondition: loading || being-captured', '\tRange: 5c0', '\tTurnSpeed: 40', '\tOffset: 19,0,0',
        '\tWeapon: FCSaggerGun', '\tLocalOffset: 485,59,712, 485,-59,712', '\tRecoil: 60', '\tRecoilRecovery: 9', 'Cargo:', '\tTypes: Infantry',
        '\tMaxWeight: 5', '\tLoadingCondition: loading', '\tLoadedCondition: loaded',
        'WithCargoPipsDecoration:', '\tImage: fc-sagger', '\tActor: fc.sagger.husk', '\tWeapon: FCSaggerDeath', '\tEmptyWeapon: FCSaggerDeath'],
    ('--resolved-rules', 'FC.SAGGER.HUSK'): ['\tImage: fc-sagger-wreck', '\tLocomotor: tracked'],
    ('--resolved-weapons', 'FCSaggerDeath'): [
        '\tImage: fc-sagger-death', '\tImpactSounds: pvphit|audio/presentation/death-hauler.wav'],
    ('--resolved-weapons', 'FCSaggerGun'): [
        'ReloadDelay: 10', 'Range: 4c0', 'ValidTargets: Ground, GroundActor', 'Projectile: InstantHit',
        '\tBlockable: true', '\tSpread: 64', '\tDamage: 900', '\t\tNone: 120', '\t\tWood: 20', '\t\tLight: 40',
        '\t\tHeavy: 10', '\t\tConcrete: 10', '\tDamageTypes: BulletDeath', '\tExplosions: piffs'],
}
FORBIDDEN = {('--resolved-rules', 'FC.SAGGER'): ['\tEjectOnDeath: true', '\tEjectOnDeath: True']}


def fixture(path):
    check_mobile_hq.fixture(path)
    (path/'map.yaml').write_text((path/'map.yaml').read_text().replace('Mobile HQ Laboratory', 'Sagger Laboratory')
                                 .replace('Scripts: mobile-hq.lua', 'Scripts: sagger.lua')
                                 .replace('Mobile HQ and building armour checks.', 'Sagger Troop Carrier checks.'))
    (path/'mobile-hq.lua').unlink()
    (path/'sagger.lua').write_text((MOD/'tools/sagger_lab.lua').read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':153')
    parser.add_argument('--seconds', type=int, default=240)
    args = parser.parse_args()
    work = MOD/'.work'/('sagger-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    check_flue.EXPECTED, check_flue.FORBIDDEN = EXPECTED, FORBIDDEN
    static = check_flue.static_checks(work)
    lab.run(work, 'sagger-lab', fixture, args.display, args.seconds,
            {'static_values_checked': static,
             'scope': 'Private Linux Xvfb lab; live rules; owner step R values 2026-12-24 (#25)'})
    print(work/'checks.json')


if __name__ == '__main__': main()
