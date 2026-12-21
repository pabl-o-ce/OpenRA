"""Validate the saved-source Mobile HQ static review and compose offline native-size boards.

Run after tools/mhq_visuals.py review (into art/mobile-hq) and verify (into an isolated directory).
Checks: render receipt and renderer provenance, exact inventory, untrimmed alpha margins on the
160 px canvas, eight distinct facings, mask-only ownership recoloring, decoded-RGBA identity with
the isolated reproduction, and the preservation baseline (no pre-existing mod file changed).
Helpers come from tools/review_emplacement.py, imported unchanged. Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/mobile-hq'
SOURCE = MOD / 'art/source/mobile-hq/mhq.blend'
SIZE = 160
FACINGS = tuple(range(0, 32, 4))
RENDERERS = ('mhq_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py', 'provenance.py')


def check_receipt(status, total):
    if status.get('running') or status.get('error') or status.get('done') != total or status.get('total') != total:
        raise ValueError('Render batch incomplete')
    if status['source_sha256'] != r.sha(SOURCE):
        raise ValueError('Source changed since rendering')
    if set(status['scripts']) != set(RENDERERS):
        raise ValueError('Unexpected renderer dependency set')
    for name, digest in status['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer changed since rendering: ' + name)


def validate(verification):
    verification = r.isolated_verification(verification, ART)
    status = json.loads((ART / 'review-status.json').read_text())
    check_receipt(status, 9)
    expected = {f'frames/{f:02d}.png' for f in FACINGS} | {'heroes/28.png'}
    if set(status['outputs']) != expected:
        raise ValueError('Unexpected render receipt')
    if {str(p.relative_to(ART)) for folder in ('frames', 'heroes') for p in (ART / folder).rglob('*.png')} != expected:
        raise ValueError('Unexpected frame files')
    frames, decoded = {}, {}
    for name in sorted(expected):
        data, bounds = r.rgba(ART / name, 640 if name.startswith('heroes') else SIZE)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds}
    if len({decoded[f'frames/{f:02d}.png'] for f in FACINGS}) != 8:
        raise ValueError('Duplicate facings')
    receipt = json.loads((verification / 'verify-status.json').read_text())
    check_receipt(receipt, 3)
    if receipt['source_sha256'] != status['source_sha256'] or receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction source/scripts differ')
    matches = []
    for f in (0, 8, 16):
        name = f'frames/{f:02d}.png'
        if r.rgba(verification / name, SIZE)[0] != decoded[name]:
            raise ValueError(f'Saved-source RGBA mismatch: {name}')
        matches.append(name)
    return status, frames, decoded, matches


def preservation(baseline):
    doc = json.loads(baseline.read_text())
    altered = [n for n, h in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))
    return doc


def crop(sheet, size, tmp, name):
    out = tmp / name
    r.run('magick', sheet, '-crop', f'{size}x{size}+0+0', '+repage', out)
    return out


def boards(decoded):
    products, references = [], {}
    with tempfile.TemporaryDirectory(prefix='mhq-review-') as tmp:
        tmp = Path(tmp)
        ground = MOD / 'art/environment/ground.png'
        references['art/environment/ground.png'] = r.sha(ground)
        tiles = {}
        for key, index in (('ash', 0), ('concrete', 4)):
            tiles[key] = tmp / (key + '.png')
            r.run('magick', ground, '-crop', f'24x24+{index*24}+0', '+repage', tiles[key])

        def native(key, data, size, color='red'):
            p = tmp / f'{key}-{color}.png'
            if not p.exists():
                r.write_png(p, r.recolor(data, r.COLORS[color])[0], size)
                r.run('magick', p, '-resize', '50%', p)
            return p

        mhq = lambda f, color='red': native(f'mhq-{f}', decoded[f'frames/{f:02d}.png'], SIZE, color)

        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1240, 560, 'MOBILE HQ (FC.MHQ) / FOLDED KEEP',
                       'Kiln Directorate - original artwork study - static only - replaces the Slag Hauler placeholder')
        hero = tmp / 'hero.png'
        r.run('magick', ART / 'heroes/28.png', '-trim', '+repage', '-resize', '420x420',
              '-gravity', 'center', '-background', 'none', '-extent', '440x440', hero)
        r.paste(overview, hero, 10, 70)
        for row, key in enumerate(('ash', 'concrete')):
            cell = tmp / f'cell-{row}.png'
            r.run('magick', '-size', '780x110', 'tile:' + str(tiles[key]), cell)
            r.paste(overview, cell, 450, 96 + row*160)
            for col, f in enumerate(FACINGS):
                r.paste(overview, mhq(f), 450 + col*97, 111 + row*160)
                r.note(overview, f'{f*11.25:g}', 480 + col*97, 92 + row*160, 11)
            r.note(overview, f'native size (0.5 scale) on {key}', 450, 222 + row*160, 13)
        notes = ['Cinder running gear (wider, longer) under an iron chassis and a ceramic load deck.',
                 'The HQ command keep packed down: glazing band, roof cap, crest badge, crossed sweep paddles,',
                 'radiator cassettes on the flanks, perimeter buttresses folded flat as side armour.',
                 'Low driving cab at the prow; rear engine bay, vents and tow beam. Ground-vehicle palette.',
                 '160 px frame, scale 0.5, offset 0,-7, ortho 6.125 (26.1 px/BU, same as the vehicles).',
                 'Six amber lamps are tagged to blink and the sweep is one pivot, for the parked idle loop.']
        for i, text in enumerate(notes):
            r.note(overview, text, 450, 410 + i*22, 13)
        products.append(overview)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 920, 480, 'OWNERSHIP / ASH AND CONCRETE',
                       'Offline HSV color previews - native 0.5 scale - not PlayerColorShift')
        for row, key in enumerate(('ash', 'concrete')):
            for col, color in enumerate(r.COLORS):
                cell = tmp / 'own-cell.png'
                r.run('magick', '-size', '214x170', 'tile:' + str(tiles[key]), cell)
                r.paste(cell, mhq(4, color), 67, 45)
                r.paste(ownership, cell, 20 + 224*col, 76 + 195*row)
                r.note(ownership, f'{color} / {key}', 25 + 224*col, 262 + 195*row)
        products.append(ownership)

        comparison = ART / 'native-roster-comparison.png'
        r.label_canvas(comparison, 1180, 340, 'SCALE AND SILHOUETTE / NATIVE SIZE',
                       'Same world scale (26 px per BU) - red ownership - canvases bottom-aligned, illustrative')
        tank = crop(MOD / 'art/motion/tank/body.png', 128, tmp, 'tank.png')
        turret = crop(MOD / 'art/motion/tank/turret.png', 128, tmp, 'turret.png')
        r.run('magick', tank, turret, '-compose', 'over', '-composite', tank)
        sources = [('HQ / live building', crop(MOD / 'art/core-buildings/hq/idle.png', 256, tmp, 'hq.png'), 256),
                   ('Slag Hauler / placeholder', crop(MOD / 'art/motion/hauler/body.png', 128, tmp, 'hauler.png'), 128),
                   ('K-6 tank / live', tank, 128)]
        for name in ('art/core-buildings/hq/idle.png', 'art/motion/hauler/body.png',
                     'art/motion/tank/body.png', 'art/motion/tank/turret.png'):
            references[name] = r.sha(MOD / name)
        cinder = MOD / 'art/directorate-expansion/cinder/intact/04.png'
        references[str(cinder.relative_to(MOD))] = r.sha(cinder)
        items = [('Mobile HQ / concept', mhq(4), SIZE)]
        for label, path, size in sources:
            items.append((label, native(label.split()[0], r.rgba(path, size)[0], size), size))
        items.insert(3, ('Cinder / accepted', native('cinder', r.rgba(cinder, 128)[0], 128), 128))
        x = 24
        for label, p, size in items:
            r.paste(comparison, p, x, 270 - size//2)
            r.note(comparison, label, x, 320, 12)
            x += max(size//2 + 60, 190)
        products.append(comparison)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    status, frames, decoded, matches = validate(args.verification_dir)
    masks = {n: r.recolor(d, r.COLORS['red'])[1] for n, d in decoded.items() if n.startswith('frames/')}
    doc = preservation(args.baseline)
    products, references = boards(decoded)
    manifest = {
        'asset': 'Mobile HQ (FC.MHQ)', 'version': 1, 'issue': 21,
        'status': 'offline static artwork review only (gate S)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in ('review_mhq.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'ortho_scale': 6.125,
                     'forward': '-Y', 'classic_facings': False, 'hero_frame_size': [640, 640],
                     'hero_source_facing': 28, 'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'eight_distinct_facings': True, 'mask_only_recoloring': True,
                   'mask_pixel_counts': masks, 'saved_source_rgba_matches': matches},
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['No in-game evidence or engine palette acceptance',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'No move, idle loop or wreck yet; no runtime packing']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'preexisting_files_checked': len(doc['files']),
        'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced_views': matches,
                      'preexisting_files_unchanged': len(doc['files']), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
