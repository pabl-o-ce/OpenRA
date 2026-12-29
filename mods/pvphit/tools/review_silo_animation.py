"""Validate the Slag Silo animation (GitHub #28, gate A) and write native boards and GIFs.

Run after tools/silo_animation.py render --mode sprites (into art/slag-silo-animation) and
--mode verify (into an isolated directory). Helpers: tools/review_emplacement.py, tools/provenance.py
and glowing() from tools/review_silo.py, all unchanged. Checks:
  - receipt complete; animated source hash; static source = the S-accepted source; every renderer
    accepted by provenance and the scripts shared with S identical to the S manifest
  - exact inventory (stages 9, damaged-stages 9, make 12); untrimmed margins
  - all 18 gauge frames pixel-identical to the S-accepted frames
  - make: no held frames; the opaque area never shrinks before the dome arrives; no glow or ember in
    the gauge before the last frame; the last frame is pixel-identical to stages 0
  - mask-only ownership recolouring; every frame pixel-identical in the isolated reproduction;
    preservation baseline (files named with --intentional may differ)
GIFs at native 1x and 2x nearest, on ash: build-up with the jump to a half-full gauge, sell (the
build-up backwards), and the gauge filling and emptying, intact and damaged. Nothing is packed or wired.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r
import review_silo as rs

MOD = r.MOD
ART = MOD / 'art/slag-silo-animation'
S_ART = rs.ART
SOURCE = MOD / 'art/source/slag-silo/silo-animated.blend'
STATIC = rs.SOURCE
LAYERS = {'stages': 9, 'damaged-stages': 9, 'make': 12}
TICK_MS = {'make': 100}
RENDERERS = set(rs.RENDERERS) | {'flak_animation.py', 'silo_animation.py'}
S_FRAMES = {'stages': 'intact', 'damaged-stages': 'damaged'}
DOME_ARRIVES = 7                    # make frame
TEAM_FROM = 6                       # first make frame with ownership parts
HALF = 4                            # fill level used in the GIFs after build-up


def rel(layer, step):
    return f'frames/{layer}/00/{step:02d}.png'


def check_receipt(status, s_manifest):
    total = sum(LAYERS.values())
    if status.get('running') or status.get('error') or status.get('done') != total or status.get('total') != total:
        raise ValueError('Render batch incomplete')
    if status['source_sha256'] != r.sha(SOURCE):
        raise ValueError('Animated source changed since rendering')
    if status['static_source_sha256'] != r.sha(STATIC) or status['static_source_sha256'] != s_manifest['source_sha256']:
        raise ValueError('Static source is not the S-accepted one')
    if set(status['scripts']) != RENDERERS:
        raise ValueError('Unexpected renderer dependency set: ' + repr(set(status['scripts']) ^ RENDERERS))
    for name, digest in status['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer changed since rendering: ' + name)
    for name, digest in s_manifest['renderer_scripts'].items():
        if not provenance.same_tool(name, status['scripts'][name], digest):
            raise ValueError('Script differs from the S-accepted render: ' + name)
    if {k: v[1] for k, v in status['layers'].items()} != LAYERS or status['tick_ms'] != TICK_MS:
        raise ValueError('Layer table differs')


def ember(data):
    """Dull-red lit pixels at the foot of the gauge opening."""
    x0, y0, x1, y1 = rs.WINDOW
    return sum(1 for y in range(y0 + 28, y1) for x in range(x0 + 5, x1 - 5)
               if data[(y * 256 + x) * 4] > 90 and data[(y * 256 + x) * 4 + 1] < 60)


def validate(verification):
    s_manifest = json.loads((S_ART / 'export-manifest.json').read_text())
    status = json.loads((ART / 'sprites-status.json').read_text())
    check_receipt(status, s_manifest)
    expected = {rel(layer, k) for layer, n in LAYERS.items() for k in range(n)}
    if set(status['outputs']) != expected:
        raise ValueError('Unexpected render receipt')
    found = {str(p.relative_to(ART)) for p in (ART / 'frames').rglob('*.png')}
    if found != expected:
        raise ValueError('Unexpected frame files: ' + repr(found ^ expected))
    decoded, frames = {}, {}
    for name in sorted(expected):
        data, bounds = r.rgba(ART / name, 256)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds, 'opaque_px': sum(1 for v in data[3::4] if v > 128)}
    for layer, state in S_FRAMES.items():
        for n in range(LAYERS[layer]):
            accepted = f'frames/{state}/{n:02d}.png'
            if r.sha(S_ART / accepted) != s_manifest['frames'][accepted]['sha256']:
                raise ValueError('S frame is not the accepted one: ' + accepted)
            if frames[rel(layer, n)]['rgba_sha256'] != s_manifest['frames'][accepted]['rgba_sha256']:
                raise ValueError(f'Gauge frame differs from step S: {layer} {n}')
    make = [rel('make', k) for k in range(LAYERS['make'])]
    for x, y in zip(make, make[1:]):
        if decoded[x] == decoded[y]:
            raise ValueError(f'Held frame: {x} == {y}')
    area = [frames[name]['opaque_px'] for name in make]
    if any(y < x for x, y in zip(area[:DOME_ARRIVES], area[1:DOME_ARRIVES])):
        raise ValueError(f'Make shrinks before the dome arrives: {area}')
    lit = [rs.glowing(ART / name) + (ember(decoded[name]) if k >= TEAM_FROM else 0) for k, name in enumerate(make)]
    if any(lit[:-1]) or not lit[-1]:
        raise ValueError(f'Gauge must light only in the last make frame: {lit}')
    if decoded[make[-1]] != decoded[rel('stages', 0)]:
        raise ValueError('Last make frame is not fill level 0')
    receipt = json.loads((r.isolated_verification(verification, ART) / 'verify-status.json').read_text())
    check_receipt(receipt, s_manifest)
    if receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction scripts differ')
    for name in sorted(expected):
        if r.rgba(verification / name, 256)[0] != decoded[name]:
            raise ValueError('Reproduction RGBA mismatch: ' + name)
    return status, frames, decoded, area, lit


def boards(decoded):
    products, references = [], {'art/environment/ground.png': r.sha(MOD / 'art/environment/ground.png')}
    with tempfile.TemporaryDirectory(prefix='silo-anim-review-') as tmp:
        tmp = Path(tmp)
        tile = tmp / 'ash.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)

        def native(name, zoom):
            p = tmp / f'{zoom}-{name.replace("/", "-")}'
            if not p.exists():
                r.run('magick', '-size', '128x128', 'tile:' + str(tile), '(', ART / name, '-resize', '50%', ')',
                      '-compose', 'over', '-composite', '-filter', 'point', '-resize', f'{zoom*100}%', p)
            return p

        strip = ART / 'native-layers.png'
        r.label_canvas(strip, 20 + 12*92, 70 + 3*150, 'SLAG SILO / ANIMATION LAYERS',
                       'Rows: fill levels 0-8, damaged fill levels 0-8, make (100 ms) - 2x nearest-neighbour, cropped')
        for row, (layer, count) in enumerate(LAYERS.items()):
            for k in range(count):
                p = tmp / f'crop-{layer}-{k}.png'
                r.run('magick', native(rel(layer, k), 2), '-crop', '88x124+84+54', '+repage', p)
                r.paste(strip, p, 20 + 92*k, 66 + 150*row)
            r.note(strip, layer, 22, 205 + 150*row, 12)
        products.append(strip)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 270, 'OWNERSHIP / DOME COMING DOWN',
                       'Offline HSV colour previews of make frame 8 - native 0.5 scale - not PlayerColorShift')
        for col, (color, rgb) in enumerate(r.COLORS.items()):
            p, cell = tmp / f'own-{color}.png', tmp / f'own-cell-{color}.png'
            r.write_png(p, r.recolor(decoded[rel('make', 8)], rgb)[0], 256)
            r.run('magick', '-size', '192x170', 'tile:' + str(tile), '(', p, '-resize', '50%', ')',
                  '-gravity', 'center', '-compose', 'over', '-composite', cell)
            r.paste(ownership, cell, 20 + 202*col, 70)
            r.note(ownership, color, 25 + 202*col, 260)
        products.append(ownership)

        ground = tmp / 'ground.png'
        r.run('magick', '-size', '128x128', 'tile:' + str(tile), ground)
        make = [(rel('make', k), 100) for k in range(LAYERS['make'])]
        sweep = lambda layer: ([(rel(layer, 0), 800)] + [(rel(layer, n), 250) for n in range(1, 8)]
                               + [(rel(layer, 8), 800)] + [(rel(layer, n), 250) for n in range(7, 0, -1)])
        plans = {'native-make.gif': [(None, 400)] + make + [(rel('stages', HALF), 1500)],
                 'native-sell.gif': [(rel('stages', HALF), 1000)] + make[::-1] + [(None, 600)],
                 'native-fill.gif': sweep('stages'),
                 'native-damaged-fill.gif': sweep('damaged-stages')}
        for name, plan in plans.items():
            for zoom in (1, 2):
                out = ART / (name if zoom == 1 else name.replace('.gif', '-2x.gif'))
                bare = tmp / f'ground-{zoom}.png'
                r.run('magick', ground, '-filter', 'point', '-resize', f'{zoom*100}%', bare)
                args = ['magick', '-loop', '0']
                for frame, ms in plan:
                    args += ['-delay', str(ms // 10), native(frame, zoom) if frame else bare]
                r.run(*args, out)
                products.append(out)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--intentional', nargs='*', default=[])
    args = parser.parse_args()
    status, frames, decoded, area, lit = validate(args.verification_dir)
    owned = [rel(layer, k) for layer, n in LAYERS.items() for k in range(n) if layer != 'make' or k >= TEAM_FROM]
    mask = {name: r.recolor(decoded[name], r.COLORS['red'])[1] for name in owned}
    doc = json.loads(args.baseline.read_text())
    altered = [n for n, h in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    unexpected = [n for n in altered if n not in args.intentional]
    if unexpected:
        raise ValueError('Preexisting files changed: ' + repr(unexpected))
    products, references = boards(decoded)
    manifest = {
        'asset': 'Slag Silo animation', 'actor': 'FC.SILO', 'image': 'fc-silo', 'issue': 28,
        'status': 'offline animation review only (gate A)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'static_source': str(STATIC.relative_to(MOD)), 'static_source_sha256': status['static_source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_silo_animation.py', 'review_silo.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'facings': 1,
                     'layers': LAYERS, 'tick_ms': TICK_MS,
                     'engine': {'stages': 'WithResourceLevelSpriteBody, frame = fill level of the player storage',
                                'make': 'WithMakeAnimation, then straight to the current fill level'},
                     'runtime_sequence': None},
        'frames': frames, 'products': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'static_source_is_s_accepted': True, 'gauge_frames_identical_to_s': True, 'no_held_make_frames': True,
                   'make_opaque_px': area, 'make_gauge_lit_px': lit, 'make_ends_on_level_0': True,
                   'mask_pixel_counts': mask, 'mask_only_recoloring': True, 'reproduction_rgba_identical': True},
        'runtime_changed': False, 'in_game_verified': False}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline), 'baseline_commit': doc.get('base_commit'),
        'preexisting_files_checked': len(doc['files']), 'changed_intentional': altered, 'runtime_changed': False},
        indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'make_opaque_px': area, 'make_gauge_lit_px': lit,
                      'mask_pixels': [min(mask.values()), max(mask.values())], 'intentional_changes': altered,
                      'products': [p.name for p in products]}))


if __name__ == '__main__':
    main()
