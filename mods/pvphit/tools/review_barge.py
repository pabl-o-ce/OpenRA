"""Validate the saved-source Lift Barge static review and compose offline native-size boards.

Same checks as tools/review_anvil.py (192 px canvases): receipt and renderer provenance, exact
inventory, untrimmed alpha margins, eight distinct facings, fan discs visible at every facing,
mask-only ownership recoloring, byte-identical isolated reproduction (guard first) and the
preservation baseline. Boards: design, ownership, altitude, roster comparison (Anvil, Skimmer,
K-6, Line Trooper) and the metal palette brightness against the accepted gunships.
Not a runtime packer.
"""
import argparse
import colorsys
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_aircraft as sk
import review_anvil as anvil_review
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/aircraft/barge'
SOURCE = MOD / 'art/source/aircraft/barge.blend'
SIZE = 192
FACINGS = tuple(range(0, 32, 4))
RENDERERS = ('barge_visuals.py', 'aircraft_visuals.py', 'aircraft_metal.py', 'directorate_expansion_visuals.py',
             'refine_visuals.py', 'emplacement_visuals.py')
SKIMMER = MOD / 'art/aircraft/skimmer/frames/assembled/04.png'
ANVIL = MOD / 'art/aircraft/anvil/frames/assembled/04.png'
TROOPER = MOD / 'art/army-expansion-infantry-runtime/trooper/stand.png'
# review_anvil.EXCLUDED plus paths parallel sessions (infantry, buildings) edit while this runs.
EXCLUDED = anvil_review.EXCLUDED + ('rules/fc-infantry', 'sequences/fc-infantry', 'weapons/fc-infantry',
                                    'fluent/fc-infantry', 'rules/army-buildings', 'sequences/army-buildings',
                                    'weapons/army-buildings', 'fluent/army-buildings', 'art/army-buildings-runtime')


def preservation(baseline_path):
    doc = json.loads(baseline_path.read_text())
    checked = {n: h for n, h in doc['files'].items() if not n.startswith(EXCLUDED)}
    altered = [n for n, h in checked.items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))
    return doc, checked


def check_receipt(status, expected_total):
    if status.get('running') or status.get('error') or status.get('done') != expected_total \
            or status.get('total') != expected_total:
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
    expected = {f'frames/{s}/{f:02d}.png' for s in ('assembled', 'body') for f in FACINGS}
    expected |= {'heroes/assembled/28.png'}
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
    for f in FACINGS:
        if decoded[f'frames/assembled/{f:02d}.png'] == decoded[f'frames/body/{f:02d}.png']:
            raise ValueError(f'Fan discs not visible: {f}')
    for state in ('assembled', 'body'):
        if len({decoded[f'frames/{state}/{f:02d}.png'] for f in FACINGS}) != 8:
            raise ValueError(f'Duplicate facings: {state}')
    receipt = json.loads((verification / 'verify-status.json').read_text())
    check_receipt(receipt, 3)
    if receipt['source_sha256'] != status['source_sha256'] or receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction source/scripts differ')
    matches = []
    for f in (0, 8, 16):
        name = f'frames/assembled/{f:02d}.png'
        data, _ = r.rgba(verification / name, SIZE)
        if data != decoded[name]:
            raise ValueError(f'Saved-source RGBA mismatch: {name}')
        matches.append(name)
    return status, frames, decoded, matches


def brightness(data):
    """Mean HSV value of opaque, non-ownership pixels (0-255)."""
    values = []
    for i in range(0, len(data), 4):
        if data[i + 3] > 200:
            h, s, v = colorsys.rgb_to_hsv(*(c/255 for c in data[i:i + 3]))
            if not (.27 <= h <= .42 and s > .15):
                values.append(v)
    return round(255*sum(values)/len(values), 1)


