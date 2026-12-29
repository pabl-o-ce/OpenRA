"""Validate the Dynamo Hall animation (GitHub #27, step A) and write native boards and GIFs.

Run after tools/dynamo_animation.py render (into art/dynamo-hall-animation) and a second render
into an isolated directory. Uses the unchanged review_emplacement and provenance helpers. Checks:
  - complete receipt and sidecar; animated source hash; static source = the S-accepted one; every
    script accepted by provenance and shared scripts identical to the S manifest
  - exact inventory (idle 16, damaged-idle 16, make 12); untrimmed margins; no held frames
  - wheel motion read from the saved source: idle steps even, damaged steps uneven and never
    backward, both loops close on the wheel's 60-degree symmetry
  - windings: constant total in idle, dimmer when damaged; in make they light in order at the end
  - idle pixels outside the rotor and lamp areas stay stable (no render shimmer)
  - make reaches full size, then lights up; its last frame is byte-identical to idle frame 0
  - mask-only ownership recolouring; every frame reproduced byte-identically; preservation baseline
GIFs at native 1x and 2x on ash. Nothing is packed or wired.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/dynamo-hall-animation'
S_ART = MOD / 'art/dynamo-hall'
SOURCE = MOD / 'art/source/dynamo-hall/dynamo-animated.blend'
STATIC = MOD / 'art/source/dynamo-hall/dynamo.blend'
LAYERS = {'idle': 16, 'damaged-idle': 16, 'make': 12}
TICK_MS = {'idle': 80, 'damaged-idle': 80, 'make': 160}
HOST_SCRIPTS = {'muster_animation.py', 'refine_visuals.py'}
SCRIPTS = HOST_SCRIPTS | {'dynamo_animation.py', 'dynamo_visuals.py', 'army_gothic_parts.py'}
DARK = (0, 1, 10, 11)                       # windings lost to damage in the accepted static design
SHIMMER = 12                                # largest allowed channel change outside the moving areas
# Moving areas in 256 px frame coordinates (x0, y0, x1, y1): stator with its light spill, lamp row.
MOVING = ((50, 60, 146, 150), (54, 140, 142, 158))


def rel(layer, step):
    return f'frames/{layer}/00/{step:02d}.png'


EXPECTED = {rel(layer, k) for layer, n in LAYERS.items() for k in range(n)}


def check_batch(directory, s_manifest):
    status = json.loads((directory / 'render-status.json').read_text())
    side = json.loads((directory / 'dynamo-status.json').read_text())
    if status['running'] or status['error'] or status['samples'] or status['done'] != status['total'] \
            or set(status['outputs']) != EXPECTED:
        raise ValueError('Render batch incomplete: ' + str(directory))
    if {str(p.relative_to(directory)) for p in (directory / 'frames').rglob('*.png')} != EXPECTED:
        raise ValueError('Unexpected frame files: ' + str(directory))
    if side['render_status_sha256'] != r.sha(directory / 'render-status.json'):
        raise ValueError('Receipt changed after the sidecar: ' + str(directory))
    if not status['source_sha256'] == side['animated_source_sha256'] == r.sha(SOURCE):
        raise ValueError('Animated source changed since rendering')
    if not status['static_source_sha256'] == r.sha(STATIC) == s_manifest['source_sha256']:
        raise ValueError('Static source is not the S-accepted one')
    if set(status['scripts']) != HOST_SCRIPTS or set(side['scripts']) != SCRIPTS:
        raise ValueError('Unexpected script set')
    for name, digest in {**status['scripts'], **side['scripts']}.items():
        if not provenance.accepted(name, digest):
            raise ValueError('Script changed since rendering: ' + name)
        accepted = s_manifest['renderer_scripts'].get(name)
        if accepted and not provenance.same_tool(name, digest, accepted):
            raise ValueError('Script differs from the S-accepted render: ' + name)
    if {k: len(v) for k, v in status['layers'].items()} != LAYERS or status['tick_ms'] != TICK_MS:
        raise ValueError('Layer table differs')
    return status, side


def check_motion(motion):
    angles = {k: [row['angle'] for row in rows] for k, rows in motion.items()}
    steps = {}
    for layer in ('idle', 'damaged-idle'):
        seq = angles[layer]
        steps[layer] = [round(b - a, 2) for a, b in zip(seq, seq[1:] + [120])]    # 120 = two wheel symmetries
        if min(steps[layer]) <= 0:
            raise ValueError(f'{layer} wheel stops or turns backward: {steps[layer]}')
    if max(steps['idle']) - min(steps['idle']) > .02:
        raise ValueError(f'Idle wheel is not steady: {steps["idle"]}')
    if len(set(steps['damaged-idle'])) < 5 or any(angles['make']):
        raise ValueError('Damaged wheel is not uneven, or the wheel turns during construction')
    total = {k: [round(sum(row['coils']), 3) for row in rows] for k, rows in motion.items()}
    if max(total['idle']) - min(total['idle']) > .01:
        raise ValueError(f'Idle winding total is not constant: {total["idle"]}')
    working = [sum(v for c, v in enumerate(row['coils']) if c not in DARK) for row in motion['damaged-idle']]
    if max(working) >= min(total['idle']):
        raise ValueError('Damaged windings are not dimmer')
    lit = [sum(1 for v in row['coils'] if v) for row in motion['make']]
    if lit != [0] * 8 + [4, 8, 12, 12]:
        raise ValueError(f'Windings do not light in order: {lit}')
    return {'wheel_steps_degrees': steps, 'idle_winding_total': total['idle'][0], 'make_windings_lit': lit}


def shimmer(frames):
    """Largest channel change between idle frames outside the moving areas."""
    worst, where = 0, None
    still = [y * 256 + x for y in range(256) for x in range(256)
             if not any(x0 <= x < x1 and y0 <= y < y1 for x0, y0, x1, y1 in MOVING)]
    first = frames[0]
    for data in frames[1:]:
        for i in still:
            p = i * 4
            if data[p:p+4] != first[p:p+4]:
                d = max(abs(data[p+c] - first[p+c]) for c in range(4))
                if d > worst:
                    worst, where = d, (i % 256, i // 256)
    if worst > SHIMMER:
        raise ValueError(f'Idle shimmer {worst} at {where} outside the moving areas')
    return worst


def validate(verification):
    s_manifest = json.loads((S_ART / 'export-manifest.json').read_text())
    status, side = check_batch(ART, s_manifest)
    motion = check_motion(side['motion'])
    decoded, frames = {}, {}
    for name in sorted(EXPECTED):
        data, bounds = r.rgba(ART / name, 256)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds, 'opaque_px': sum(1 for a in data[3::4] if a > 128)}
    for layer, n in LAYERS.items():
        ring = [rel(layer, k) for k in range(n)]
        for a, b in zip(ring, ring[1:] + (ring[:1] if layer != 'make' else [])):
            if decoded[a] == decoded[b]:
                raise ValueError(f'Held frame: {a} == {b}')
    if decoded[rel('make', 11)] != decoded[rel('idle', 0)]:
        raise ValueError('Construction does not end on idle frame 0')
    area = [frames[rel('make', k)]['opaque_px'] for k in range(12)]
    if any(b < a - 4 for a, b in zip(area, area[1:])) or len(set(area[8:])) != 1:
        raise ValueError(f'Construction shrinks, or still grows after step 8: {area}')
    still = shimmer([decoded[rel('idle', k)] for k in range(16)])
    verification = r.isolated_verification(verification, ART)
    again, again_side = check_batch(verification, s_manifest)
    if again['scripts'] != status['scripts'] or again_side['scripts'] != side['scripts'] \
            or again_side['motion'] != side['motion']:
        raise ValueError('Reproduction inputs differ')
    for name in sorted(EXPECTED):
        if r.rgba(verification / name, 256)[0] != decoded[name]:
            raise ValueError('Reproduction RGBA mismatch: ' + name)
    return status, side, frames, decoded, {**motion, 'make_opaque_px': area, 'idle_still_area_max_change': still}


def boards(decoded):
    products, references = [], {'art/environment/ground.png': r.sha(MOD / 'art/environment/ground.png')}
    with tempfile.TemporaryDirectory(prefix='dynamo-anim-review-') as tmp:
        tmp = Path(tmp)
        tile = tmp / 'ash.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)

        def native(name, zoom=1):
            """Red-owned frame on ash at native size (times zoom, nearest neighbour)."""
            p = tmp / f'{zoom}-{name.replace("/", "-")}'
            if not p.exists():
                raw = tmp / 'raw.png'
                data = decoded[name]
                has_mask = any(data[i+3] and data[i+1] > data[i] * 2 and data[i+1] > data[i+2] * 2
                               for i in range(0, len(data), 4))
                r.write_png(raw, r.recolor(data, r.COLORS['red'])[0] if has_mask else data, 256)
                r.run('magick', '-size', '128x128', 'tile:' + str(tile), '(', raw, '-resize', '50%', ')',
                      '-compose', 'over', '-composite', '-filter', 'point', '-resize', f'{zoom*100}%', p)
            return p

        strip = ART / 'native-layers.png'
        r.label_canvas(strip, 20 + 8*92, 66 + 6*106, 'DYNAMO HALL / ANIMATION LAYERS AT NATIVE SIZE',
                       'idle and damaged idle: 16 frames, 80 ms / make: 12 frames, 160 ms - red ownership')
        row = 0
        for layer, n in LAYERS.items():
            for k in range(n):
                p = tmp / 'crop.png'
                r.run('magick', native(rel(layer, k)), '-crop', '86x84+21+26', '+repage', p)
                r.paste(strip, p, 20 + 92*(k % 8), 66 + 106*(row + k // 8))
            r.note(strip, layer, 22, 164 + 106*row, 12)
            row += 2
        products.append(strip)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 250, 'OWNERSHIP / RUNNING AND DAMAGED',
                       'Offline HSV colour previews - native 0.5 scale - not PlayerColorShift')
        for col, (color, rgb) in enumerate(r.COLORS.items()):
            for half, layer in enumerate(('idle', 'damaged-idle')):
                p = tmp / 'own.png'
                r.write_png(p, r.recolor(decoded[rel(layer, 6)], rgb)[0], 256)
                cell = tmp / 'cell.png'
                r.run('magick', '-size', '128x128', 'tile:' + str(tile), '(', p, '-resize', '50%', ')',
                      '-compose', 'over', '-composite', '-crop', '94x110+17+12', '+repage', cell)
                r.paste(ownership, cell, 20 + 202*col + 96*half, 76)
            r.note(ownership, color, 25 + 202*col, 206)
        products.append(ownership)

        loop = lambda layer: [(rel(layer, k), TICK_MS[layer]) for k in range(LAYERS[layer])]
        plans = {'native-idle': loop('idle'), 'native-damaged-idle': loop('damaged-idle'),
                 'native-make': loop('make') + loop('idle') * 2}
        for name, plan in plans.items():
            for zoom in (1, 2):
                out = ART / (name + ('.gif' if zoom == 1 else '-2x.gif'))
                args = ['magick', '-loop', '0']
                for frame, ms in plan:
                    args += ['-delay', str(ms // 10), native(frame, zoom)]
                r.run(*args, out)
                products.append(out)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--intentional', nargs='*', default=[])
    args = parser.parse_args()
    status, side, frames, decoded, checks = validate(args.verification_dir)
    mask = {layer: r.recolor(decoded[rel(layer, n - 1)], r.COLORS['red'])[1] for layer, n in LAYERS.items()}
    doc = json.loads(args.baseline.read_text())
    altered = [n for n, h in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    unexpected = [n for n in altered if n not in args.intentional]
    if unexpected:
        raise ValueError('Preexisting files changed: ' + repr(unexpected))
    products, references = boards(decoded)
    manifest = {
        'asset': 'Dynamo Hall animation', 'actor': 'FC.DYNAMO', 'image': 'fc-dynamo', 'issue': 27,
        'status': 'offline animation review only (step A)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'static_source': str(STATIC.relative_to(MOD)), 'static_source_sha256': status['static_source_sha256'],
        'renderer_scripts': {**status['scripts'], **side['scripts']}, 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_dynamo_animation.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'facings': 1,
                     'layers': LAYERS, 'tick_ms': TICK_MS, 'runtime_sequence': None},
        'frames': frames, 'products': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {**checks, 'no_held_frames': True, 'make_ends_on_idle_0': True, 'mask_pixel_counts': mask,
                   'mask_only_recoloring': True, 'reproduction_rgba_identical': True},
        'runtime_changed': False, 'in_game_verified': False}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'preexisting_files_checked': len(doc['files']), 'changed_intentional': altered, 'runtime_changed': False},
        indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), **checks, 'mask_pixels': mask,
                      'preexisting_files_unchanged': len(doc['files']) - len(altered),
                      'intentional_changes': altered, 'products': [p.name for p in products]}))


if __name__ == '__main__':
    main()
