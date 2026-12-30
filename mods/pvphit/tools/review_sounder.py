"""Validate the saved-source Sounding Tower static review and compose offline native-size boards.

GitHub #29 step S. Same helpers and checks as tools/review_silo.py (review_emplacement and
provenance, unchanged), adapted to a building whose 8 views are head facings 0-28 of 32:
render receipt (16 frames + 2 heroes), accepted source and renderer hashes, untrimmed alpha
margins, a head that looks clearly different at every facing at native size, a still
building below the crown, the saved scene's layer and clearance facts, no cyan, a damage
change and visible ownership at every facing, mask-only recolouring, a byte-identical
saved-source reproduction of facings 0, 8 and 16, and an unchanged preservation baseline
(files named with --intentional may differ). Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/sounding-tower'
SOURCE = MOD / 'art/source/sounding-tower/sounder.blend'
RENDERERS = ('flak_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py', 'emplacement_visuals.py',
             'sounder_visuals.py', 'army_gothic_parts.py')
STATES = ('intact', 'damaged')
FACINGS = range(0, 32, 4)
HERO = '28'
EXPECTED = {f'frames/{s}/{n:02d}.png' for s in STATES for n in FACINGS} | {f'heroes/{s}/{HERO}.png' for s in STATES}
CROWN_ROW = 62                      # native row just below the crown; everything under it is fixed
SHADE = 24                          # largest visible channel change (native size) the turning head may cast down there
HEAD_MIN = 150                      # native pixels that must change clearly between any two facings
SCENE = {'footprint': 'xx xx', 'layers_match_parents': True, 'anchors_untouched_by_damage': True, 'cyan_materials': []}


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


def visible(path):
    """Native-size frame as opacity-weighted colour, which is what shows in the game."""
    data = r.run('magick', path, '-resize', '50%', '-depth', '8', 'RGBA:-')
    return [tuple(c * data[i+3] / 255 for c in data[i:i+3]) + (data[i+3],) for i in range(0, len(data), 4)]


def changed(a, c, first, last):
    """Per-pixel largest visible channel change between two frames, over native rows first..last."""
    return [max(abs(p - q) for p, q in zip(u, v)) for u, v in zip(a[first*128:last*128], c[first*128:last*128])]


def scene_facts(directory):
    doc = json.loads((directory / 'scene-checks.json').read_text())
    facts = doc['checks']
    if doc['source_sha256'] != r.sha(SOURCE):
        raise ValueError('Scene checks belong to another source')
    if any(facts[k] != v for k, v in SCENE.items()) or facts['jaws_clear_the_crown'] < .10 \
            or facts['head_reach'] > facts['fixed_half_width']:
        raise ValueError(f'Saved scene breaks the rig contract: {facts}')
    return facts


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
    facts = scene_facts(ART)
    head, shade = {}, {}
    for s in STATES:
        shown = [visible(ART / f'frames/{s}/{n:02d}.png') for n in FACINGS]
        pairs = [(i, k) for i in range(8) for k in range(i)]
        head[s] = min(sum(v > 40 for v in changed(shown[i], shown[k], 0, CROWN_ROW)) for i, k in pairs)
        shade[s] = round(max(max(changed(shown[i], shown[k], CROWN_ROW, 128)) for i, k in pairs), 1)
        if head[s] < HEAD_MIN:
            raise ValueError(f'Two head facings look too similar: {s} {head[s]}')
        if shade[s] > SHADE:
            raise ValueError(f'Building changes below the crown while the head turns: {s} {shade[s]}')
    for name, data in decoded.items():
        if any(data[i+3] > 100 and data[i+2] > 110 and data[i+1] > 90 and data[i+2] > data[i] + 50 for i in range(0, len(data), 4)):
            raise ValueError('Cyan pixels: ' + name)
    for n in FACINGS:
        if decoded[f'frames/intact/{n:02d}.png'] == decoded[f'frames/damaged/{n:02d}.png']:
            raise ValueError(f'Damage state unchanged at facing {n}')
    verification = r.isolated_verification(verification, ART)
    receipt = json.loads((verification / 'verify-status.json').read_text())
    check_receipt(receipt, 3)
    if receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction scripts differ')
    matches = []
    for n in (0, 8, 16):
        if r.rgba(verification / f'frames/intact/{n:02d}.png', 256)[0] != decoded[f'frames/intact/{n:02d}.png']:
            raise ValueError(f'Saved-source RGBA mismatch: facing {n}')
        matches.append(n)
    if scene_facts(verification) != facts:
        raise ValueError('Saved scene facts differ')
    return status, frames, decoded, matches, facts, head, shade


def ground_tile(tmp, ground, index, size):
    tile, cell = tmp / (ground + '.png'), tmp / f'{ground}-{size}.png'
    r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
    r.run('magick', '-size', size, 'tile:' + str(tile), cell)
    return cell


def boards(decoded):
    products, references = [], {}
    red = lambda data: r.recolor(data, r.COLORS['red'])[0]
    with tempfile.TemporaryDirectory(prefix='sounder-review-') as tmp:
        tmp = Path(tmp)
        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1000, 640, 'SOUNDING TOWER / RADAR BUILDING',
                       'Kiln Directorate minimap and mid-tier building (GitHub #29) - original artwork study - no gameplay integration')
        for i, state in enumerate(STATES):
            hero = tmp / f'{state}.png'
            r.run('magick', ART / 'heroes' / state / f'{HERO}.png', '-trim', '+repage', '-resize', '340x470',
                  '-gravity', 'center', '-background', 'none', '-extent', '360x480', hero)
            r.paste(overview, hero, 10 + i*375, 67)
            r.note(overview, state.upper(), 30 + i*375, 565, 17)
            p = tmp / f'native-{state}.png'
            r.run('magick', ART / f'frames/{state}/28.png', '-resize', '50%', p)
            r.paste(overview, p, 790, 90 + 220*i)
            r.note(overview, f'native / {state}', 800, 240 + 220*i)
        r.note(overview, 'Two-cell footing / steep stone monolith, one glowing slit, two long banners / three bronze jaws around a glowing needle',
               30, 597, 14)
        r.note(overview, 'Damage study: one jaw broken off, wall breached, upper slit dark, right banner torn, one fin broken. The head still turns.',
               30, 622, 13)
        products.append(overview)

        turning = ART / 'native-head.png'
        r.label_canvas(turning, 1560, 1330, 'TURNING HEAD / 8 OF 32 FACINGS',
                       'Native size (0.5 scale) above 3x nearest-neighbour - illustrative red ownership - ash, then concrete')
        y = 70
        for ground, index in (('ash', 0), ('concrete', 4)):
            for state in STATES:
                row, big = ground_tile(tmp, ground, index, '512x72'), tmp / 'big.png'
                for i, n in enumerate(FACINGS):
                    p = tmp / 'facing.png'
                    r.write_png(p, red(decoded[f'frames/{state}/{n:02d}.png']), 256)
                    r.run('magick', p, '-resize', '50%', '-crop', '60x72+34+20', '+repage', p)
                    r.paste(row, p, 2 + 64*i, 0)
                r.run('magick', row, '-scale', '300%', big)
                r.paste(turning, row, 12, y)
                r.note(turning, f'{state} / {ground}', 540, y + 40, 14)
                r.paste(turning, big, 12, y + 78)
                y += 312
        products.append(turning)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 450, 'OWNERSHIP / ASH AND CONCRETE',
                       'Offline HSV color previews - native 0.5 scale, building offset (0,-14) - not PlayerColorShift')
        for row, (ground, index) in enumerate((('ash', 0), ('concrete', 4))):
            for col, (color, rgb) in enumerate(r.COLORS.items()):
                p = tmp / f'{ground}-{color}.png'
                r.write_png(p, r.recolor(decoded['frames/intact/28.png'], rgb)[0], 256)
                r.run('magick', p, '-resize', '50%', p)
                cell = ground_tile(tmp, ground, index, '192x148')
                r.paste(cell, p, 32, 10)
                r.paste(ownership, cell, 20 + 202*col, 76 + 180*row)
                r.note(ownership, f'{color} / {ground}', 25 + 202*col, 242 + 180*row)
        references['art/environment/ground.png'] = r.sha(MOD / 'art/environment/ground.png')
        products.append(ownership)

        damage = ART / 'native-damage.png'
        r.label_canvas(damage, 560, 360, 'DAMAGE / NATIVE SIZE', 'Facing 28, 0.5 scale (128 px), then 2x nearest-neighbour')
        for i, state in enumerate(STATES):
            p = tmp / f'dmg-{state}.png'
            r.run('magick', ART / f'frames/{state}/28.png', '-resize', '50%', '-scale', '200%', p)
            r.paste(damage, p, 20 + i*270, 60)
            r.note(damage, state, 125 + i*270, 340, 14)
        products.append(damage)

        lineup = ART / 'family-lineup.png'
        r.label_canvas(lineup, 1290, 280, 'KILN BUILDINGS / SCALE AND SILHOUETTE',
                       'Same building camera and offset - red ownership - Sounding Tower is a concept')
        items = [('Flak Stack', MOD / 'art/army-expansion-v2/flak/frames/intact/04.png'),
                 ('Crucible Spire', MOD / 'art/crucible-spire/frames/intact/00.png'),
                 ('Slag Silo', MOD / 'art/slag-silo/frames/intact/05.png'),
                 ('Sounding Tower', ART / 'frames/intact/28.png'),
                 ('Pressure Generator', MOD / 'art/core-buildings/generator/idle.png'),
                 ('Lift Deck', MOD / 'art/army-expansion-v2/liftdeck/intact/00.png'),
                 ('Dynamo Hall', MOD / 'art/dynamo-hall/dynamo/intact/00.png')]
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
    status, frames, decoded, matches, facts, head, shade = validate(args.verification_dir)
    mask_counts = {name: r.recolor(data, r.COLORS['red'])[1] for name, data in decoded.items()
                   if name.startswith('frames/')}
    baseline_doc = json.loads(args.baseline.read_text())
    baseline = baseline_doc['files']
    altered = [name for name, digest in baseline.items() if not (MOD/name).is_file() or r.sha(MOD/name) != digest]
    unexpected = [name for name in altered if name not in args.intentional]
    if unexpected:
        raise ValueError('Preexisting files changed: ' + repr(unexpected))
    if min(mask_counts.values()) < 200:
        raise ValueError('Too little ownership colour: ' + repr(mask_counts))
    products, references = boards(decoded)
    manifest = {
        'asset': 'Sounding Tower', 'actor': 'FC.SOUNDER', 'image': 'fc-sounder', 'issue': 29,
        'status': 'offline static design review only (step S)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_sounder.py', 'review_emplacement.py', 'provenance.py')},
        'renderer': {'engine': 'Cycles CPU', 'samples': 24, 'seed': 91},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'ortho_scale': 9.8,
                     'forward': '-Y', 'turret': "fc_root='turret' about its vertical axis", 'frames': 'head facings 0-28 of 32, 11.25 degrees each',
                     'hero_frame_size': [768, 768], 'hero_ortho_scale': 6.6,
                     'intended_footprint': 'xx xx (2x2, tall sprite; owner decision 2026-12-29)',
                     'layers': 'fc_layer_part turret (head) / base (everything else)',
                     'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'damage_state_differs_at_every_facing': True, 'cyan_pixels': 0,
                   'fewest_native_pixels_changed_between_facings': head, 'largest_change_below_crown': shade, 'saved_scene': facts,
                   'mask_only_recoloring': True, 'mask_pixel_counts': mask_counts,
                   'saved_source_rgba_matches_facings': matches},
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
    print(json.dumps({'validated_frames': len(frames), 'reproduced_facings': matches, 'head': head, 'shade': shade, 'scene': facts,
                      'mask_pixels': sorted(set(mask_counts.values())),
                      'preexisting_files_unchanged': len(baseline) - len(altered), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
