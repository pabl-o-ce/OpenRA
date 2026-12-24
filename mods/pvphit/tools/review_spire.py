"""Validate the saved-source Crucible Spire static review and compose offline native-size boards.

GitHub #22 step S. Mirrors tools/review_flak.py with the same unchanged review_emplacement
and provenance helpers, adapted to a turretless tower (one view, no aiming directions):
render receipt (2 frames + 2 heroes), source and renderer hashes accepted, untrimmed
alpha margins, a damage change, a visible cyan induction glow in both states, mask-only
ownership recoloring, a byte-identical saved-source reproduction outside the art
directory, and an unchanged preservation baseline (files named with --intentional may
differ). Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/crucible-spire'
SOURCE = MOD / 'art/source/crucible-spire/spire.blend'
RENDERERS = ('flak_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py', 'emplacement_visuals.py',
             'spire_visuals.py', 'army_gothic_parts.py', 'army_gothic_parts_b.py')
EXPECTED = {'frames/intact/00.png', 'frames/damaged/00.png', 'heroes/intact/28.png', 'heroes/damaged/28.png'}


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


def cyan_pixels(data):
    """Opaque pixels in the induction glow range (bright, blue-green, distinct from the green mask)."""
    return sum(1 for i in range(0, len(data), 4)
               if data[i+3] > 200 and data[i+2] > 150 and data[i+1] > 120 and data[i] < 110 and data[i+2] > data[i+1] - 30)


def validate(verification):
    status = json.loads((ART / 'review-status.json').read_text())
    check_receipt(status, 4)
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
    if decoded['frames/intact/00.png'] == decoded['frames/damaged/00.png']:
        raise ValueError('Damage state unchanged')
    glow = {s: cyan_pixels(decoded[f'frames/{s}/00.png']) for s in ('intact', 'damaged')}
    if not glow['intact'] or not glow['damaged'] or glow['damaged'] >= glow['intact']:
        raise ValueError(f'Induction glow missing, or not reduced by damage: {glow}')
    verification = r.isolated_verification(verification, ART)
    receipt = json.loads((verification / 'verify-status.json').read_text())
    check_receipt(receipt, 3)
    if receipt['source_sha256'] != status['source_sha256'] or receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction source/scripts differ')
    matches = []
    for f in (0, 8, 16):    # the host's fixed verify views; the tower has no turret, so all equal frame 00
        data, _ = r.rgba(verification / f'frames/intact/{f:02d}.png', 256)
        if data != decoded['frames/intact/00.png']:
            raise ValueError(f'Saved-source RGBA mismatch: verify view {f:02d}')
        matches.append(f'frames/intact/{f:02d}.png')
    return status, frames, decoded, matches, glow


def boards(decoded):
    products, references = [], {}
    with tempfile.TemporaryDirectory(prefix='spire-review-') as tmp:
        tmp = Path(tmp)
        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1000, 640, 'CRUCIBLE SPIRE / ANTI-ARMOR INDUCTION TOWER',
                       'Kiln Directorate heavy ground defense (GitHub #22) - original artwork study - no gameplay integration')
        for i, state in enumerate(('intact', 'damaged')):
            hero = tmp / f'{state}.png'
            r.run('magick', ART / 'heroes' / state / '28.png', '-trim', '+repage', '-resize', '340x470',
                  '-gravity', 'center', '-background', 'none', '-extent', '360x480', hero)
            r.paste(overview, hero, 10 + i*375, 67)
            r.note(overview, state.upper(), 30 + i*375, 565, 17)
        for row, state in enumerate(('intact', 'damaged')):
            p = tmp / f'native-{state}.png'
            r.run('magick', ART / 'frames' / state / '00.png', '-resize', '50%', p)
            r.paste(overview, p, 790, 90 + 220*row)
            r.note(overview, f'native / {state}', 800, 240 + 220*row)
        r.note(overview, 'One-cell footing / tall ceramic tower / caged cyan induction core and arc emitter, no turret', 30, 597, 14)
        r.note(overview, 'Damage study: right lancet dark, crown rib and prong lost, banner torn, shield bent, scorch. No animation.',
               30, 622, 13)
        products.append(overview)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 450, 'OWNERSHIP / ASH AND CONCRETE',
                       'Offline HSV color previews - native 0.5 scale, building offset (0,-14) - not PlayerColorShift')
        for row, (ground, index) in enumerate((('ash', 0), ('concrete', 4))):
            tile = tmp / (ground + '.png')
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            for col, (color, rgb) in enumerate(r.COLORS.items()):
                raw, _ = r.recolor(decoded['frames/intact/00.png'], rgb)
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

        damage = ART / 'native-damage.png'
        r.label_canvas(damage, 560, 360, 'DAMAGE / NATIVE SIZE',
                       'Intact and damaged frames at 0.5 scale (128 px), then 2x nearest-neighbour')
        for i, state in enumerate(('intact', 'damaged')):
            p = tmp / f'dmg-{state}.png'
            r.run('magick', ART / 'frames' / state / '00.png', '-resize', '50%', '-scale', '200%', p)
            r.paste(damage, p, 20 + i*270, 60)
            r.note(damage, state, 125 + i*270, 340, 14)
        products.append(damage)

        lineup = ART / 'family-lineup.png'
        r.label_canvas(lineup, 760, 280, 'KILN DEFENSES / SCALE AND SILHOUETTE',
                       'Same building camera and offset - red ownership - Spire and Flak Stack target one cell')
        items = [('Gatewatch / live', MOD / 'art/emplacements/gatewatch-runtime/idle.png',
                  MOD / 'art/emplacements/gatewatch-runtime/turret.png'),
                 ('Flak Stack v2 / accepted', MOD / 'art/army-expansion-v2/flak/frames/intact/04.png', None),
                 ('Crucible Spire / concept', ART / 'frames/intact/00.png', None),
                 ('Generator / live', MOD / 'art/core-buildings/generator/idle.png', None)]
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
            r.paste(lineup, p, 30 + i*180, 90)
            r.note(lineup, label, 30 + i*180, 252, 13)
        products.append(lineup)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--intentional', nargs='*', default=[],
                        help='mod-relative files expected to differ from the baseline (e.g. the roadmap doc)')
    args = parser.parse_args()
    status, frames, decoded, matches, glow = validate(args.verification_dir)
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
        'asset': 'Crucible Spire', 'actor': 'FC.SPIRE', 'image': 'fc-spire', 'issue': 22,
        'status': 'offline static design review only (step S)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_spire.py', 'review_emplacement.py', 'provenance.py')},
        'renderer': {'engine': 'Cycles CPU', 'samples': 24, 'seed': 91},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'ortho_scale': 9.8,
                     'forward': '-Y', 'turret': None, 'views': [0], 'foundation': 'fixed',
                     'hero_frame_size': [768, 768], 'hero_ortho_scale': 6.6,
                     'intended_footprint': 'x (1x1, tall sprite; owner decision 2026-12-24)',
                     'glow_parts': 'fc_glow (induction core, lancet glass, emitter bead) for the step A charge',
                     'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'damage_state_differs': True,
                   'induction_glow_pixels': glow, 'mask_only_recoloring': True,
                   'mask_pixel_counts': mask_counts, 'saved_source_rgba_matches': matches},
        'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': True,
        'limitations': ['No in-game evidence or engine palette acceptance',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'No charge, discharge, construction or death animation; no arc effect; no runtime packing',
                        'No gameplay, balance or release acceptance']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_excluded_prefixes': baseline_doc.get('excluded_prefixes', []),
        'preexisting_files_checked': len(baseline), 'changed_intentional': altered, 'runtime_changed': False},
        indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced_views': matches, 'glow': glow,
                      'mask_pixels': mask_counts, 'preexisting_files_unchanged': len(baseline) - len(altered),
                      'intentional_changes': altered, 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
