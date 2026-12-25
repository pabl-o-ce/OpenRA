"""Validate the saved-source Sagger Troop Carrier static review and compose offline native-size boards.

Run after tools/sagger_visuals.py review (into art/sagger) and verify (into an isolated directory).
Checks: render receipt and renderer provenance, exact inventory, untrimmed alpha margins on the
128 px canvas, eight distinct facings, four distinct turret-traverse frames, four ramp-open
frames that differ from the closed ones, mask-only ownership
recoloring, decoded-RGBA identity with the isolated reproduction, and the preservation baseline
(only files named with --intentional may differ). Helpers come from tools/review_emplacement.py, imported
unchanged. Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/sagger'
SOURCE = MOD / 'art/source/sagger/sagger.blend'
SIZE = 128
HERO = 640
FACINGS = tuple(range(0, 32, 4))
TRAVERSE_HULL = 4
TRAVERSE = (0, 8, 16, 24)
RAMP_FACINGS = (4, 12, 20, 28)
RENDERERS = ('sagger_visuals.py', 'flue_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py', 'provenance.py')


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
    check_receipt(status, 17)
    traverse = {f'traverse/{TRAVERSE_HULL:02d}-{t:02d}.png' for t in TRAVERSE}
    ramp = {f'ramp/{n:02d}.png' for n in RAMP_FACINGS}
    expected = {f'frames/{f:02d}.png' for f in FACINGS} | {'heroes/28.png'} | traverse | ramp
    if set(status['outputs']) != expected:
        raise ValueError('Unexpected render receipt')
    found = {str(p.relative_to(ART)) for folder in ('frames', 'heroes', 'traverse', 'ramp') for p in (ART / folder).rglob('*.png')}
    if found != expected:
        raise ValueError('Unexpected frame files')
    frames, decoded = {}, {}
    for name in sorted(expected):
        data, bounds = r.rgba(ART / name, HERO if name.startswith('heroes') else SIZE)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds}
    if len({decoded[f'frames/{f:02d}.png'] for f in FACINGS}) != 8:
        raise ValueError('Duplicate facings')
    if len({decoded[n] for n in traverse}) != 4:
        raise ValueError('Duplicate turret-traverse frames')
    if decoded[f'traverse/{TRAVERSE_HULL:02d}-00.png'] != decoded[f'frames/{TRAVERSE_HULL:02d}.png']:
        raise ValueError('Aligned traverse frame differs from the hull facing')
    for n in RAMP_FACINGS:
        if decoded[f'ramp/{n:02d}.png'] == decoded[f'frames/{n:02d}.png']:
            raise ValueError(f'Open ramp not visible at facing {n:02d}')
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


def preservation(baseline, intentional):
    doc = json.loads(baseline.read_text())
    altered = [n for n, h in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    if set(altered) - set(intentional):
        raise ValueError('Preexisting files changed: ' + repr(altered))
    return doc, altered


def crop(sheet, size, tmp, name):
    out = tmp / name
    r.run('magick', sheet, '-crop', f'{size}x{size}+0+0', '+repage', out)
    return out


def boards(decoded):
    products, references = [], {}
    with tempfile.TemporaryDirectory(prefix='sagger-review-') as tmp:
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

        sagger = lambda name, color='red': native(name.replace('/', '-'), decoded[name], SIZE, color)
        facing = lambda f, color='red': sagger(f'frames/{f:02d}.png', color)

        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1180, 560, 'SAGGER TROOP CARRIER (FC.SAGGER) / ARMORED TRANSPORT',
                       'Kiln Directorate - original artwork study - static only - GitHub #25 step S')
        hero = tmp / 'hero.png'
        r.run('magick', ART / 'heroes/28.png', '-trim', '+repage', '-resize', '420x420',
              '-gravity', 'center', '-background', 'none', '-extent', '440x440', hero)
        r.paste(overview, hero, 10, 70)
        for row, key in enumerate(('ash', 'concrete')):
            cell = tmp / f'cell-{row}.png'
            r.run('magick', '-size', '720x100', 'tile:' + str(tiles[key]), cell)
            r.paste(overview, cell, 450, 96 + row*150)
            for col, f in enumerate(FACINGS):
                r.paste(overview, facing(f), 458 + col*88, 114 + row*150)
                r.note(overview, f'{f*11.25:g}', 480 + col*88, 92 + row*150, 11)
            r.note(overview, f'native size (0.5 scale) on {key}', 450, 212 + row*150, 13)
        notes = ['Tall slab-sided ceramic troop box on tracks (a sagger protects the ware inside a kiln),',
                 'two iron clamp bands over an oxide lid rim, side firing ports, low sloped driving cab.',
                 'Small iron cupola with a near-level twin repeater and thin cyan coil bands.',
                 'Rear ramp on a bottom hinge over a dark troop bay with an amber glow.',
                 'Ownership enamel on both lid shoulders. Ground-vehicle palette.',
                 '128 px frame, scale 0.5, offset 0,-7, ortho 4.9 (26.1 px/BU, same as the vehicles).',
                 'Tagged for later steps: body/turret layers, ramp hinge, tracks, recoil, lamps, muzzles.']
        for i, text in enumerate(notes):
            r.note(overview, text, 450, 380 + i*22, 13)
        products.append(overview)

        traverse = ART / 'native-turret-traverse.png'
        r.label_canvas(traverse, 760, 300, 'TURRET TRAVERSE / NATIVE SIZE',
                       f'Hull fixed at {TRAVERSE_HULL*11.25:g} degrees - turret turned +0, +90, +180, +270 - '
                       'separate body/turret sheets at runtime')
        for col, t in enumerate(TRAVERSE):
            cell = tmp / 'trav-cell.png'
            r.run('magick', '-size', '170x150', 'tile:' + str(tiles['ash']), cell)
            name = f'traverse/{TRAVERSE_HULL:02d}-{t:02d}.png'
            r.paste(cell, sagger(name), 53, 43)
            r.paste(traverse, cell, 20 + 184*col, 80)
            r.note(traverse, f'turret +{t*11.25:g}', 25 + 184*col, 250, 13)
        products.append(traverse)

        ramp = ART / 'native-ramp.png'
        r.label_canvas(ramp, 760, 440, 'REAR RAMP / NATIVE SIZE',
                       'Closed (top) and open (bottom) - open while loading or parked with troops aboard')
        for row, folder in enumerate(('frames', 'ramp')):
            for col, n in enumerate(RAMP_FACINGS):
                cell = tmp / 'ramp-cell.png'
                r.run('magick', '-size', '170x130', 'tile:' + str(tiles['ash']), cell)
                r.paste(cell, sagger(f'{folder}/{n:02d}.png'), 53, 33)
                r.paste(ramp, cell, 20 + 184*col, 80 + 170*row)
                r.note(ramp, f"{'closed' if row == 0 else 'open'} / {n*11.25:g}", 25 + 184*col, 228 + 170*row, 13)
        products.append(ramp)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 920, 480, 'OWNERSHIP / ASH AND CONCRETE',
                       'Offline HSV color previews - native 0.5 scale - not PlayerColorShift')
        for row, key in enumerate(('ash', 'concrete')):
            for col, color in enumerate(r.COLORS):
                cell = tmp / 'own-cell.png'
                r.run('magick', '-size', '214x170', 'tile:' + str(tiles[key]), cell)
                r.paste(cell, facing(4, color), 75, 53)
                r.paste(ownership, cell, 20 + 224*col, 76 + 195*row)
                r.note(ownership, f'{color} / {key}', 25 + 224*col, 262 + 195*row)
        products.append(ownership)

        comparison = ART / 'native-roster-comparison.png'
        r.label_canvas(comparison, 1240, 340, 'SCALE AND SILHOUETTE / NATIVE SIZE',
                       'Same world scale (26 px per BU) - red ownership - canvases bottom-aligned, illustrative')
        tank = crop(MOD / 'art/motion/tank/body.png', 128, tmp, 'tank.png')
        turret = crop(MOD / 'art/motion/tank/turret.png', 128, tmp, 'turret.png')
        r.run('magick', tank, turret, '-compose', 'over', '-composite', tank)
        scout = crop(MOD / 'art/motion/scout/body.png', 128, tmp, 'scout.png')
        cinder = MOD / 'art/directorate-expansion/cinder/intact/04.png'
        flue = MOD / 'art/flue/frames/04.png'
        mhq = MOD / 'art/mobile-hq/frames/04.png'
        for path in (MOD / 'art/motion/tank/body.png', MOD / 'art/motion/tank/turret.png',
                     MOD / 'art/motion/scout/body.png', cinder, flue, mhq):
            references[str(path.relative_to(MOD))] = r.sha(path)
        items = [('Sagger / concept', facing(4), SIZE),
                 ('Relay Scout / live', native('scout', r.rgba(scout, 128)[0], 128), 128),
                 ('Flue Battery / live', native('flue', r.rgba(flue, 128)[0], 128), 128),
                 ('K-6 tank / live', native('tank', r.rgba(tank, 128)[0], 128), 128),
                 ('Cinder / accepted', native('cinder', r.rgba(cinder, 128)[0], 128), 128),
                 ('Mobile HQ / live', native('mhq', r.rgba(mhq, 160)[0], 160), 160)]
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
    parser.add_argument('--intentional', nargs='*', default=[])
    args = parser.parse_args()
    status, frames, decoded, matches = validate(args.verification_dir)
    masks = {n: r.recolor(d, r.COLORS['red'])[1] for n, d in decoded.items() if not n.startswith('heroes/')}
    doc, altered = preservation(args.baseline, args.intentional)
    products, references = boards(decoded)
    manifest = {
        'asset': 'Sagger Troop Carrier (FC.SAGGER)', 'version': 1, 'issue': 25,
        'status': 'offline static artwork review only (gate S)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in ('review_sagger.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'ortho_scale': 4.9,
                     'forward': '-Y', 'classic_facings': False, 'hero_frame_size': [HERO, HERO],
                     'hero_source_facing': 28, 'barrel_elevation_degrees': 6, 'ramp_open_degrees': -125,
                     'ramp_facings': list(RAMP_FACINGS),
                     'traverse': {'hull_facing': TRAVERSE_HULL, 'turret_offsets': list(TRAVERSE)},
                     'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'eight_distinct_facings': True,
                   'four_distinct_traverse_frames': True, 'ramp_open_differs': True, 'mask_only_recoloring': True,
                   'mask_pixel_counts': masks, 'saved_source_rgba_matches': matches},
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['No in-game evidence or engine palette acceptance',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'Body and turret are rendered together; the layer split is a later (A/P) step',
                        'No move loop, ramp transition, recoil, muzzle or wreck yet; no runtime packing']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'preexisting_files_checked': len(doc['files']),
        'changed': altered, 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced_views': matches,
                      'preexisting_files_unchanged': len(doc['files']) - len(altered), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
