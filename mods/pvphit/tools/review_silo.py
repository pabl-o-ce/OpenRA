"""Validate the saved-source Slag Silo static review and compose offline native-size boards.

GitHub #28 step S. Same helpers and checks as tools/review_spire.py (review_emplacement and
provenance, unchanged), adapted to a building whose 9 views are fill levels 0-8: render
receipt (18 frames + 2 heroes), accepted source and renderer hashes, untrimmed alpha
margins, a gauge that rises at every level at native size in both states, a still building
outside the gauge, a damage change at every level, mask-only ownership recolouring, a
byte-identical saved-source reproduction of levels 0, 4 and 8, and an unchanged
preservation baseline (files named with --intentional may differ). Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/slag-silo'
SOURCE = MOD / 'art/source/slag-silo/silo.blend'
RENDERERS = ('flak_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py', 'emplacement_visuals.py',
             'silo_visuals.py', 'army_gothic_parts.py')
STATES = ('intact', 'damaged')
LEVELS = range(9)
HERO = '28'
EXPECTED = {f'frames/{s}/{n:02d}.png' for s in STATES for n in LEVELS} | {f'heroes/{s}/{HERO}.png' for s in STATES}
WINDOW = (118, 120, 138, 160)      # gauge and its trim in the 256 px frame: x0, y0, x1, y1
SPILL = 24                          # largest visible channel change (native size) allowed outside the window between levels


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


def glowing(path):
    """Bright slag pixels inside the gauge at native (half) size."""
    data = r.run('magick', path, '-resize', '50%', '-depth', '8', 'RGBA:-')
    x0, y0, x1, y1 = (v // 2 for v in WINDOW)
    count = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            red, green, blue, alpha = data[(y * 128 + x) * 4:(y * 128 + x) * 4 + 4]
            count += alpha > 200 and red > 200 and green > 70 and red - blue > 90
    return count


def visible(path):
    """Native-size frame as opacity-weighted colour, which is what shows in the game."""
    data = r.run('magick', path, '-resize', '50%', '-depth', '8', 'RGBA:-')
    return [tuple(c * data[i+3] / 255 for c in data[i:i+3]) + (data[i+3],) for i in range(0, len(data), 4)]


def outside_change(a, c):
    """Largest visible channel change outside the gauge window between two frames."""
    x0, y0, x1, y1 = (v // 2 for v in WINDOW)
    return round(max(abs(p - q) for i, (u, v) in enumerate(zip(a, c))
                     if not (x0 <= i % 128 < x1 and y0 <= i // 128 < y1) for p, q in zip(u, v)), 1)


def validate(verification):
    status = json.loads((ART / 'review-status.json').read_text())
    check_receipt(status, len(EXPECTED))
    if set(status['outputs']) != EXPECTED:
        raise ValueError('Unexpected render receipt')
    if {str(p.relative_to(ART)) for folder in ('frames', 'heroes') for p in (ART / folder).rglob('*.png')} != EXPECTED:
        raise ValueError('Unexpected frame files')
    frames, decoded = {}, {}
    for name in sorted(EXPECTED):
        data, bounds = r.rgba(ART / name, 768 if name.startswith('heroes') else 256)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds}
    gauge, spill = {}, {}
    for s in STATES:
        names = [f'frames/{s}/{n:02d}.png' for n in LEVELS]
        gauge[s] = [glowing(ART / name) for name in names]
        if gauge[s][0] or any(b <= a for a, b in zip(gauge[s], gauge[s][1:])):
            raise ValueError(f'Gauge must be dark at level 0 and rise at every level: {s} {gauge[s]}')
        ember = decoded[names[0]]
        x0, y0, x1, y1 = WINDOW
        if not any(ember[(y * 256 + x) * 4] > 90 and ember[(y * 256 + x) * 4 + 1] < 60
                   for y in range(y0 + 28, y1) for x in range(x0 + 5, x1 - 5)):
            raise ValueError('Ember missing at level 0: ' + s)
        shown = [visible(ART / name) for name in names]
        spill[s] = max(outside_change(a, c) for a, c in zip(shown, shown[1:]))
        if spill[s] > SPILL:
            raise ValueError(f'Building changes outside the gauge between levels: {s} {spill[s]}')
    for n in LEVELS:
        if decoded[f'frames/intact/{n:02d}.png'] == decoded[f'frames/damaged/{n:02d}.png']:
            raise ValueError(f'Damage state unchanged at level {n}')
    verification = r.isolated_verification(verification, ART)
    receipt = json.loads((verification / 'verify-status.json').read_text())
    check_receipt(receipt, 3)
    if receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction scripts differ')
    matches = []
    for view, level in ((0, 0), (8, 8), (16, 4)):    # the host's fixed verify views and their fill levels
        data, _ = r.rgba(verification / f'frames/intact/{view:02d}.png', 256)
        if data != decoded[f'frames/intact/{level:02d}.png']:
            raise ValueError(f'Saved-source RGBA mismatch: level {level}')
        matches.append(level)
    return status, frames, decoded, matches, gauge, spill


def ground_tile(tmp, ground, index, size):
    tile, cell = tmp / (ground + '.png'), tmp / f'{ground}-{size}.png'
    r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
    r.run('magick', '-size', size, 'tile:' + str(tile), cell)
    return cell


def boards(decoded):
    products, references = [], {}
    red = lambda data: r.recolor(data, r.COLORS['red'])[0]
    with tempfile.TemporaryDirectory(prefix='silo-review-') as tmp:
        tmp = Path(tmp)
        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1000, 640, 'SLAG SILO / STORAGE WITH A FILL GAUGE',
                       'Kiln Directorate storage building (GitHub #28) - original artwork study - no gameplay integration')
        for i, state in enumerate(STATES):
            hero = tmp / f'{state}.png'
            r.run('magick', ART / 'heroes' / state / f'{HERO}.png', '-trim', '+repage', '-resize', '340x470',
                  '-gravity', 'center', '-background', 'none', '-extent', '360x480', hero)
            r.paste(overview, hero, 10 + i*375, 67)
            r.note(overview, state.upper(), 30 + i*375, 565, 17)
            p = tmp / f'native-{state}.png'
            r.run('magick', ART / f'frames/{state}/05.png', '-resize', '50%', p)
            r.paste(overview, p, 790, 90 + 220*i)
            r.note(overview, f'native / {state}', 800, 240 + 220*i)
        r.note(overview, 'One-cell footing / riveted round drum, brass bands, ceramic dome / one tall gauge window (level 5 of 8 shown)',
               30, 597, 14)
        r.note(overview, 'Damage study: dome breached, brass band and buttress broken, cooled slag spilled. The gauge keeps working.',
               30, 622, 13)
        products.append(overview)

        gauge = ART / 'native-gauge.png'
        r.label_canvas(gauge, 1320, 1010, 'FILL GAUGE / LEVELS 0 TO 8',
                       'Native size (0.5 scale) above 3x nearest-neighbour - illustrative red ownership - ash, then concrete')
        y = 70
        for ground, index in (('ash', 0), ('concrete', 4)):
            for state in STATES:
                row = ground_tile(tmp, ground, index, '432x54')
                big = tmp / 'big.png'
                for n in LEVELS:
                    p = tmp / 'level.png'
                    r.write_png(p, red(decoded[f'frames/{state}/{n:02d}.png']), 256)
                    r.run('magick', p, '-resize', '50%', '-crop', '40x52+44+36', '+repage', p)
                    r.paste(row, p, 4 + 48*n, 1)
                r.run('magick', row, '-scale', '300%', big)
                r.paste(gauge, row, 12, y)
                r.note(gauge, f'{state} / {ground}', 460, y + 30, 14)
                r.paste(gauge, big, 12, y + 58)
                y += 234
        products.append(gauge)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 450, 'OWNERSHIP / ASH AND CONCRETE',
                       'Offline HSV color previews - native 0.5 scale, building offset (0,-14) - not PlayerColorShift')
        for row, (ground, index) in enumerate((('ash', 0), ('concrete', 4))):
            for col, (color, rgb) in enumerate(r.COLORS.items()):
                p = tmp / f'{ground}-{color}.png'
                r.write_png(p, r.recolor(decoded['frames/intact/05.png'], rgb)[0], 256)
                r.run('magick', p, '-resize', '50%', p)
                cell = ground_tile(tmp, ground, index, '192x148')
                r.paste(cell, p, 32, 10)
                r.paste(ownership, cell, 20 + 202*col, 76 + 180*row)
                r.note(ownership, f'{color} / {ground}', 25 + 202*col, 242 + 180*row)
        references['art/environment/ground.png'] = r.sha(MOD / 'art/environment/ground.png')
        products.append(ownership)

        damage = ART / 'native-damage.png'
        r.label_canvas(damage, 560, 360, 'DAMAGE / NATIVE SIZE', 'Level 5, 0.5 scale (128 px), then 2x nearest-neighbour')
        for i, state in enumerate(STATES):
            p = tmp / f'dmg-{state}.png'
            r.run('magick', ART / f'frames/{state}/05.png', '-resize', '50%', '-scale', '200%', p)
            r.paste(damage, p, 20 + i*270, 60)
            r.note(damage, state, 125 + i*270, 340, 14)
        products.append(damage)

        lineup = ART / 'family-lineup.png'
        r.label_canvas(lineup, 940, 280, 'KILN BUILDINGS / SCALE AND SILHOUETTE',
                       'Same building camera and offset - red ownership - Slag Silo is a concept')
        items = [('Flak Stack', MOD / 'art/army-expansion-v2/flak/frames/intact/04.png'),
                 ('Crucible Spire', MOD / 'art/crucible-spire/frames/intact/00.png'),
                 ('Slag Silo', ART / 'frames/intact/05.png'),
                 ('Pressure Generator', MOD / 'art/core-buildings/generator/idle.png'),
                 ('Slag Processor', MOD / 'art/core-buildings/processor/idle.png')]
        for i, (label, path) in enumerate(items):
            p = tmp / 'item.png'
            r.run('magick', path, '-crop', '256x256+0+0', '+repage', p)
            if ART not in path.parents:
                references[str(path.relative_to(MOD))] = r.sha(path)
            r.write_png(p, red(r.rgba(p, 256)[0]), 256)
            r.run('magick', p, '-resize', '50%', p)
            r.paste(lineup, p, 30 + i*180, 90)
            r.note(lineup, label, 40 + i*180, 252, 13)
        products.append(lineup)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--intentional', nargs='*', default=[],
                        help='mod-relative files expected to differ from the baseline (e.g. the roadmap doc)')
    args = parser.parse_args()
    status, frames, decoded, matches, gauge, spill = validate(args.verification_dir)
    mask_counts = {name: r.recolor(data, r.COLORS['red'])[1] for name, data in decoded.items()
                   if name.startswith('frames/')}
    baseline_doc = json.loads(args.baseline.read_text())
    baseline = baseline_doc['files']
    altered = [name for name, digest in baseline.items() if not (MOD/name).is_file() or r.sha(MOD/name) != digest]
    unexpected = [name for name in altered if name not in args.intentional]
    if unexpected:
        raise ValueError('Preexisting files changed: ' + repr(unexpected))
    products, references = boards(decoded)
    manifest = {
        'asset': 'Slag Silo', 'actor': 'FC.SILO', 'image': 'fc-silo', 'issue': 28,
        'status': 'offline static design review only (step S)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_silo.py', 'review_emplacement.py', 'provenance.py')},
        'renderer': {'engine': 'Cycles CPU', 'samples': 24, 'seed': 91},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'ortho_scale': 9.8,
                     'forward': '-Y', 'turret': None, 'frames': 'fill levels 0-8 (stages / damaged-stages)',
                     'hero_frame_size': [768, 768], 'hero_ortho_scale': 6.6,
                     'intended_footprint': 'x (1x1, tall sprite; owner decision 2026-12-29)',
                     'gauge_parts': 'fc_level 1-8 slices, fc_surface top lines, fc_ember; never touched by damage',
                     'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'damage_state_differs_at_every_level': True,
                   'native_glowing_pixels_per_level': gauge, 'largest_change_outside_gauge': spill,
                   'mask_only_recoloring': True, 'mask_pixel_counts': mask_counts,
                   'saved_source_rgba_matches_levels': matches},
        'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': True,
        'limitations': ['No in-game evidence or engine palette acceptance',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'No construction or death animation; no runtime packing',
                        'No gameplay, balance or release acceptance']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'preexisting_files_checked': len(baseline), 'changed_intentional': altered, 'runtime_changed': False},
        indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced_levels': matches, 'gauge': gauge, 'spill': spill,
                      'mask_pixels': sorted(set(mask_counts.values())),
                      'preexisting_files_unchanged': len(baseline) - len(altered), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
