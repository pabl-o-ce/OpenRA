"""Validate saved-source army-expansion building renders and compose offline review boards.

Checks the render receipt, source and renderer hashes, a fresh saved-source reproduction
(byte-identical RGBA), alpha margins, ownership masks, a distinct damaged state and an
unchanged preservation baseline. Then composes native-size boards. Offline only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import review_emplacement as r

MOD = r.MOD
ART = MOD/'art/army-expansion'
SOURCE = MOD/'art/source/army-expansion'
NAMES = ('muster',)
TITLES = {'muster': 'Muster Hall'}
ROLES = {'muster': 'Infantry production / roll-up door onto a front apron and rally beacon'}
FOOTPRINTS = {'muster': 'xxx xxx ==='}
RENDERERS = ('army_buildings_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    # Checked before anything is read or written: the boards below rewrite ART.
    args.verification_dir = r.isolated_verification(args.verification_dir, ART)
    receipt = json.loads((ART/'render-status.json').read_text())
    expected = {f'{n}/{s}/00.png' for n in NAMES for s in ('intact', 'damaged')} | {f'{n}/hero.png' for n in NAMES}
    if receipt['running'] or receipt['error'] or receipt['done'] != receipt['total'] or receipt['total'] != len(expected):
        raise ValueError('Incomplete render batch')
    if set(receipt['outputs']) != expected or receipt.get('verify'):
        raise ValueError('Unexpected review frame set')
    for name, digest in receipt['sources'].items():
        if r.sha(SOURCE/(name+'.blend')) != digest:
            raise ValueError('Source changed: '+name)
    if set(receipt['scripts']) != set(RENDERERS):
        raise ValueError('Unexpected renderer dependency set')
    for name, digest in receipt['scripts'].items():
        if r.sha(MOD/'tools'/name) != digest:
            raise ValueError('Renderer dependency changed: '+name)

    decoded, frames, masks = {}, {}, {}
    for name in sorted(expected):
        size = 640 if name.endswith('hero.png') else 256
        data, bounds = r.rgba(ART/name, size)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART/name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'size': size, 'alpha_bounds': bounds}
        if not name.endswith('hero.png'):
            masks[name] = r.recolor(data, r.COLORS['red'])[1]
    for n in NAMES:
        if decoded[f'{n}/intact/00.png'] == decoded[f'{n}/damaged/00.png']:
            raise ValueError('Missing building damage state: '+n)

    verify = json.loads((args.verification_dir/'render-status.json').read_text())
    if verify['running'] or verify['error'] or verify['done'] != verify['total'] or not verify.get('verify'):
        raise ValueError('Incomplete saved-source reproduction')
    if any(verify[key] != receipt[key] for key in ('sources', 'scripts')):
        raise ValueError('Verification inputs differ')
    if set(verify['outputs']) != {f'{n}/{s}/00.png' for n in NAMES for s in ('intact', 'damaged')}:
        raise ValueError('Unexpected reproduction frame set')
    reproduced = []
    for name in verify['outputs']:
        data, _ = r.rgba(args.verification_dir/name, 256)
        if data != decoded[name]:
            raise ValueError('Saved-source render differs: '+name)
        reproduced.append(name)

    baseline = json.loads(args.baseline.read_text())
    altered = [name for name, digest in baseline['files'].items()
               if not (MOD/name).is_file() or r.sha(MOD/name) != digest]
    if altered:
        raise ValueError('Preexisting files changed: '+repr(altered))

    reference_inputs = {}
    with tempfile.TemporaryDirectory(prefix='army-buildings-') as temporary:
        tmp = Path(temporary)

        def native(data, size, path):
            r.write_png(path, data, size)
            r.run('magick', path, '-resize', '50%', path)
            return path

        design = ART/'design-review.png'
        r.label_canvas(design, 620, 520, 'KILN DIRECTORATE / ARMY EXPANSION BUILDINGS',
                       'Editable static models - offline design candidates - no live gameplay changes')
        for i, n in enumerate(NAMES):
            p = tmp/(n+'-hero.png')
            r.run('magick', ART/n/'hero.png', '-trim', '+repage', '-resize', '540x380',
                  '-gravity', 'center', '-background', 'none', '-extent', '580x390', p)
            r.paste(design, p, 20, 70)
            r.note(design, TITLES[n]+'  ('+FOOTPRINTS[n]+')', 30, 480, 19)
            r.note(design, ROLES[n], 30, 502, 13)

        tiles = []
        for index in (0, 4):
            tile = tmp/f'ground-{index}.png'
            r.run('magick', MOD/'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)
        reference_inputs['art/environment/ground.png'] = r.sha(MOD/'art/environment/ground.png')
        ownership = ART/'native-ownership.png'
        r.label_canvas(ownership, 1120, 105+196*len(NAMES), 'NATIVE GAMEPLAY SIZE / OWNERSHIP AND GROUND',
                       'Offline composites at scale 0.5 - ash left / concrete right - HSV mask recolor, not PlayerColorShift')
        for row, n in enumerate(NAMES):
            r.note(ownership, TITLES[n], 20, 87+row*196, 17)
            for col, (color, rgb) in enumerate(r.COLORS.items()):
                left, right, cell = tmp/'left.png', tmp/'right.png', tmp/'cell.png'
                r.run('magick', '-size', '130x142', 'tile:'+str(tiles[0]), left)
                r.run('magick', '-size', '130x142', 'tile:'+str(tiles[1]), right)
                r.run('magick', left, right, '+append', cell)
                p = native(r.recolor(decoded[f'{n}/intact/00.png'], rgb)[0], 256, tmp/'sample.png')
                for x in (0, 130):
                    r.paste(cell, p, x+1, 7)
                r.paste(ownership, cell, 20+col*275, 99+row*196)
                r.note(ownership, color, 24+col*275, 259+row*196, 13)

        damage = ART/'native-damage.png'
        r.label_canvas(damage, 60+205*2*len(NAMES), 280, 'BUILDING DAMAGE / NATIVE GAMEPLAY SIZE',
                       'Offline intact and damaged - localized damage, ownership retained')
        for i, (n, state) in enumerate((n, s) for n in NAMES for s in ('intact', 'damaged')):
            p = native(r.recolor(decoded[f'{n}/{state}/00.png'], r.COLORS['red'])[0], 256, tmp/'damage.png')
            r.paste(damage, p, 36+i*205, 86)
            r.note(damage, TITLES[n]+' / '+state, 24+i*205, 252, 13)

        comparison = ART/'native-roster-comparison.png'
        r.label_canvas(comparison, 1040, 290, 'CURRENT BUILDINGS + ARMY EXPANSION / NATIVE SCALE',
                       'Offline scale comparison - live sheets and candidate frames - red ownership shown throughout')
        items = [('Headquarters', MOD/'art/core-buildings/hq/idle.png'),
                 ('Armor Works', MOD/'art/heavy/factory/body.png'),
                 ('Refit Gantry', MOD/'art/directorate-expansion/refit/intact/00.png'),
                 ('Induction Lab', MOD/'art/directorate-expansion/laboratory/intact/00.png')]
        items += [(TITLES[n], ART/n/'intact/00.png') for n in NAMES]
        for i, (label, path) in enumerate(items):
            p = tmp/'reference.png'
            r.run('magick', path, '-crop', '256x256+0+0', '+repage', p)
            if ART not in path.parents:
                reference_inputs[str(path.relative_to(MOD))] = r.sha(path)
            data, _ = r.rgba(p, 256)
            native(r.recolor(data, r.COLORS['red'])[0], 256, p)
            r.paste(comparison, p, 30+i*168, 90)
            r.note(comparison, label, 34+i*168, 250, 14)

    products = [design, ownership, damage, comparison]
    manifest = {'status': 'offline army-expansion building design candidates; not wired into the live mod',
                'assets': {n: {'title': TITLES[n], 'proposed_role': ROLES[n], 'footprint': FOOTPRINTS[n],
                               'source': str((SOURCE/(n+'.blend')).relative_to(MOD)),
                               'source_sha256': receipt['sources'][n], 'frame_size': [256, 256], 'scale': .5,
                               'offset': [0, -14], 'camera_ortho_scale': 9.8} for n in NAMES},
                'blender': receipt.get('blender'), 'renderer_scripts': receipt['scripts'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_army_buildings.py', 'review_emplacement.py')},
                'reference_inputs': reference_inputs, 'frames': frames, 'ownership_mask_pixels': masks,
                'saved_source_samples_reproduced': reproduced,
                'products': {p.name: r.sha(p) for p in products}, 'runtime_changed': False,
                'in_game_verified': False, 'balance_values_defined': False}
    (ART/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    (ART/'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_excluded_prefixes': baseline.get('excluded_prefixes', []),
        'preexisting_files_checked': len(baseline['files']), 'changed': altered}, indent=2)+'\n')
    print(json.dumps({'review_renders': len(frames), 'saved_source_samples_reproduced': len(reproduced),
                      'preexisting_files_unchanged': len(baseline['files']), 'products': list(manifest['products'])}))


if __name__ == '__main__':
    main()
