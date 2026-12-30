"""Private lab for the Dynamo Hall (GitHub #27 step G).

Static: the resolved FC.DYNAMO equals the owner-accepted step R table (2026-12-29; Sounding Tower
instead of the Factory since #29), and the four buildings that
need fc.generator still ask for it.
Live (tools/dynamo_lab.lua): refused without a Sounding Tower, production spends exactly 800, stands in for the Pressure
Generator, +200 power at full and at 40% health, power is lost with the building, front row passable and back rows
blocked, make/idle/selected/damaged/destroyed pictures. Only ignored .work fixtures are generated.
Pattern and runner: tools/check_spire.py, tools/check_aircraft_lab.py run().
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

NEEDS_GENERATOR = ['\tPrerequisites: fc.generator, ~fc.hq']
EXPECTED = {
    'FC.DYNAMO': [
        'Buildable:', '\tQueue: Building', '\tBuildPaletteOrder: 40', '\tPrerequisites: fc.sounder, ~fc.hq',
        '\tDescription: actor-fc-dynamo.description', '\tIconPalette: furnace-player',
        '\tIconPaletteIsPlayerPalette: true', 'Valued:', '\tCost: 800', 'Tooltip:', '\tName: actor-fc-dynamo.name',
        'Health:', '\tHP: 100000', 'Armor:', '\tType: Wood', 'Power:', '\tAmount: 200', 'RevealsShroud:',
        '\tRange: 6c0', '\tDimensions: 3,3', '\tFootprint: xxx xxx ===', 'ProvidesPrerequisite@buildingname:',
        'ProvidesPrerequisite@generator:', '\tPrerequisite: fc.generator', '\tImage: fc-dynamo',
        '\tWeapon: FCVehicleDeath'],
    'FC.PROCESSOR': NEEDS_GENERATOR, 'FC.MUSTER': NEEDS_GENERATOR,
    'FC.GATEWATCH': NEEDS_GENERATOR, 'FC.FLAK': NEEDS_GENERATOR,
}
FORBIDDEN = {'FC.DYNAMO': ['ScalePowerWithHealth:', 'ProvidesRadar:']}


def static_checks(work):
    env = dict(os.environ, ENGINE_DIR=str(ROOT), XDG_CONFIG_HOME=str(MOD/'.work/config'))
    results = {}
    for name, lines in EXPECTED.items():
        text = subprocess.check_output([str(MOD/'.work/dotnet/dotnet'), str(ROOT/'bin/OpenRA.Utility.dll'), 'pvphit',
                                        '--resolved-rules', name], cwd=ROOT, env=env, text=True)
        (work/f'resolved-{name}.yaml').write_text(text)
        have = set(text.splitlines())
        missing = [l for l in lines if l not in have]
        present = [l for l in FORBIDDEN.get(name, []) if l in have]
        if missing or present:
            raise RuntimeError(f'{name}: missing {missing}, unexpected {present}')
        results[name] = len(lines)
        print(f'STATIC PASSED: {name} ({len(lines)} values)', flush=True)
    return results


def fixture(path):
    check_mobile_hq.fixture(path)
    text = (path/'map.yaml').read_text()
    for old, new in (('Mobile HQ Laboratory', 'Dynamo Hall Laboratory'), ('Scripts: mobile-hq.lua', 'Scripts: dynamo.lua'),
                     ('Mobile HQ and building armour checks.', 'Dynamo Hall checks.')):
        assert old in text, old
        text = text.replace(old, new)
    (path/'map.yaml').write_text(text)
    (path/'mobile-hq.lua').unlink()
    (path/'dynamo.lua').write_text((MOD/'tools/dynamo_lab.lua').read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':154')
    parser.add_argument('--seconds', type=int, default=420)
    args = parser.parse_args()
    work = MOD/'.work'/('dynamo-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    static = static_checks(work)
    lab.run(work, 'dynamo-lab', fixture, args.display, args.seconds,
            {'static_values_checked': static,
             'scope': 'Private Linux Xvfb lab; live rules; owner step R values 2026-12-29 (#27)'})
    print(work/'checks.json')


if __name__ == '__main__': main()
