"""Private lab for the Sounding Tower (GitHub #29 step G).

Static: the resolved FC.SOUNDER equals the owner-accepted step R table (2026-12-29); the HQ no longer has
ProvidesRadar; Dynamo Hall, Laboratory, Mortar Carrier and Lance ask for the tower, the other vehicles do not.
Live (tools/sounder_lab.lua), three independent games on --display and the next two, next to both lints:
  minimap  minimap with HQ only / tower / blackout / restored / switched off by hand / on again / destroyed; looks
  sight    10 and 5 cells in the fog; selling and building during a blackout finish; refused without a Processor,
           production spends exactly 1500
  unlocks  the four items refused, accepted, cancelled and refused again; the Tank stays available
Pictures, measured on the screenshots of the first two games: the minimap area; the fog radius; every step-* picture
must be explained best by a head picture and a ring picture of the same step of the accepted playing order (so head and
rings are in step, also after a blackout and when damaged); in a blackout nothing moves and no ring is left.
Only ignored .work fixtures are generated. Pattern and runner: tools/check_silo.py, check_aircraft_lab.py run().
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import datetime
import json
import os
import subprocess

import numpy as np

import check_aircraft_lab as lab
import check_mobile_hq
import review_emplacement as r
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD
ROOT = MOD.parent.parent
PARTS = ('minimap', 'sight', 'unlocks')
FREE = ['\tPrerequisites: ~fc.vehicles']

EXPECTED = {
    'FC.SOUNDER': [
        'Buildable:', '\tQueue: Building', '\tBuildPaletteOrder: 32', '\tPrerequisites: fc.processor, ~fc.hq',
        '\tDescription: actor-fc-sounder.description', '\tIconPalette: furnace-player',
        '\tIconPaletteIsPlayerPalette: true', 'Valued:', '\tCost: 1500', 'Tooltip:', '\tName: actor-fc-sounder.name',
        'Health:', '\tHP: 100000', 'Armor:', '\tType: Wood', 'Power:', '\tAmount: -40', '\tDimensions: 2,2',
        '\tFootprint: xx xx', 'ProvidesRadar:', '\tRequiresCondition: !disabled && !build-incomplete',
        'RevealsShroud:', '\tRange: 10c0', 'RevealsShroud@OFFLINE:', '\tRange: 5c0', 'ToggleConditionOnOrder:',
        'GivesBuildableArea:', 'MustBeDestroyed:', 'ProvidesPrerequisite@buildingname:', '\tImage: fc-sounder',
        '\tWeapon: FCVehicleDeath'],
    'FC.HQ': ['BaseProvider:'],
    'FC.DYNAMO': ['\tPrerequisites: fc.sounder, ~fc.hq'],
    'FC.LAB': ['\tPrerequisites: fc.factory, fc.liftdeck, fc.sounder, ~fc.hq'],
    'FC.SIEGE': ['\tPrerequisites: fc.sounder, ~fc.vehicles'],
    'FC.LANCE': ['\tPrerequisites: fc.sounder, ~fc.vehicles'],
    'FC.TANK': FREE, 'FC.SCOUT': FREE, 'FC.CINDER': FREE, 'FC.FLUE': FREE, 'FC.SAGGER': FREE, 'FC.HAULER': FREE,
}
FORBIDDEN = {'FC.HQ': ['ProvidesRadar:']}


def static_checks(work):
    env = dict(os.environ, ENGINE_DIR=str(ROOT), XDG_CONFIG_HOME=str(MOD/'.work/config'))

    def one(name):
        text = subprocess.check_output([str(MOD/'.work/dotnet/dotnet'), str(ROOT/'bin/OpenRA.Utility.dll'), 'pvphit',
                                        '--resolved-rules', name], cwd=ROOT, env=env, text=True)
        (work/f'resolved-{name}.yaml').write_text(text)
        return text
    with ThreadPoolExecutor(6) as pool:
        texts = dict(zip(EXPECTED, pool.map(one, EXPECTED)))
    for name, lines in EXPECTED.items():
        have = set(texts[name].splitlines())
        missing = [l for l in lines if l not in have]
        present = [l for l in FORBIDDEN.get(name, []) if l in have]
        if missing or present:
            raise RuntimeError(f'{name}: missing {missing}, unexpected {present}')
        print(f'STATIC PASSED: {name} ({len(lines)} values)', flush=True)
    return {name: len(lines) for name, lines in EXPECTED.items()}


def fixture(path, part):
    check_mobile_hq.fixture(path)
    text = (path/'map.yaml').read_text()
    changes = [('Mobile HQ Laboratory', 'Sounding Tower Laboratory'), ('Scripts: mobile-hq.lua', 'Scripts: sounder.lua'),
               ('Mobile HQ and building armour checks.', 'Sounding Tower checks.')]
    if part == 'sight':
        changes.append(('FogCheckboxEnabled: false', 'FogCheckboxEnabled: true'))
    for old, new in changes:
        assert old in text, old
        text = text.replace(old, new)
    (path/'map.yaml').write_text(text)
    (path/'mobile-hq.lua').unlink()
    (path/'sounder.lua').write_text(f'PART = "{part}"\n' + (MOD/'tools/sounder_lab.lua').read_text())


def pixels(path, w, h, x, y):
    raw = subprocess.check_output(['magick', str(path), '-crop', f'{w}x{h}+{x}+{y}', '+repage', '-depth', '8', 'RGB:-'])
    return np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3).astype(np.float32)


def minimap_checks(folder):
    lit = {p.stem: float(pixels(p, 200, 200, 1048, 78).mean()) for p in sorted(folder.glob('map-*.png'))}
    if len(lit) != 7:
        raise RuntimeError(f'Expected 7 minimap pictures: {lit}')
    for name, value in lit.items():
        if (value > 70) != name.startswith('map-on'):
            raise RuntimeError(f'Minimap state wrong: {name} {lit}')
    print(f'PICTURES PASSED: minimap {({k: round(v) for k, v in lit.items()})}', flush=True)
    return lit


def sight_checks(folder):
    """Bright (seen) ground cells left of the tower on its own row; the tower is centred at 640,500, 24 px per cell."""
    result = {}
    for name, cells in (('sight-power', 10), ('sight-blackout', 5)):
        row = pixels(folder/f'{name}.png', 300, 4, 340, 506).mean(axis=(0, 2))      # x 340..639
        dark = [x for x in range(260) if row[x] < 65]
        result[name] = round((300 - max(dark)) / 24, 1)
        if abs(result[name] - cells) > 1:
            raise RuntimeError(f'{name}: sees {result[name]} cells, expected about {cells}')
    print(f'PICTURES PASSED: sight in cells {result}', flush=True)
    return result


BOX = (96, 64, 592, 456)                 # w, h, x, y on screen: head and rings
ART = MOD/'art/sounding-tower-animation'


def layer_pictures(name, count):
    """Accepted frames of one layer at game size inside BOX, as (premultiplied RGB, alpha); red like the Tester."""
    def one(k):
        data = subprocess.check_output(['magick', str(ART/f'frames/{name}/00/{k:02d}.png'), '-depth', '8', 'RGBA:-'])
        try: data = r.recolor(data, r.COLORS['red'])[0]
        except ValueError: pass          # no ownership colour in this picture
        a = np.frombuffer(data, dtype=np.uint8).reshape(256, 256, 4).astype(np.float32)
        a[..., :3] *= a[..., 3:] / 255
        a = a.reshape(128, 2, 128, 2, 4).mean(axis=(1, 3))
        return a
    with ThreadPoolExecutor(8) as pool:
        return np.stack(list(pool.map(one, range(count))))


def over(base, top):
    return base * (1 - top[..., 3:] / 255) + top[..., :3]


def state_check(folder, state, prefix):
    contract = json.loads((ART/'export-manifest.json').read_text())['contract']
    allowed = set(zip(contract['head_order'], contract['waves_order']))
    w, h, x, y = BOX
    ground = pixels(folder/'map-off-hq-only.png', w, h, x, y)
    tower, heads, waves = (layer_pictures(prefix + n, c) for n, c in (('idle', 1), ('head', 68), ('waves', 41)))
    shots = [pixels(p, w, h, x, y) for p in sorted(folder.glob(f'step-{state}-*.png'))]
    if len(shots) != 10:
        raise RuntimeError('Missing step pictures')
    # Find where the 128 px canvas lies on screen from the tower itself (rows below the head).
    best = None
    for dy in range(-20, 21):
        for dx in range(-3, 4):
            top, left = y - (500 + dy - 64), x - (640 + dx - 64)
            body = tower[0][top+44:top+h, left:left+w]
            solid = body[..., 3] > 250
            fit = min(float(np.abs(s[44:][solid] - body[solid][:, :3]).mean()) for s in shots)
            if best is None or fit < best[0]: best = (fit, top, left, dx, dy)
    _, top, left, dx, dy = best
    cut = lambda a: a[..., top:top+h, left:left+w, :]
    base = over(ground, cut(tower)[0])
    scenes = [over(base, head) for head in cut(heads)]
    errors = np.array([[[float(np.abs(s - full).mean()) for s in shots]
                        for full in (over(scene, wave) for wave in cut(waves))] for scene in scenes])
    found, rings = [], 0
    for i in range(len(shots)):
        grid = errors[..., i]
        in_step = min(allowed, key=lambda pair: grid[pair])
        wrong = min(grid[a, b] for a in range(68) for b in range(41) if b and (a, b) not in allowed)
        overall = float(grid.min())
        rings += in_step[1] > 0
        found.append({'head': int(in_step[0]), 'ring': int(in_step[1]), 'error': round(float(grid[in_step]), 2),
                      'best_any': round(overall, 2), 'best_out_of_step': round(float(wrong), 2)})
        if grid[in_step] > overall * 1.03 + .02:
            raise RuntimeError(f'Head and rings are out of step: {state} {i} {found[-1]}')
    if rings < 3 or len({f['head'] for f in found}) < 6:
        raise RuntimeError(f'Too few different steps or rings seen: {state} {found}')
    return {'canvas_offset_px': [dx, dy], 'pictures': found, 'with_rings': rings}


def step_checks(folder):
    states = {'idle': '', 'restored': '', 'damaged': 'damaged-'}
    with ProcessPoolExecutor(3) as pool:
        result = dict(zip(states, pool.map(state_check, [folder] * 3, states, states.values())))
    for state, found in result.items():
        print(f'PICTURES PASSED: {state}: head and rings in step in 10 pictures, {found["with_rings"]} with rings, '
              f'largest error {max(f["error"] for f in found["pictures"])}', flush=True)
    w, h, x, y = BOX
    ground = pixels(folder/'map-off-hq-only.png', w, h, x, y)
    # Blackout: frozen, and nothing but ground where the rings were.
    early, late = (pixels(folder/f'{n}.png', w, h, x, y) for n in ('map-off-blackout', 'still-blackout'))
    if np.abs(early - late).max() > 0:
        raise RuntimeError('Something moves during the blackout')
    sides = np.r_[0:18, w-18:w]
    if np.abs(late[:, sides] - ground[:, sides]).max() > 0:
        raise RuntimeError('A ring is left during the blackout')
    print('PICTURES PASSED: in a blackout nothing moves and no ring is left', flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':156')
    parser.add_argument('--seconds', type=int, default=300)
    args = parser.parse_args()
    work = MOD/'.work'/('sounder-lab-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    static = static_checks(work)

    def play(part, display):
        folder = work/part; folder.mkdir()
        lab.run(folder, 'sounder-lab-'+part, lambda path: fixture(path, part), display, args.seconds,
                {'static_values_checked': static,
                 'scope': 'Private Linux Xvfb lab; live rules; owner step R values 2026-12-29 (#29)'})

    first = int(args.display[1:])
    with ThreadPoolExecutor() as pool:
        jobs = [pool.submit(utility_checks, work)] + [pool.submit(play, part, f':{first+i}') for i, part in enumerate(PARTS)]
    for job in jobs: job.result()
    pictures = {'minimap': minimap_checks(work/'minimap'), 'sight_cells': sight_checks(work/'sight'),
                'steps': step_checks(work/'minimap')}
    (work/'pictures.json').write_text(json.dumps(pictures, indent=2) + '\n')
    print(f'ALL PASSED: {work}')


if __name__ == '__main__': main()
