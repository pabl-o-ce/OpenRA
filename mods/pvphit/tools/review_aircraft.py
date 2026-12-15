"""Validate the saved-source Draft Skimmer static review and compose offline native-size boards.

Mirrors tools/review_flak.py: render receipt, source/renderer hashes through provenance,
untrimmed alpha margins, eight distinct facings, fan discs visible at every facing
(assembled differs from body-only), mask-only ownership recoloring, a byte-identical
saved-source reproduction outside the art directory (isolation guard) and an unchanged
preservation baseline outside the parallel sessions' paths. Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/aircraft/skimmer'
SOURCE = MOD / 'art/source/aircraft/skimmer.blend'
FACINGS = tuple(range(0, 32, 4))
RENDERERS = ('aircraft_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py', 'emplacement_visuals.py')
# Owned by the parallel buildings/soldiers/presentation sessions; they change independently of this work.
EXCLUDED = ('art/army-expansion/', 'art/army-expansion-animation/', 'art/army-expansion-infantry/',
            'art/source/army-expansion/', 'art/source/army-expansion-infantry/', 'docs/army-expansion',
            'tools/army_buildings_visuals.py', 'tools/flak_visuals.py', 'tools/infantry_sizing.py',
            'tools/infantry_visuals.py', 'tools/muster_animation.py', 'tools/review_army_buildings.py',
            'tools/review_flak.py', 'tools/review_infantry_sizing.py', 'tools/review_muster_animation.py',
            'tools/flak_animation.py', 'tools/review_flak_animation.py', 'tools/liftdeck',
            # Presentation/audio support session (seen changing 2026-12-03).
            'tools/build_presentation.py', 'tools/check_presentation.py', 'audio/')
# Illustrative only: Red Alert helicopters cruise at 2560 WDist; 1024 WDist = 24 px, z maps 1:1 to screen y.
ALTITUDE_PX = 2560 * 24 // 1024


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
    # Guard first: a reproduction inside the reviewed art would compare the export with itself.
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
        data, bounds = r.rgba(ART / name, 640 if name.startswith('heroes') else 128)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds}
    for facing in FACINGS:
        if decoded[f'frames/assembled/{facing:02d}.png'] == decoded[f'frames/body/{facing:02d}.png']:
            raise ValueError(f'Fan discs not visible: {facing}')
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
        data, _ = r.rgba(verification / name, 128)
        if data != decoded[name]:
            raise ValueError(f'Saved-source RGBA mismatch: {name}')
        matches.append(name)
    return status, frames, decoded, matches


def preservation(baseline_path):
    doc = json.loads(baseline_path.read_text())
    checked = {n: h for n, h in doc['files'].items() if not n.startswith(EXCLUDED)}
    altered = [n for n, h in checked.items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))
    return doc, checked


def boards(decoded):
    products, references = [], {}
    with tempfile.TemporaryDirectory(prefix='skimmer-review-') as tmp:
        tmp = Path(tmp)
        tiles = {}
        for ground, index in (('ash', 0), ('concrete', 4)):
            tiles[ground] = tmp / (ground + '.png')
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tiles[ground])
        references['art/environment/ground.png'] = r.sha(MOD / 'art/environment/ground.png')

        def native(name, color='red'):
            p = tmp / (name.replace('/', '-') + '-' + color + '.png')
            if not p.exists():
                r.write_png(p, r.recolor(decoded[name], r.COLORS[color])[0], 128)
                r.run('magick', p, '-resize', '50%', p)
            return p

        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1060, 600, 'DRAFT SKIMMER / ARMORED FAN GUNSHIP (v2)',
                       'Kiln Directorate army expansion - original artwork study - no gameplay integration')
        hero = tmp / 'hero.png'
        r.run('magick', ART / 'heroes/assembled/28.png', '-trim', '+repage', '-resize', '400x400',
              '-gravity', 'center', '-background', 'none', '-extent', '420x420', hero)
        r.paste(overview, hero, 10, 70)
        for row, state in enumerate(('assembled', 'body')):
            cell = tmp / f'cell-{row}.png'
            r.run('magick', '-size', '600x88', 'tile:' + str(tiles['ash' if row == 0 else 'concrete']), cell)
            r.paste(overview, cell, 440, 96 + row*150)
            for col, f in enumerate(FACINGS):
                r.paste(overview, native(f'frames/{state}/{f:02d}.png'), 444 + col*74, 108 + row*150)
                r.note(overview, f'{f*11.25:g}', 462 + col*74, 92 + row*150, 11)
            r.note(overview, 'BODY + FAN DISCS (as drawn in game)' if row == 0 else
                   'BODY ONLY / idle sprite; discs are the 1x4 rotor overlay', 444, 200 + row*150, 13)
        notes = ['v2 (owner restyle 2026-12-03): original grimdark-gothic armored gunship, model scale 1.25.',
                 'Bulky keel, prow wedge and crew citadel with amber lancet windows; stub wings carry the fans.',
                 'Flying buttresses, pinnacles, rivet studs, hanging banner with the faction badge.',
                 'Exhaust stacks, feed pipes, rocket pods, twin chin cannon; faction palette unchanged.',
                 'Fan housings on the body; only the flat blade discs are the 1x4 overlay. No landed pose.']
        for i, text in enumerate(notes):
            r.note(overview, text, 444, 420 + i*24, 13)
        products.append(overview)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 450, 'OWNERSHIP / ASH AND CONCRETE',
                       'Offline HSV color previews - native 0.5 scale, vehicle offset (0,-7) - not PlayerColorShift')
        for row, ground in enumerate(('ash', 'concrete')):
            for col, color in enumerate(r.COLORS):
                cell = tmp / 'own-cell.png'
                r.run('magick', '-size', '192x148', 'tile:' + str(tiles[ground]), cell)
                r.paste(cell, native('frames/assembled/04.png', color), 64, 42)
                r.paste(ownership, cell, 20 + 202*col, 76 + 180*row)
                r.note(ownership, f'{color} / {ground}', 25 + 202*col, 242 + 180*row)
        products.append(ownership)

        altitude = ART / 'native-altitude.png'
        r.label_canvas(altitude, 760, 330, 'GROUNDED AND AIRBORNE / NATIVE SIZE',
                       f'Illustrative: Red Alert helicopter CruiseAltitude 2560 = {ALTITUDE_PX} px up; '
                       'engine-style flat shadow - not a contract')
        cell = tmp / 'alt-cell.png'
        r.run('magick', '-size', '720x220', 'tile:' + str(tiles['ash']), cell)
        r.paste(altitude, cell, 20, 76)
        for i, f in enumerate((4, 12, 28)):
            sprite = native(f'frames/assembled/{f:02d}.png')
            shadow = tmp / f'shadow-{f}.png'
            r.run('magick', sprite, '-fill', 'black', '-colorize', '100', '-channel', 'A', '-evaluate',
                  'multiply', '.45', '+channel', shadow)
            x = 60 + i*240
            if i == 0:
                r.paste(altitude, sprite, x, 210)
                r.note(altitude, 'grounded', x - 10, 300, 12)
            else:
                r.paste(altitude, shadow, x, 210)
                r.paste(altitude, sprite, x, 210 - ALTITUDE_PX)
                r.note(altitude, f'airborne {f*11.25:g} deg', x - 4, 300, 12)
        products.append(altitude)

        comparison = ART / 'native-roster-comparison.png'
        r.label_canvas(comparison, 1080, 300, 'SCALE AND SILHOUETTE / NATIVE SIZE',
                       'Same world scale (26 px per BU) - red ownership - canvases bottom-aligned, illustrative')
        tank = tmp / 'tank.png'
        r.run('magick', MOD / 'art/motion/tank/body.png', '-crop', '128x128+0+0', '+repage', tank)
        turret = tmp / 'turret.png'
        r.run('magick', MOD / 'art/motion/tank/turret.png', '-crop', '128x128+0+0', '+repage', turret)
        r.run('magick', tank, turret, '-compose', 'over', '-composite', tank)
        items = [('Draft Skimmer / concept', None, 'frames/assembled/04.png', 128),
                 ('K-6 tank / live', tank, None, 128),
                 ('Cinder / accepted', MOD / 'art/directorate-expansion/cinder/intact/04.png', None, 128),
                 ('Lance / accepted', MOD / 'art/directorate-expansion/lance/intact/04.png', None, 128),
                 ('Refit Gantry / accepted', MOD / 'art/directorate-expansion/refit/intact/00.png', None, 256),
                 ('Muster Hall / accepted', MOD / 'art/army-expansion/muster/intact/00.png', None, 256)]
        x = 24
        for label, path, own, size in items:
            if own:
                p = native(own)
            else:
                p = tmp / (label.split()[0] + '.png')
                data, _ = r.rgba(path, size)
                r.write_png(p, r.recolor(data, r.COLORS['red'])[0], size)
                r.run('magick', p, '-resize', '50%', p)
                if path != tank:
                    references[str(Path(path).relative_to(MOD))] = r.sha(path)
            r.paste(comparison, p, x, 220 - size//2)
            r.note(comparison, label, x, 285, 12)
            x += max(size//2 + 70, 160)
        for name in ('art/motion/tank/body.png', 'art/motion/tank/turret.png'):
            references[name] = r.sha(MOD / name)
        products.append(comparison)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True, help='expansion_preservation baseline.json')
    args = parser.parse_args()
    status, frames, decoded, matches = validate(args.verification_dir)
    mask_counts = {name: r.recolor(data, r.COLORS['red'])[1] for name, data in decoded.items()
                   if name.startswith('frames/')}
    doc, checked = preservation(args.baseline)
    products, references = boards(decoded)
    manifest = {
        'asset': 'Draft Skimmer', 'version': 2, 'model_scale': 1.25, 'status': 'offline army-expansion aircraft artwork review only',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_aircraft.py', 'review_emplacement.py', 'provenance.py')},
        'renderer': {'engine': 'Cycles CPU', 'samples': 24, 'seed': 91},
        'contract': {'frame_size': [128, 128], 'scale': .5, 'offset': [0, -7], 'ortho_scale': 4.9,
                     'forward': '-Y', 'rotation_axis': '+Z', 'sample_source_facings': FACINGS,
                     'classic_facings': False, 'rotor_overlay': 'flat disc, 1 direction (fc_layer=rotor)',
                     'hero_frame_size': [640, 640], 'hero_source_facing': 28, 'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'eight_distinct_facings_per_state': True,
                   'fan_discs_visible_every_facing': True, 'mask_only_recoloring': True,
                   'mask_pixel_counts': mask_counts, 'saved_source_rgba_matches': matches},
        'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False,
        'limitations': ['No in-game evidence or engine palette acceptance',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'Altitude board uses Red Alert CruiseAltitude as an illustration only',
                        'No rotor, muzzle or flight animation yet; no runtime packing',
                        'No gameplay, balance or release acceptance']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'excluded_prefixes': EXCLUDED,
        'preexisting_files_checked': len(checked), 'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced_views': matches,
                      'preexisting_files_unchanged': len(checked), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
