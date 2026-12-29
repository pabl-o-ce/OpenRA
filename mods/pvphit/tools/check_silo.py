"""Private lab for the Slag Silo (GitHub #28 step G).

Static: the resolved FC.SILO equals the owner-accepted step R table (2026-12-29); it gives no build area, is not
needed for short game, and the Slag Processor still stores 3000.
Live (tools/silo_lab.lua): a loaded hauler blocked by full storage unloads once a silo stands, capacity 3000 -> 6000,
the gauge follows the storage, low power keeps the storage, destroying takes the silo's share, selling only the
overflow, refused without a Processor, production spends exactly 150. The gauge half and the economy half are
independent, so they run as two games at the same time, on --display and the next one, next to both lints.
Pictures: the glowing window must grow with the storage, intact and damaged, measured on the screenshots.
Only ignored .work fixtures are generated. Pattern and runner: tools/check_dynamo.py, check_aircraft_lab.py run().
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime
import json
import os
import subprocess

import check_aircraft_lab as lab
import check_mobile_hq
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD
ROOT = MOD.parent.parent
SIZE = 64                                              # the check_mobile_hq map
FIELD = [(x, y) for x in range(4, 9) for y in range(18, 22)]
AMOUNTS = (0, 1500, 3000, 4500, 6000)

EXPECTED = {
    'FC.SILO': [
        'Buildable:', '\tQueue: Building', '\tBuildPaletteOrder: 22', '\tPrerequisites: fc.processor, ~fc.hq',
        '\tDescription: actor-fc-silo.description', '\tIconPalette: furnace-player',
        '\tIconPaletteIsPlayerPalette: true', 'Valued:', '\tCost: 150', 'Tooltip:', '\tName: actor-fc-silo.name',
        'Health:', '\tHP: 30000', 'Armor:', '\tType: Wood', 'Power:', '\tAmount: -10', 'RevealsShroud:',
        '\tRange: 4c0', '\tDimensions: 1,1', '\tFootprint: x', 'StoresPlayerResources:', '\tCapacity: 3000',
        'WithResourceLevelSpriteBody:', '\tSequence: stages', 'WithResourceStoragePipsDecoration:', '\tPipCount: 5',
        '\tFullSequence: pip-yellow', '\tImage: fc-silo', '\tWeapon: FCVehicleDeath'],
    'FC.PROCESSOR': ['StoresPlayerResources:', '\tCapacity: 3000', '\tPrerequisites: fc.generator, ~fc.hq'],
}
FORBIDDEN = {'FC.SILO': ['GivesBuildableArea:', 'MustBeDestroyed:', 'WithSpriteBody:']}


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


def fixture(path, part):
    check_mobile_hq.fixture(path)
    text = (path/'map.yaml').read_text()
    for old, new in (('Mobile HQ Laboratory', 'Slag Silo Laboratory'), ('Scripts: mobile-hq.lua', 'Scripts: silo.lua'),
                     ('Mobile HQ and building armour checks.', 'Slag Silo checks.')):
        assert old in text, old
        text = text.replace(old, new)
    (path/'map.yaml').write_text(text)
    (path/'mobile-hq.lua').unlink()
    (path/'silo.lua').write_text(f'PART = "{part}"\n' + (MOD/'tools/silo_lab.lua').read_text())
    data = bytearray((path/'map.bin').read_bytes())
    for x, y in FIELD:                                 # resource layer after the tiles: type 1 (slag), density 12
        at = 17 + SIZE*SIZE*3 + (x*SIZE + y)*2
        data[at:at+2] = bytes((1, 12))
    (path/'map.bin').write_bytes(data)


def glowing(path):
    """Bright slag pixels around the silo, which stands at the centre of the 1280x1000 view."""
    w, h = 24, 46
    raw = subprocess.check_output(['magick', str(path), '-crop', f'{w}x{h}+628+484', '+repage', '-depth', '8', 'RGB:-'])
    return sum(1 for i in range(0, len(raw), 3) if raw[i] > 200 and raw[i+1] > 70 and raw[i] - raw[i+2] > 90)


def gauge_checks(work):
    result = {s: [glowing(work/f'gauge-{s}-{a}.png') for a in AMOUNTS] for s in ('intact', 'damaged')}
    for state, lit in result.items():
        if lit[0] or any(b <= a for a, b in zip(lit, lit[1:])):
            raise RuntimeError(f'Gauge does not follow the storage: {state} {lit}')
        print(f'PICTURES PASSED: {state} gauge {lit} glowing pixels at {AMOUNTS} stored', flush=True)
    checks = json.loads((work/'checks.json').read_text())
    checks['gauge_pixels'] = {'stored': AMOUNTS, **result}
    (work/'checks.json').write_text(json.dumps(checks, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':155')
    parser.add_argument('--seconds', type=int, default=300)
    args = parser.parse_args()
    work = MOD/'.work'/('silo-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    static = static_checks(work)

    def play(part, display):
        folder = work/part; folder.mkdir()
        lab.run(folder, 'silo-lab-'+part, lambda path: fixture(path, part), display, args.seconds,
                {'static_values_checked': static,
                 'scope': 'Private Linux Xvfb lab; live rules; owner step R values 2026-12-29 (#28)'})

    with ThreadPoolExecutor() as pool:
        jobs = [pool.submit(utility_checks, work), pool.submit(play, 'gauge', args.display),
                pool.submit(play, 'economy', ':'+str(int(args.display[1:])+1))]
    for job in jobs: job.result()
    gauge_checks(work/'gauge')
    print(f'ALL PASSED: {work}')


if __name__ == '__main__': main()
