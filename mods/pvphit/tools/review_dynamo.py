"""Validate the saved-source Dynamo Hall static review and compose offline native-size boards.

GitHub #27 step S. Mirrors tools/review_spire.py with the same unchanged review_emplacement
and provenance helpers: render receipt and dynamo-status.json sidecar, source and script
hashes accepted, untrimmed alpha margins, a damage change, a cyan winding glow that damage
reduces, mask-only ownership recoloring, the saved scene's rig facts (one rotor whose wheel
repeats every 60 degrees and is untouched by damage, nothing tall in the walkable front
row), a byte-identical saved-source reproduction outside the art directory, and an unchanged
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
ART = MOD / 'art/dynamo-hall'
SOURCE = MOD / 'art/source/dynamo-hall/dynamo.blend'
RENDERERS = {'army_buildings_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py'}
SCRIPTS = {'dynamo_visuals.py', 'army_gothic_parts.py'}
NATIVE = ('dynamo/intact/00.png', 'dynamo/damaged/00.png')
EXPECTED = {*NATIVE, 'dynamo/hero.png'}
RIG = {'roots': ['ground', 'rotor'], 'wheel_parts': 21, 'wheel_repeats_every_60_degrees': True,
       'wheel_untouched_by_damage': True, 'glow_segments': 12, 'tall_parts_in_front_row': {}}


def check_batch(directory, expected, verify):
    receipt = json.loads((directory / 'render-status.json').read_text())
    if receipt['running'] or receipt['error'] or receipt['done'] != receipt['total'] \
            or receipt['total'] != len(expected) or bool(receipt['verify']) != verify:
        raise ValueError('Incomplete render batch: ' + str(directory))
    if set(receipt['outputs']) != set(expected) \
            or {str(p.relative_to(directory)) for p in (directory / 'dynamo').rglob('*.png')} != set(expected):
        raise ValueError('Unexpected frame set: ' + str(directory))
    side = json.loads((directory / 'dynamo-status.json').read_text())
    if side['render_status_sha256'] != r.sha(directory / 'render-status.json'):
        raise ValueError('Receipt changed after the sidecar: ' + str(directory))
    if receipt['sources'] != {'dynamo': r.sha(SOURCE)} or side['sources'] != receipt['sources']:
        raise ValueError('Source changed since rendering')
    if set(receipt['scripts']) != RENDERERS or set(side['scripts']) != SCRIPTS:
        raise ValueError('Unexpected renderer dependency set')
    for name, digest in {**receipt['scripts'], **side['scripts']}.items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer changed since rendering: ' + name)
    if side['scene_checks'] != RIG:
        raise ValueError('Saved scene breaks the rig or front-row contract: ' + repr(side['scene_checks']))
    return receipt, side


def cyan_pixels(data):
    """Opaque pixels in the induction glow range (same test as review_spire.py)."""
    return sum(1 for i in range(0, len(data), 4)
               if data[i+3] > 200 and data[i+2] > 150 and data[i+1] > 120 and data[i] < 110 and data[i+2] > data[i+1] - 30)


def validate(verification):
    receipt, side = check_batch(ART, EXPECTED, False)
    frames, decoded = {}, {}
    for name in sorted(EXPECTED):
        data, bounds = r.rgba(ART / name, 640 if name.endswith('hero.png') else 256)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds}
    if decoded[NATIVE[0]] == decoded[NATIVE[1]]:
        raise ValueError('Damage state unchanged')
    glow = {n.split('/')[1]: cyan_pixels(decoded[n]) for n in NATIVE}
    if not glow['damaged'] or glow['damaged'] >= glow['intact']:
        raise ValueError(f'Winding glow missing, or not reduced by damage: {glow}')
    verification = r.isolated_verification(verification, ART)
    again, again_side = check_batch(verification, NATIVE, True)
    if again['scripts'] != receipt['scripts'] or again_side['scripts'] != side['scripts']:
        raise ValueError('Reproduction scripts differ')
    for name in NATIVE:
        if r.rgba(verification / name, 256)[0] != decoded[name]:
            raise ValueError('Saved-source RGBA mismatch: ' + name)
    return receipt, side, frames, decoded, glow


def boards(decoded):
    products, references = [], {}
    with tempfile.TemporaryDirectory(prefix='dynamo-review-') as tmp:
        tmp = Path(tmp)

        def native(data, color, path, zoom=1):
            r.write_png(path, r.recolor(data, r.COLORS[color])[0], 256)
            r.run('magick', path, '-resize', '50%', '-scale', f'{zoom*100}%', path)
            return path

        design = ART / 'design-review.png'
        r.label_canvas(design, 1000, 640, 'DYNAMO HALL / ADVANCED GENERATOR',
                       'Kiln Directorate +200 power building (GitHub #27) - original artwork study - no gameplay integration')
        hero = tmp / 'hero.png'
        r.run('magick', ART / 'dynamo/hero.png', '-trim', '+repage', '-resize', '620x470', '-gravity', 'center',
              '-background', 'none', '-extent', '640x480', hero)
        r.paste(design, hero, 10, 70)
        for row, name in enumerate(NATIVE):
            state = name.split('/')[1]
            r.paste(design, native(decoded[name], 'red', tmp / 'native.png', 2), 700, 60 + 245*row)
            r.note(design, f'{state} / 2x native', 760, 295 + 245*row)
        r.note(design, 'Upright brass rotor in a cyan winding ring / buttressed piers / vaulted machine hall / open front apron',
               30, 588, 14)
        r.note(design, 'Damage study: right windings dark, pier spike down, roof breached, banner torn, shield bent. No animation.',
               30, 614, 13)
        products.append(design)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 450, 'OWNERSHIP / ASH AND CONCRETE',
                       'Offline HSV color previews - native 0.5 scale, building offset (0,-14) - not PlayerColorShift')
        for row, (ground, index) in enumerate((('ash', 0), ('concrete', 4))):
            tile = tmp / (ground + '.png')
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            for col, color in enumerate(r.COLORS):
                cell = tmp / 'cell.png'
                r.run('magick', '-size', '192x148', 'tile:' + str(tile), cell)
                r.paste(cell, native(decoded[NATIVE[0]], color, tmp / 'sample.png'), 32, 10)
                r.paste(ownership, cell, 20 + 202*col, 76 + 180*row)
                r.note(ownership, f'{color} / {ground}', 25 + 202*col, 242 + 180*row)
        references['art/environment/ground.png'] = r.sha(MOD / 'art/environment/ground.png')
        products.append(ownership)

        damage = ART / 'native-damage.png'
        r.label_canvas(damage, 560, 360, 'DAMAGE / NATIVE SIZE', 'Intact and damaged frames at 0.5 scale (128 px), then 2x nearest-neighbour')
        for i, name in enumerate(NATIVE):
            r.paste(damage, native(decoded[name], 'red', tmp / 'damage.png', 2), 20 + i*270, 60)
            r.note(damage, name.split('/')[1], 125 + i*270, 340, 14)
        products.append(damage)

        lineup = ART / 'family-lineup.png'
        r.label_canvas(lineup, 900, 280, 'KILN BUILDINGS / SCALE AND SILHOUETTE',
                       'Native size, same building camera and offset - red ownership - Dynamo Hall is a concept')
        items = [('Pressure Generator', MOD / 'art/core-buildings/generator/idle.png'), ('Dynamo Hall', ART / NATIVE[0]),
                 ('Muster Hall', MOD / 'art/army-expansion-v2/muster/intact/00.png'),
                 ('Induction Laboratory', MOD / 'art/directorate-expansion-v2/laboratory/intact/00.png'),
                 ('Slag Processor', MOD / 'art/core-buildings/processor/idle.png')]
        for i, (label, path) in enumerate(items):
            p = tmp / 'item.png'
            r.run('magick', path, '-crop', '256x256+0+0', '+repage', p)
            if ART not in path.parents:
                references[str(path.relative_to(MOD))] = r.sha(path)
            r.paste(lineup, native(r.rgba(p, 256)[0], 'red', p), 25 + i*174, 90)
            r.note(lineup, label, 35 + i*174, 246, 13)
        products.append(lineup)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--intentional', nargs='*', default=[],
                        help='mod-relative files expected to differ from the baseline (e.g. the roadmap doc)')
    args = parser.parse_args()
    receipt, side, frames, decoded, glow = validate(args.verification_dir)
    masks = {name: r.recolor(decoded[name], r.COLORS['red'])[1] for name in NATIVE}
    baseline_doc = json.loads(args.baseline.read_text())
    baseline = baseline_doc['files']
    altered = [name for name, digest in baseline.items() if not (MOD/name).is_file() or r.sha(MOD/name) != digest]
    unexpected = [name for name in altered if name not in args.intentional]
    if unexpected:
        raise ValueError('Preexisting files changed: ' + repr(unexpected))
    products, references = boards(decoded)
    manifest = {
        'asset': 'Dynamo Hall', 'actor': 'FC.DYNAMO', 'image': 'fc-dynamo', 'issue': 27,
        'status': 'offline static design review only (step S)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': receipt['sources']['dynamo'],
        'renderer_scripts': {**receipt['scripts'], **side['scripts']}, 'blender': receipt['blender'],
        'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_dynamo.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'ortho_scale': 9.8, 'forward': '-Y',
                     'views': [0], 'hero_frame_size': [640, 640],
                     'intended_footprint': 'xxx xxx === (owner decision 2026-12-29)',
                     'rotor': "fc_root='rotor', spins about local Y, repeats every 60 degrees",
                     'glow_parts': 'fc_glow winding segments, fc_coil 0-11', 'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'damage_state_differs': True, 'winding_glow_pixels': glow,
                   'mask_only_recoloring': True, 'mask_pixel_counts': masks, 'saved_scene': side['scene_checks'],
                   'saved_source_rgba_matches': list(NATIVE)},
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['No in-game evidence or engine palette acceptance',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'No animation, construction or death; no runtime packing', 'No gameplay or release acceptance']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_excluded_prefixes': baseline_doc.get('excluded_prefixes', []),
        'preexisting_files_checked': len(baseline), 'changed_intentional': altered, 'runtime_changed': False},
        indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced': list(NATIVE), 'glow': glow, 'mask_pixels': masks,
                      'preexisting_files_unchanged': len(baseline) - len(altered), 'intentional_changes': altered,
                      'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
