"""Validate the saved-source Lift Deck static renders and compose offline review boards.

Same checks as tools/review_army_buildings.py: render receipt, source and renderer
hashes, a byte-identical fresh saved-source reproduction outside the art directory,
alpha margins, ownership masks, a distinct damaged state and an unchanged
preservation baseline. Offline only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/army-expansion/liftdeck'
SOURCE = MOD / 'art/source/army-expansion/liftdeck.blend'
RENDERERS = ('liftdeck_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py')
TITLE, FOOTPRINT = 'Lift Deck', 'xx xx'
ROLE = 'Aircraft production, landing and rearm / one pad per building'


def check(status, outputs, verify):
    if status['running'] or status['error'] or status['done'] != status['total'] or status['total'] != len(outputs):
        raise ValueError('Incomplete render batch')
    if set(status['outputs']) != outputs or bool(status.get('verify')) != verify:
        raise ValueError('Unexpected frame set')
    if status['source_sha256'] != r.sha(SOURCE):
        raise ValueError('Source changed')
    if set(status['scripts']) != set(RENDERERS):
        raise ValueError('Unexpected renderer dependency set')
    for name, digest in status['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer dependency changed: ' + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    args.verification_dir = r.isolated_verification(args.verification_dir, ART)
    states = {'intact/00.png', 'damaged/00.png'}
    receipt = json.loads((ART / 'render-status.json').read_text())
    check(receipt, states | {'hero.png'}, False)
    verify = json.loads((args.verification_dir / 'render-status.json').read_text())
    check(verify, states, True)
    if verify['source_sha256'] != receipt['source_sha256'] or verify['scripts'] != receipt['scripts']:
        raise ValueError('Verification inputs differ')
    decoded, frames, masks = {}, {}, {}
    for name in sorted(states | {'hero.png'}):
        size = 640 if name == 'hero.png' else 256
        data, bounds = r.rgba(ART / name, size)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'size': size, 'alpha_bounds': bounds}
        if name != 'hero.png':
            masks[name] = r.recolor(data, r.COLORS['red'])[1]
    if decoded['intact/00.png'] == decoded['damaged/00.png']:
        raise ValueError('Missing building damage state')
    reproduced = []
    for name in sorted(states):
        data, _ = r.rgba(args.verification_dir / name, 256)
        if data != decoded[name]:
            raise ValueError('Saved-source render differs: ' + name)
        reproduced.append(name)
    baseline_doc = json.loads(args.baseline.read_text())
    baseline = baseline_doc['files']
    altered = [n for n, digest in baseline.items() if not (MOD/n).is_file() or r.sha(MOD/n) != digest]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))

    references = {}
    with tempfile.TemporaryDirectory(prefix='liftdeck-review-') as temporary:
        tmp = Path(temporary)

        def native(data, path):
            r.write_png(path, data, 256)
            r.run('magick', path, '-resize', '50%', path)
            return path

        design = ART / 'design-review.png'
        r.label_canvas(design, 620, 520, 'KILN DIRECTORATE / LIFT DECK',
                       'Editable static model - offline design candidate - no live gameplay changes')
        p = tmp / 'hero.png'
        r.run('magick', ART / 'hero.png', '-trim', '+repage', '-resize', '540x380',
              '-gravity', 'center', '-background', 'none', '-extent', '580x390', p)
        r.paste(design, p, 20, 70)
        r.note(design, f'{TITLE}  ({FOOTPRINT})', 30, 480, 19)
        r.note(design, ROLE, 30, 502, 13)

        tiles = []
        for index in (0, 4):
            tile = tmp / f'ground-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)
        references['art/environment/ground.png'] = r.sha(MOD / 'art/environment/ground.png')
        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 1120, 300, 'NATIVE GAMEPLAY SIZE / OWNERSHIP AND GROUND',
                       'Offline composites at scale 0.5 - ash left / concrete right - HSV mask recolor, not PlayerColorShift')
        for col, (color, rgb) in enumerate(r.COLORS.items()):
            left, right, cell = tmp / 'left.png', tmp / 'right.png', tmp / 'cell.png'
            r.run('magick', '-size', '130x142', 'tile:' + str(tiles[0]), left)
            r.run('magick', '-size', '130x142', 'tile:' + str(tiles[1]), right)
            r.run('magick', left, right, '+append', cell)
            s = native(r.recolor(decoded['intact/00.png'], rgb)[0], tmp / 'sample.png')
            for x in (0, 130):
                r.paste(cell, s, x + 1, 7)
            r.paste(ownership, cell, 20 + col*275, 80)
            r.note(ownership, color, 24 + col*275, 240, 13)

        damage = ART / 'native-damage.png'
        r.label_canvas(damage, 560, 280, 'BUILDING DAMAGE / NATIVE GAMEPLAY SIZE',
                       'Offline intact and damaged - localized damage, ownership retained')
        for i, state in enumerate(('intact', 'damaged')):
            s = native(r.recolor(decoded[f'{state}/00.png'], r.COLORS['red'])[0], tmp / 'damage.png')
            r.paste(damage, s, 36 + i*205, 86)
            r.note(damage, f'{TITLE} / {state}', 24 + i*205, 252, 13)

        comparison = ART / 'native-roster-comparison.png'
        r.label_canvas(comparison, 1040, 290, 'CURRENT BUILDINGS + ARMY EXPANSION / NATIVE SCALE',
                       'Offline scale comparison - live sheets and candidate frames - red ownership shown throughout')
        items = [('Generator / live', MOD / 'art/core-buildings/generator/idle.png'),
                 ('Armor Works / live', MOD / 'art/heavy/factory/body.png'),
                 ('Muster Hall', MOD / 'art/army-expansion/muster/intact/00.png'),
                 ('Flak Stack', MOD / 'art/army-expansion/flak/frames/intact/04.png'),
                 (TITLE, ART / 'intact/00.png')]
        for i, (label, path) in enumerate(items):
            s = tmp / 'reference.png'
            r.run('magick', path, '-crop', '256x256+0+0', '+repage', s)
            if ART not in path.parents:
                references[str(path.relative_to(MOD))] = r.sha(path)
            data, _ = r.rgba(s, 256)
            native(r.recolor(data, r.COLORS['red'])[0], s)
            r.paste(comparison, s, 30 + i*200, 90)
            r.note(comparison, label, 34 + i*200, 250, 14)

    products = [design, ownership, damage, comparison]
    manifest = {'status': 'offline army-expansion building design candidate; not wired into the live mod',
                'asset': {'title': TITLE, 'proposed_role': ROLE, 'footprint': FOOTPRINT,
                          'source': str(SOURCE.relative_to(MOD)), 'source_sha256': receipt['source_sha256'],
                          'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'camera_ortho_scale': 9.8},
                'blender': receipt.get('blender'), 'renderer_scripts': receipt['scripts'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_liftdeck.py', 'review_emplacement.py', 'provenance.py')},
                'reference_inputs': references, 'frames': frames, 'ownership_mask_pixels': masks,
                'saved_source_samples_reproduced': reproduced, 'products': {p.name: r.sha(p) for p in products},
                'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_excluded_prefixes': baseline_doc.get('excluded_prefixes', []),
        'preexisting_files_checked': len(baseline), 'changed': altered}, indent=2) + '\n')
    print(json.dumps({'review_renders': len(frames), 'saved_source_samples_reproduced': len(reproduced),
                      'preexisting_files_unchanged': len(baseline), 'products': [p.name for p in products]}))


if __name__ == '__main__':
    main()
