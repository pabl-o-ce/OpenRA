"""Validate the saved-source Flak Stack static review and compose offline native-size boards.

Mirrors tools/review_emplacement.py (Gatewatch): render receipt, source/renderer hashes,
untrimmed alpha margins, eight distinct aims per state, a damage change at every aim,
mask-only ownership recoloring, a byte-identical saved-source reproduction outside the
art directory and an unchanged preservation baseline. Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/army-expansion/flak'
SOURCE = MOD / 'art/source/army-expansion/flak.blend'
FACINGS = tuple(range(0, 32, 4))
RENDERERS = ('flak_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py', 'emplacement_visuals.py')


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
    status = json.loads((ART / 'review-status.json').read_text())
    check_receipt(status, 18)
    expected = {f'frames/{s}/{f:02d}.png' for s in ('intact', 'damaged') for f in FACINGS}
    expected |= {f'heroes/{s}/28.png' for s in ('intact', 'damaged')}
    if set(status['outputs']) != expected:
        raise ValueError('Unexpected render receipt')
    if {str(p.relative_to(ART)) for folder in ('frames', 'heroes') for p in (ART / folder).rglob('*.png')} != expected:
        raise ValueError('Unexpected frame files')
    frames, decoded = {}, {}
    for name in sorted(expected):
        data, bounds = r.rgba(ART / name, 768 if name.startswith('heroes') else 256)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds}
    for facing in FACINGS:
        if decoded[f'frames/intact/{facing:02d}.png'] == decoded[f'frames/damaged/{facing:02d}.png']:
            raise ValueError(f'Damage state unchanged: {facing}')
    for state in ('intact', 'damaged'):
        if len({decoded[f'frames/{state}/{f:02d}.png'] for f in FACINGS}) != 8:
            raise ValueError(f'Duplicate aiming directions: {state}')
    verification = r.isolated_verification(verification, ART)
    receipt = json.loads((verification / 'verify-status.json').read_text())
    check_receipt(receipt, 3)
    if receipt['source_sha256'] != status['source_sha256'] or receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction source/scripts differ')
    matches = []
    for f in (0, 8, 16):
        name = f'frames/intact/{f:02d}.png'
        data, _ = r.rgba(verification / name, 256)
        if data != decoded[name]:
            raise ValueError(f'Saved-source RGBA mismatch: {name}')
        matches.append(name)
    return status, frames, decoded, matches


def boards(decoded):
    products, references = [], {}
    with tempfile.TemporaryDirectory(prefix='flak-review-') as tmp:
        tmp = Path(tmp)
        overview = ART / 'design-review.png'
        r.label_canvas(overview, 760, 640, 'FLAK STACK / ANTI-AIR EMPLACEMENT',
                       'Kiln Directorate army expansion - original artwork study - no gameplay integration')
        for i, state in enumerate(('intact', 'damaged')):
            hero = tmp / f'{state}.png'
            r.run('magick', ART / 'heroes' / state / '28.png', '-trim', '+repage', '-resize', '340x470',
                  '-gravity', 'center', '-background', 'none', '-extent', '360x480', hero)
            r.paste(overview, hero, 10 + i*375, 67)
            r.note(overview, state.upper(), 30 + i*375, 565, 17)
        r.note(overview, 'One-cell footing / tall ceramic stack / quad elevated guns on a 32-facing turret', 30, 597, 14)
        r.note(overview, 'Damage study: right cheek lost, stack shield bent and scorched, shroud scorched. No animation.', 30, 622, 13)
        products.append(overview)

        directions = ART / 'native-directions.png'
        r.label_canvas(directions, 1056, 390, 'EIGHT AIMING DIRECTIONS / NATIVE SIZE',
                       '128 px canvases at 0.5 scale - fixed stack - green export masks - no trimming')
        for row, state in enumerate(('intact', 'damaged')):
            for col, f in enumerate(FACINGS):
                p = tmp / f'{state}-{f}.png'
                r.run('magick', ART / 'frames' / state / f'{f:02d}.png', '-resize', '50%', p)
                r.paste(directions, p, 16 + 128*col, 62 + 148*row)
                r.note(directions, f'{f*11.25:g} deg', 56 + 128*col, 195 + 148*row)
        r.note(directions, 'Intact above / damaged below. Rendered samples, not in-game captures.', 20, 375)
        products.append(directions)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 450, 'OWNERSHIP / ASH AND CONCRETE',
                       'Offline HSV color previews - native 0.5 scale, building offset (0,-14) - not PlayerColorShift')
        for row, (ground, index) in enumerate((('ash', 0), ('concrete', 4))):
            tile = tmp / (ground + '.png')
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            for col, (color, rgb) in enumerate(r.COLORS.items()):
                raw, _ = r.recolor(decoded['frames/intact/04.png'], rgb)
                p = tmp / f'{ground}-{color}.png'
                r.write_png(p, raw, 256)
                r.run('magick', p, '-resize', '50%', p)
                cell = tmp / 'cell.png'
                r.run('magick', '-size', '192x148', 'tile:' + str(tile), cell)
                r.paste(cell, p, 32, 10)
                r.paste(ownership, cell, 20 + 202*col, 76 + 180*row)
                r.note(ownership, f'{color} / {ground}', 25 + 202*col, 242 + 180*row)
        references['art/environment/ground.png'] = r.sha(MOD / 'art/environment/ground.png')
        products.append(ownership)

        comparison = ART / 'native-roster-comparison.png'
        r.label_canvas(comparison, 760, 280, 'SCALE AND SILHOUETTE / NATIVE SIZE',
                       'Same building camera and offset - red ownership - Flak Stack targets a one-cell footprint')
        items = [('Gatewatch / live', MOD / 'art/emplacements/gatewatch-runtime/idle.png',
                  MOD / 'art/emplacements/gatewatch-runtime/turret.png'),
                 ('Flak Stack / concept', ART / 'frames/intact/04.png', None),
                 ('Generator / live', MOD / 'art/core-buildings/generator/idle.png', None),
                 ('Muster Hall / concept', MOD / 'art/army-expansion/muster/intact/00.png', None)]
        for i, (label, path, overlay) in enumerate(items):
            p = tmp / 'item.png'
            r.run('magick', path, '-crop', '256x256+0+0', '+repage', p)
            if overlay is not None:
                t = tmp / 'overlay.png'
                r.run('magick', overlay, '-crop', '256x256+1024+0', '+repage', t)
                r.run('magick', p, t, '-compose', 'over', '-composite', p)
                references[str(overlay.relative_to(MOD))] = r.sha(overlay)
            if ART not in path.parents:
                references[str(path.relative_to(MOD))] = r.sha(path)
            data, _ = r.rgba(p, 256)
            r.write_png(p, r.recolor(data, r.COLORS['red'])[0], 256)
            r.run('magick', p, '-resize', '50%', p)
            r.paste(comparison, p, 30 + i*180, 90)
            r.note(comparison, label, 30 + i*180, 252, 13)
        products.append(comparison)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    status, frames, decoded, matches = validate(args.verification_dir)
    mask_counts = {name: r.recolor(data, r.COLORS['red'])[1] for name, data in decoded.items()
                   if name.startswith('frames/')}
    baseline_doc = json.loads(args.baseline.read_text())
    baseline = baseline_doc['files']
    altered = [name for name, digest in baseline.items() if not (MOD/name).is_file() or r.sha(MOD/name) != digest]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))
    products, references = boards(decoded)
    manifest = {
        'asset': 'Flak Stack', 'status': 'offline army-expansion artwork review only',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_flak.py', 'review_emplacement.py', 'provenance.py')},
        'renderer': {'engine': 'Cycles CPU', 'samples': 24, 'seed': 91},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'ortho_scale': 9.8,
                     'forward': '-Y', 'rotation_axis': '+Z', 'sample_source_facings': FACINGS,
                     'foundation': 'fixed', 'hero_frame_size': [768, 768], 'hero_ortho_scale': 6.6,
                     'hero_source_facing': 28, 'intended_footprint': 'x (1x1, owner decision 2026-12-03)',
                     'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'eight_distinct_aims_per_state': True,
                   'all_damage_states_differ': True, 'mask_only_recoloring': True,
                   'mask_pixel_counts': mask_counts, 'saved_source_rgba_matches': matches},
        'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False,
        'limitations': ['No in-game evidence or engine palette acceptance',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'No construction, firing or operating animation; no runtime packing',
                        'No gameplay, balance or release acceptance']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_excluded_prefixes': baseline_doc.get('excluded_prefixes', []),
        'preexisting_files_checked': len(baseline), 'changed': altered, 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced_views': matches,
                      'preexisting_files_unchanged': len(baseline), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
