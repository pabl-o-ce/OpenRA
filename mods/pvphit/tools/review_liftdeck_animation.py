"""Validate the saved-source Lift Deck animation and compose native-scale offline reviews.

Uses the established ImageMagick/standard-library review helper. This is neither a
runtime packer nor a PlayerColorShift test. Nothing is wired into sequences or rules.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/army-expansion-animation/liftdeck'
SOURCE = MOD / 'art/source/army-expansion/liftdeck-animated.blend'
STATIC = MOD / 'art/source/army-expansion/liftdeck.blend'
STATIC_ART = MOD / 'art/army-expansion/liftdeck'
LENGTHS = {'rest': 1, 'idle': 8, 'active-mechanics': 16, 'active': 16, 'make': 12,
           'damaged-idle': 8, 'damaged-active': 16}
TICK_MS = {'idle': 80, 'active-mechanics': 80, 'active': 80, 'make': 160,
           'damaged-idle': 80, 'damaged-active': 80}
# Rearm transfer glow only on steps 7-10; the arm is moved (swing or drop) on steps 1-14
# and holds over the pad, coupling lowered, on steps 6-10.
EFFECT_STEPS = (7, 8, 9, 10)
MOVED_STEPS = tuple(range(1, 15))
HOLD_STEPS = tuple(range(6, 11))
SIZE = 256


def frame_path(layer, step):
    return f'frames/{layer}/00/{step:02d}.png'


EXPECTED = {frame_path(layer, k) for layer, n in LENGTHS.items() for k in range(n)}


def receipt(directory):
    d = json.loads((directory / 'render-status.json').read_text())
    if d['running'] or d['error'] or d['done'] != len(EXPECTED) or d['total'] != len(EXPECTED):
        raise ValueError('Incomplete render receipt: ' + str(directory))
    if d['samples'] or len(d['outputs']) != len(EXPECTED) or set(d['outputs']) != EXPECTED:
        raise ValueError('Unexpected receipt inventory: ' + str(directory))
    if {str(p.relative_to(directory)) for p in (directory / 'frames').rglob('*.png')} != EXPECTED:
        raise ValueError('Unexpected exported files: ' + str(directory))
    if d['source_sha256'] != r.sha(SOURCE):
        raise ValueError('Animated source changed after export')
    if d['static_source_sha256'] != r.sha(STATIC):
        raise ValueError('Static source changed')
    for name, digest in d['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer dependency changed: ' + name)
    return d


def changed(a, b):
    return sum(a[i:i+4] != b[i:i+4] for i in range(0, len(a), 4))


def peak(a, b):
    return max((abs(x - y) for x, y in zip(a, b)), default=0)


def validate(art, verification):
    main, other = receipt(art), receipt(verification)
    for key in ('source_sha256', 'static_source_sha256', 'scripts', 'blender', 'layers', 'tick_ms'):
        if main[key] != other[key]:
            raise ValueError('Reproduction inputs differ: ' + key)
    data, frames = {}, {}
    for name in sorted(EXPECTED):
        pixels, bounds = r.rgba(art / name, SIZE)
        reproduced, _ = r.rgba(verification / name, SIZE)
        if pixels != reproduced:
            raise ValueError('Saved-source RGBA mismatch: ' + name)
        try:
            mask = r.recolor(pixels, r.COLORS['red'])[1]
        except ValueError:
            # Early construction steps legitimately precede the ownership panels.
            if not name.startswith('frames/make/'):
                raise
            mask = 0
        data[name] = pixels
        frames[name] = {'sha256': r.sha(art / name), 'rgba_sha256': hashlib.sha256(pixels).hexdigest(),
                        'alpha_bounds': bounds, 'ownership_mask_pixels': mask}
    p = lambda layer, k: data[frame_path(layer, k)]
    rest = p('rest', 0)
    for layer, k in (('idle', 0), ('active-mechanics', 0), ('active', 0), ('make', 11)):
        if p(layer, k) != rest:
            raise ValueError(f'Expected rest pose: {layer} {k}')
    if p('damaged-active', 0) != p('damaged-idle', 0) or p('damaged-idle', 0) == rest:
        raise ValueError('Damaged loops must share a damaged rest pose')
    for k in range(16):
        effect = k in EFFECT_STEPS
        if (p('active', k) != p('active-mechanics', k)) != effect:
            raise ValueError(f'Rearm glow outside its steps or missing: {k}')
        if p('active-mechanics', k) == p('idle', k % 8) and k in MOVED_STEPS:
            raise ValueError(f'Arm must be out of its rest pose on steps 1-14: {k}')
    if p('active-mechanics', 0) != p('idle', 0) or p('active-mechanics', 15) != p('idle', 7):
        raise ValueError('Active cycle must start and end on the folded arm')
        if p('damaged-active', k) == p('active', k):
            raise ValueError(f'Damage not applied: active {k}')
    for k in range(8):
        if p('damaged-idle', k) == p('idle', k) and k:
            raise ValueError(f'Damage not applied: idle {k}')
    if len({p('idle', k) for k in range(8)}) < 4:
        raise ValueError('Idle loop barely changes')
    for k in range(11):
        if p('make', k) == p('make', k + 1):
            raise ValueError(f'Construction step repeats: {k}')
    loops = {}
    for layer in ('idle', 'active-mechanics', 'active', 'damaged-idle', 'damaged-active'):
        n = LENGTHS[layer]
        loops[layer] = [changed(p(layer, k), p(layer, (k + 1) % n)) for k in range(n)]
    static = {}
    for state, frame in (('intact', rest), ('damaged', p('damaged-idle', 0))):
        original, _ = r.rgba(STATIC_ART / state / '00.png', SIZE)
        static[state] = {'changed_pixels': changed(frame, original), 'max_channel_delta': peak(frame, original),
                         'static_sha256': r.sha(STATIC_ART / state / '00.png')}
    checks = {'loop_changed_pixels': loops, 'rest_versus_static_design_render': static}
    return main, data, frames, checks


def compose(art, data):
    products = []
    with tempfile.TemporaryDirectory(prefix='liftdeck-review-') as temporary:
        tmp = Path(temporary)
        sprites = {}

        def sprite(layer, k, color='red'):
            key = (layer, k, color)
            if key not in sprites:
                path = tmp / ('-'.join(map(str, key)) + '.png')
                pixels = data[frame_path(layer, k)]
                try:
                    pixels = r.recolor(pixels, r.COLORS[color])[0]
                except ValueError:
                    pass  # unmasked early construction step
                r.write_png(path, pixels, SIZE)
                r.run('magick', path, '-resize', '50%', path)
                sprites[key] = path
            return sprites[key]

        grounds = []
        for index in (0, 4):
            tile = tmp / f'tile-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            cell = tmp / f'ground-{index}.png'
            r.run('magick', '-size', '150x150', 'tile:' + str(tile), cell)
            grounds.append(cell)

        def composites(canvas, placements, dest):
            args = ['magick', canvas]
            for path, x, y in placements:
                args += [path, '-geometry', f'+{x}+{y}', '-compose', 'over', '-composite']
            r.run(*args, dest)

        def animated(dest, title, subtitle, columns, ms, pause=False):
            """columns: [(label, [(layer, k), ...])] of equal length; ash row above, concrete below."""
            width = 30 + 170 * len(columns)
            backdrop = tmp / (dest.stem + '-base.png')
            r.label_canvas(backdrop, max(width, 760), 430, title, subtitle)
            placements = [(g, 20 + c*170, 85 + row*165) for row, g in enumerate(grounds) for c in range(len(columns))]
            composites(backdrop, placements, backdrop)
            for c, (label, _) in enumerate(columns):
                r.note(backdrop, label, 22 + c*170, 77, 12)
            paths = []
            for i in range(len(columns[0][1])):
                path = tmp / f'{dest.stem}-{i:02d}.png'
                composites(backdrop, [(sprite(*columns[c][1][i]), 31 + c*170, 96 + row*165)
                                      for row in range(2) for c in range(len(columns))], path)
                paths.append(path)
            args = ['magick', '-delay', str(ms // 10)] + paths
            if pause:
                args += ['-delay', '80', paths[-1]]
            r.run(*args, '-loop', '0', '-layers', 'Optimize', dest)
            products.append(dest)
            return paths

        sub = 'Offline / 128px native canvas (256px frame at scale 0.5) / ash above, concrete below / HSV ownership preview'
        animated(art / 'native-idle.gif', 'LIFT DECK / IDLE (LANDING-LIGHT CHASE)', sub + ' / 80 ms',
                 [('idle', [('idle', k) for k in range(8)])], 80)
        animated(art / 'native-active.gif', 'LIFT DECK / ACTIVE REARM CYCLE', sub + ' / 80 ms',
                 [('mechanics only', [('active-mechanics', k) for k in range(16)]),
                  ('with rearm transfer glow', [('active', k) for k in range(16)])], 80)
        animated(art / 'native-make.gif', 'LIFT DECK / CONSTRUCTION', sub + ' / 160 ms, plays once',
                 [('make', [('make', k) for k in range(12)])], 160, pause=True)
        animated(art / 'native-damaged.gif', 'LIFT DECK / DAMAGED', sub + ' / 80 ms',
                 [('damaged idle (x2)', [('damaged-idle', k % 8) for k in range(16)]),
                  ('damaged active', [('damaged-active', k) for k in range(16)])], 80)

        phases = art / 'native-active-phases.png'
        r.label_canvas(phases, 1300, 545, 'LIFT DECK / PHASES',
                       '128px canvases / active 0-1200 ms in 80 ms steps (every step), construction 0-1760 ms in 160 ms steps')
        placements, rows = [], [('Active / effects', 'active', range(16), 80), ('Mechanics', 'active-mechanics', range(16), 80),
                                ('Construction', 'make', range(12), 160)]
        for row, (label, layer, steps, ms) in enumerate(rows):
            r.note(phases, label, 20, 82 + row*158, 13)
            for col, k in enumerate(steps):
                placements.append((sprite(layer, k), 8 + col*76, 92 + row*158))
                r.note(phases, f'{k*ms}', 40 + col*76, 232 + row*158, 10)
        composites(phases, placements, phases)
        products.append(phases)

        ownership = art / 'native-ownership.png'
        r.label_canvas(ownership, 1280, 430, 'LIFT DECK / OWNERSHIP AND GROUND',
                       'Rest and rearm / four illustrative HSV colors / ash and concrete / offline, not PlayerColorShift')
        placements, labels = [], (('rest', 0, 'Rest'), ('active', 7, 'Rearm glow'))
        for row, (layer, k, _) in enumerate(labels):
            for col, color in enumerate(r.COLORS):
                for g, cell in enumerate(grounds):
                    x, y = 20 + col*315 + g*155, 88 + row*170
                    placements.extend([(cell, x, y), (sprite(layer, k, color), x + 11, y + 11)])
        composites(ownership, placements, ownership)
        # Labels go on after the ground cells so the cells cannot cover them.
        for row, (_, _, label) in enumerate(labels):
            r.note(ownership, label, 20, 82 + row*170, 13)
        products.append(ownership)

        comparison = art / 'native-rest-comparison.png'
        r.label_canvas(comparison, 720, 285, 'LIFT DECK / PRESERVED DESIGN AND ANIMATION REST',
                       'Static design render vs animated rest at native scale / intact left, damaged right')
        placements = []
        for col, (label, path) in enumerate((('static intact', STATIC_ART / 'intact/00.png'),
                                             ('animated rest', None),
                                             ('static damaged', STATIC_ART / 'damaged/00.png'),
                                             ('damaged idle 0', 'damaged'))):
            if path is None:
                item = sprite('rest', 0)
            elif path == 'damaged':
                item = sprite('damaged-idle', 0)
            else:
                pixels, _ = r.rgba(path, SIZE)
                item = tmp / f'static-{col}.png'
                r.write_png(item, r.recolor(pixels, r.COLORS['red'])[0], SIZE)
                r.run('magick', item, '-resize', '50%', item)
            placements.extend([(grounds[0], 20 + col*172, 100), (item, 31 + col*172, 111)])
            r.note(comparison, label, 24 + col*172, 92, 12)
        composites(comparison, placements, comparison)
        products.append(comparison)
    return {p.name: r.sha(p) for p in products}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--art', type=Path, default=ART)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    # A reproduction inside the reviewed art would compare the export with itself.
    args.verification_dir = r.isolated_verification(args.verification_dir, args.art)
    status, data, frames, checks = validate(args.art, args.verification_dir)
    baseline_doc = json.loads(args.baseline.read_text())
    baseline = baseline_doc['files']
    altered = [name for name, digest in baseline.items()
               if not (MOD/name).is_file() or r.sha(MOD/name) != digest]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))
    products = {} if args.validate_only else compose(args.art, data)
    manifest = {'status': 'offline Lift Deck animation candidate; no gameplay integration',
                'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
                'static_source_sha256': status['static_source_sha256'], 'renderer_scripts': status['scripts'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in
                                   ('review_liftdeck_animation.py', 'review_emplacement.py', 'provenance.py')},
                'reference_inputs': {str(p.relative_to(MOD)): r.sha(p) for p in
                                     (MOD/'art/environment/ground.png', STATIC_ART/'intact/00.png',
                                      STATIC_ART/'damaged/00.png')},
                'blender': status['blender'], 'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -14],
                'camera_ortho_scale': 9.8, 'facings': [0], 'layers': LENGTHS, 'tick_ms': TICK_MS,
                'frames': frames, 'checks': checks, 'saved_source_frames_reproduced': len(frames),
                'verification_directory': str(args.verification_dir), 'products': products,
                'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False,
                'ownership_verification': 'Illustrative HSV only; no engine PlayerColorShift verification'}
    if not args.validate_only:
        (args.art/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        (args.art/'preservation.json').write_text(json.dumps({
            'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
            'baseline_excluded_prefixes': baseline_doc.get('excluded_prefixes', []),
            'preexisting_files_checked': len(baseline), 'changed': altered,
            'runtime_changed': False}, indent=2)+'\n')
    print(json.dumps({'frames': len(frames), 'reproduced': len(frames), 'checks': checks,
                      'preexisting_files_unchanged': len(baseline), 'products': list(products)}))


if __name__ == '__main__':
    main()