def boards(decoded):
    products, references, palette = [], {}, {}
    with tempfile.TemporaryDirectory(prefix='barge-review-') as tmp:
        tmp = Path(tmp)
        tiles = {}
        for ground, index in (('ash', 0), ('concrete', 4)):
            tiles[ground] = tmp / (ground + '.png')
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tiles[ground])
        references['art/environment/ground.png'] = r.sha(MOD / 'art/environment/ground.png')

        def native(key, data, size, color='red'):
            p = tmp / f'{key}-{color}.png'
            if not p.exists():
                r.write_png(p, r.recolor(data, r.COLORS[color])[0], size)
                r.run('magick', p, '-resize', '50%', p)
            return p

        barge = lambda f, state='assembled', color='red': native(f'barge-{state}-{f}', decoded[f'frames/{state}/{f:02d}.png'], SIZE, color)

        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1180, 620, 'LIFT BARGE / WINGED VTOL DROPSHIP',
                       'Kiln Directorate army expansion - original artwork study - metal palette - no gameplay integration')
        hero = tmp / 'hero.png'
        r.run('magick', ART / 'heroes/assembled/28.png', '-trim', '+repage', '-resize', '420x420',
              '-gravity', 'center', '-background', 'none', '-extent', '440x440', hero)
        r.paste(overview, hero, 10, 70)
        for row, state in enumerate(('assembled', 'body')):
            cell = tmp / f'cell-{row}.png'
            r.run('magick', '-size', '720x118', 'tile:' + str(tiles['ash' if row == 0 else 'concrete']), cell)
            r.paste(overview, cell, 450, 96 + row*170)
            for col, f in enumerate(FACINGS):
                r.paste(overview, barge(f, state), 450 + col*90, 106 + row*170)
                r.note(overview, f'{f*11.25:g}', 480 + col*90, 92 + row*170, 11)
            r.note(overview, 'BODY + FOUR WING FAN DISCS (as drawn in game)' if row == 0 else
                   'BODY ONLY / idle sprite; the four discs share one 1x4 rotor overlay', 450, 232 + row*170, 13)
        notes = ['Dark iron and brushed steel with oxide accents; ceramic only on small trim (owner direction).',
                 'Slab-sided troop body, stepped lancet cockpit, twin chin guns, hinged rear ramp (closed).',
                 'Swept shoulder wings: four fan-in-wing lift fans over slung forward cruise engines.',
                 'Tall dorsal fin with high tailplane, wing-tip fences with pinnacles, pad landing struts.',
                 '192 px frame, scale 0.5, offset 0,-7, ortho 7.35 (same 26 px/BU). Model scale 1.15.']
        for i, text in enumerate(notes):
            r.note(overview, text, 450, 470 + i*24, 13)
        products.append(overview)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 920, 480, 'OWNERSHIP / ASH AND CONCRETE',
                       'Offline HSV color previews - native 0.5 scale - not PlayerColorShift')
        for row, ground in enumerate(('ash', 'concrete')):
            for col, color in enumerate(r.COLORS):
                cell = tmp / 'own-cell.png'
                r.run('magick', '-size', '214x170', 'tile:' + str(tiles[ground]), cell)
                r.paste(cell, barge(4, 'assembled', color), 59, 37)
                r.paste(ownership, cell, 20 + 224*col, 76 + 195*row)
                r.note(ownership, f'{color} / {ground}', 25 + 224*col, 262 + 195*row)
        products.append(ownership)

        altitude = ART / 'native-altitude.png'
        r.label_canvas(altitude, 760, 360, 'GROUNDED AND AIRBORNE / NATIVE SIZE',
                       f'Illustrative: Red Alert helicopter CruiseAltitude 2560 = {sk.ALTITUDE_PX} px up; '
                       'engine-style flat shadow - not a contract')
        cell = tmp / 'alt-cell.png'
        r.run('magick', '-size', '720x250', 'tile:' + str(tiles['ash']), cell)
        r.paste(altitude, cell, 20, 86)
        for i, f in enumerate((4, 12, 28)):
            sprite = barge(f)
            shadow = tmp / f'shadow-{f}.png'
            r.run('magick', sprite, '-fill', 'black', '-colorize', '100', '-channel', 'A', '-evaluate',
                  'multiply', '.45', '+channel', shadow)
            x = 40 + i*240
            if i == 0:
                r.paste(altitude, sprite, x, 225)
                r.note(altitude, 'grounded', x + 20, 345, 12)
            else:
                r.paste(altitude, shadow, x, 225)
                r.paste(altitude, sprite, x, 225 - sk.ALTITUDE_PX)
                r.note(altitude, f'airborne {f*11.25:g} deg', x + 10, 345, 12)
        products.append(altitude)

        sk_data, _ = r.rgba(SKIMMER, 128)
        an_data, _ = r.rgba(ANVIL, SIZE)
        tr_cell = tmp / 'trooper.png'
        r.run('magick', TROOPER, '-crop', '80x80+0+0', '+repage', tr_cell)
        tr_data, _ = r.rgba(tr_cell, 80)
        for p in (SKIMMER, ANVIL, TROOPER):
            references[str(p.relative_to(MOD))] = r.sha(p)
        comparison = ART / 'native-roster-comparison.png'
        r.label_canvas(comparison, 1000, 320, 'SCALE AND SILHOUETTE / NATIVE SIZE',
                       'Same world scale (26 px per BU) - red ownership - canvases bottom-aligned, illustrative')
        tank = tmp / 'tank.png'
        r.run('magick', MOD / 'art/motion/tank/body.png', '-crop', '128x128+0+0', '+repage', tank)
        turret = tmp / 'turret.png'
        r.run('magick', MOD / 'art/motion/tank/turret.png', '-crop', '128x128+0+0', '+repage', turret)
        r.run('magick', tank, turret, '-compose', 'over', '-composite', tank)
        tdata, _ = r.rgba(tank, 128)
        items = [('Lift Barge / concept', barge(4), SIZE), ('Anvil / accepted', native('anvil', an_data, SIZE), SIZE),
                 ('Skimmer / accepted', native('skimmer', sk_data, 128), 128),
                 ('K-6 tank / live', native('tank', tdata, 128), 128),
                 ('Line Trooper / live', native('trooper', tr_data, 80), 80)]
        x = 24
        for label, p, size in items:
            r.paste(comparison, p, x, 250 - size//2)
            r.note(comparison, label, x, 305, 12)
            x += max(size//2 + 60, 170)
        for name in ('art/motion/tank/body.png', 'art/motion/tank/turret.png'):
            references[name] = r.sha(MOD / name)
        products.append(comparison)

        palette_board = ART / 'native-palette.png'
        r.label_canvas(palette_board, 760, 300, 'METAL PALETTE / LESS WHITE',
                       'Mean brightness of non-ownership pixels (0-255), native size, ash ground')
        for col, (label, data, size) in enumerate([('Skimmer (accepted)', sk_data, 128),
                                                    ('Anvil (accepted)', an_data, SIZE),
                                                    ('Lift Barge', decoded['frames/assembled/04.png'], SIZE)]):
            palette[label] = brightness(data)
            cell = tmp / 'pal-cell.png'
            r.run('magick', '-size', '220x150', 'tile:' + str(tiles['ash']), cell)
            r.paste(cell, native(f'pal-{col}', data, size), (220 - size//2)//2, (150 - size//2)//2)
            r.paste(palette_board, cell, 20 + col*240, 76)
            r.note(palette_board, f'{label}: {palette[label]}', 22 + col*240, 250, 13)
        products.append(palette_board)
    return products, references, palette


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    status, frames, decoded, matches = validate(args.verification_dir)
    mask_counts = {n: r.recolor(d, r.COLORS['red'])[1] for n, d in decoded.items() if n.startswith('frames/')}
    doc, checked = preservation(args.baseline)
    products, references, palette = boards(decoded)
    limit = max(palette['Skimmer (accepted)'], palette['Anvil (accepted)']) + 8
    if not palette['Lift Barge'] <= limit:
        raise ValueError(f'Barge is brighter than the accepted metal gunships: {palette}')
    manifest = {
        'asset': 'Lift Barge', 'version': 2, 'model_scale': 1.15,
        'design': 'winged VTOL dropship with twin chin guns (owner direction 2026-12-04; v1 four-fan box superseded)',
        'status': 'offline army-expansion aircraft artwork review only',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_barge.py', 'review_anvil.py', 'review_aircraft.py', 'review_emplacement.py',
                            'provenance.py')},
        'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'ortho_scale': 7.35,
                     'forward': '-Y', 'classic_facings': False, 'rotor_overlay': 'four fan-in-wing flat discs, one shared 1x4 sprite',
                     'ramp': 'fc_root=ramp hinge, closed at rest', 'hero_frame_size': [640, 640],
                     'hero_source_facing': 28, 'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'palette_mean_brightness': palette,
        'checks': {'full_canvas_alpha_margin': True, 'eight_distinct_facings_per_state': True,
                   'fan_discs_visible_every_facing': True, 'mask_only_recoloring': True,
                   'mask_pixel_counts': mask_counts, 'saved_source_rgba_matches': matches},
        'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False,
        'limitations': ['No in-game evidence or engine palette acceptance',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'Altitude board uses Red Alert CruiseAltitude as an illustration only',
                        'No rotor, ramp or flight animation yet; no runtime packing']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'excluded_prefixes': EXCLUDED,
        'preexisting_files_checked': len(checked), 'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced_views': matches, 'palette': palette,
                      'preexisting_files_unchanged': len(checked), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
