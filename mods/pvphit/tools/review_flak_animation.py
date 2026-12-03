"""Validate the saved-source Flak Stack animation layers and compose native-scale offline reviews.

Base and turret are separate layers (Gatewatch contract); review GIFs composite them,
plus the in-place muzzle reference, at native 128 px on ash and concrete. This is
neither a runtime packer nor a PlayerColorShift test. Nothing is wired into sequences or rules.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/army-expansion-animation/flak'
SOURCE = MOD / 'art/source/army-expansion/flak-animated.blend'
STATIC = MOD / 'art/source/army-expansion/flak.blend'
LAYERS = {'idle': (1, 4), 'damaged-idle': (1, 4), 'turret': (32, 1), 'damaged-turret': (32, 1),
          'recoil': (32, 4), 'damaged-recoil': (32, 4), 'muzzle': (32, 2), 'make': (1, 5)}
TICK_MS = {'idle': 80, 'damaged-idle': 80, 'recoil': 80, 'damaged-recoil': 80, 'muzzle': 80, 'make': 400}
SAMPLE_FACINGS = (0, 8, 16, 24)
RENDERERS = ('flak_animation.py', 'flak_visuals.py', 'directorate_expansion_visuals.py',
             'refine_visuals.py', 'emplacement_visuals.py')
SIZE = 256


def frame_path(layer, facing, step):
    return f'frames/{layer}/{facing:02d}/{step:02d}.png'


SPRITES = {frame_path(layer, f, k) for layer, (n, length) in LAYERS.items() for f in range(n) for k in range(length)}
SAMPLES = ({frame_path(layer, 0, k) for layer in ('idle', 'damaged-idle', 'make') for k in range(LAYERS[layer][1])} |
           {frame_path(layer, f, k) for layer in ('turret', 'damaged-turret', 'recoil', 'damaged-recoil', 'muzzle')
            for f in SAMPLE_FACINGS for k in range(LAYERS[layer][1])})


def receipt(directory, mode, expected):
    d = json.loads((directory / f'{mode}-status.json').read_text())
    if d['running'] or d['error'] or d['done'] != len(expected) or d['total'] != len(expected) or d['mode'] != mode:
        raise ValueError('Incomplete render receipt: ' + str(directory))
    if set(d['outputs']) != expected or len(d['outputs']) != len(expected):
        raise ValueError('Unexpected receipt inventory: ' + str(directory))
    if {str(p.relative_to(directory)) for p in (directory / 'frames').rglob('*.png')} != expected:
        raise ValueError('Unexpected exported files: ' + str(directory))
    if d['source_sha256'] != r.sha(SOURCE) or d['static_source_sha256'] != r.sha(STATIC):
        raise ValueError('Source changed after export')
    if set(d['scripts']) != set(RENDERERS):
        raise ValueError('Unexpected renderer dependency set')
    for name, digest in d['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer dependency changed: ' + name)
    return d


def validate(art, verification):
    main, other = receipt(art, 'sprites', SPRITES), receipt(verification, 'verify', SAMPLES)
    for key in ('source_sha256', 'static_source_sha256', 'scripts', 'blender', 'layers', 'tick_ms'):
        if main[key] != other[key]:
            raise ValueError('Reproduction inputs differ: ' + key)
    data, frames = {}, {}
    for name in sorted(SPRITES):
        pixels, bounds = r.rgba(art / name, SIZE)
        try:
            mask = r.recolor(pixels, r.COLORS['red'])[1]
        except ValueError:
            # Muzzle flashes and early construction stages carry no ownership panels.
            if not (name.startswith('frames/muzzle/') or name.startswith('frames/make/')):
                raise
            mask = 0
        data[name] = pixels
        frames[name] = {'sha256': r.sha(art / name), 'rgba_sha256': hashlib.sha256(pixels).hexdigest(),
                        'alpha_bounds': bounds, 'ownership_mask_pixels': mask}
    reproduced = []
    for name in sorted(SAMPLES):
        pixels, _ = r.rgba(verification / name, SIZE)
        if pixels != data[name]:
            raise ValueError('Saved-source RGBA mismatch: ' + name)
        reproduced.append(name)
    p = lambda layer, f, k=0: data[frame_path(layer, f, k)]
    for prefix in ('', 'damaged-'):
        if len({p(prefix + 'turret', f) for f in range(32)}) != 32:
            raise ValueError(f'Duplicate turret directions: {prefix}turret')
        for f in range(32):
            t = p(prefix + 'turret', f)
            if p(prefix + 'recoil', f, 0) != t or p(prefix + 'recoil', f, 3) != t:
                raise ValueError(f'Recoil must start and end on the turret frame: {prefix}{f}')
            if p(prefix + 'recoil', f, 1) == t:
                raise ValueError(f'Recoil does not move: {prefix}{f}')
    for f in range(32):
        if p('damaged-turret', f) == p('turret', f):
            raise ValueError(f'Turret damage not applied: {f}')
        if p('muzzle', f, 0) == p('muzzle', f, 1):
            raise ValueError(f'Muzzle steps identical: {f}')
        if frames[frame_path('muzzle', f, 0)]['ownership_mask_pixels']:
            raise ValueError(f'Muzzle layer contains model pixels: {f}')
    if len({p('idle', 0, k) for k in range(4)}) < 3:
        raise ValueError('Base idle barely changes')
    for k in range(4):
        if p('damaged-idle', 0, k) == p('idle', 0, k):
            raise ValueError(f'Base damage not applied: {k}')
    if len({p('make', 0, k) for k in range(5)}) != 5:
        raise ValueError('Construction stages repeat')
    checks = {'turret_directions_distinct': 32, 'recoil_endpoints_match_turret': True,
              'idle_distinct_steps': len({p('idle', 0, k) for k in range(4)}),
              'muzzle_mask_free': True, 'damage_applied_everywhere': True}
    return main, data, frames, reproduced, checks


def compose(art, data):
    products = []
    with tempfile.TemporaryDirectory(prefix='flak-anim-review-') as temporary:
        tmp = Path(temporary)
        cache = {}

        def sprite(layers, color='red'):
            """layers: tuple of frame paths composited bottom to top -> native 128 px sprite."""
            key = (layers, color)
            if key not in cache:
                path = tmp / f'sprite-{len(cache):04d}.png'
                raw = tmp / 'raw.png'
                r.run('magick', *[art / name for name in layers], '-background', 'none', '-layers', 'flatten', raw)
                pixels, _ = r.rgba(raw, SIZE)
                try:
                    pixels = r.recolor(pixels, r.COLORS[color])[0]
                except ValueError:
                    pass
                r.write_png(path, pixels, SIZE)
                r.run('magick', path, '-resize', '50%', path)
                cache[key] = path
            return cache[key]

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
            """columns: [(label, [layers-tuple per step])]; ash row above, concrete below."""
            width = 30 + 170 * len(columns)
            backdrop = tmp / (dest.stem + '-base.png')
            r.label_canvas(backdrop, max(width, 760), 430, title, subtitle)
            composites(backdrop, [(g, 20 + c*170, 85 + row*165) for row, g in enumerate(grounds)
                                  for c in range(len(columns))], backdrop)
            for c, (label, _) in enumerate(columns):
                r.note(backdrop, label, 22 + c*170, 77, 12)
            paths = []
            for i in range(len(columns[0][1])):
                path = tmp / f'{dest.stem}-{i:02d}.png'
                composites(backdrop, [(sprite(columns[c][1][i]), 31 + c*170, 96 + row*165)
                                      for row in range(2) for c in range(len(columns))], path)
                paths.append(path)
            args = ['magick', '-delay', str(ms // 10)] + paths
            if pause:
                args += ['-delay', '80', paths[-1]]
            r.run(*args, '-loop', '0', '-layers', 'Optimize', dest)
            products.append(dest)

        base = lambda damaged=False, k=0: frame_path('damaged-idle' if damaged else 'idle', 0, k)
        turret = lambda f, damaged=False: frame_path('damaged-turret' if damaged else 'turret', f, 0)
        sub = 'Offline / 128px native canvas / base + turret layers composited / ash above, concrete below / HSV preview'
        animated(art / 'native-sweep.gif', 'FLAK STACK / 32-DIRECTION TURRET SWEEP', sub + ' / 80 ms',
                 [('intact', [(base(), turret(f)) for f in range(32)]),
                  ('damaged', [(base(True), turret(f, True)) for f in range(32)])], 80)

        def volley(f, damaged=False):
            prefix = 'damaged-' if damaged else ''
            steps = []
            for k in range(8):
                layers = (base(damaged, k % 4),)
                if k < 4:
                    layers += (frame_path(prefix + 'recoil', f, k),)
                    if k < 2:
                        layers += (frame_path('muzzle', f, k),)
                else:
                    layers += (turret(f, damaged),)
                steps.append(layers)
            return steps
        animated(art / 'native-fire.gif', 'FLAK STACK / VOLLEY (RECOIL + MUZZLE REFERENCE)',
                 sub + ' / 80 ms / four recoil steps, then hold',
                 [(f'aim {f*11.25:g} deg', volley(f)) for f in (4, 12, 20, 28)] +
                 [('damaged, aim 45 deg', volley(4, True))], 80)
        animated(art / 'native-idle.gif', 'FLAK STACK / IDLE', sub + ' / 80 ms / crown lamps pulse',
                 [('idle', [(base(False, k), turret(4)) for k in range(4)]),
                  ('damaged idle', [(base(True, k), turret(4, True)) for k in range(4)])], 80)
        animated(art / 'native-make.gif', 'FLAK STACK / CONSTRUCTION', sub + ' / 400 ms, plays once',
                 [('make', [(frame_path('make', 0, k),) for k in range(5)])], 400, pause=True)

        directions = art / 'native-directions.png'
        r.label_canvas(directions, 1056, 640, 'FLAK STACK / 32 AIMING DIRECTIONS / NATIVE SIZE',
                       'Base idle 0 + turret source facing, 11.25-degree steps (source order, not engine order)')
        placements = []
        for f in range(32):
            col, row = f % 8, f // 8
            placements.append((sprite((base(), turret(f))), 16 + 128*col, 62 + 142*row))
        composites(directions, placements, directions)
        for f in range(32):
            r.note(directions, f'{f*11.25:g}', 66 + 128*(f % 8), 196 + 142*(f // 8), 11)
        products.append(directions)

        ownership = art / 'native-ownership.png'
        r.label_canvas(ownership, 1280, 430, 'FLAK STACK / OWNERSHIP AND GROUND',
                       'Rest and firing / four illustrative HSV colors / ash and concrete / offline, not PlayerColorShift')
        placements, rows = [], (('Rest', (base(), turret(4))),
                                ('Firing', (base(), frame_path('recoil', 4, 1), frame_path('muzzle', 4, 1))))
        for row, (_, layers) in enumerate(rows):
            for col, color in enumerate(r.COLORS):
                for g, cell in enumerate(grounds):
                    x, y = 20 + col*315 + g*155, 88 + row*170
                    placements.extend([(cell, x, y), (sprite(layers, color), x + 11, y + 11)])
        composites(ownership, placements, ownership)
        for row, (label, _) in enumerate(rows):
            r.note(ownership, label, 20, 82 + row*170, 13)
        products.append(ownership)
    return {p.name: r.sha(p) for p in products}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--art', type=Path, default=ART)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    args.verification_dir = r.isolated_verification(args.verification_dir, args.art)
    status, data, frames, reproduced, checks = validate(args.art, args.verification_dir)
    baseline_doc = json.loads(args.baseline.read_text())
    baseline = baseline_doc['files']
    altered = [name for name, digest in baseline.items() if not (MOD/name).is_file() or r.sha(MOD/name) != digest]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))
    products = {} if args.validate_only else compose(args.art, data)
    manifest = {'status': 'offline Flak Stack animation candidate; no packing or gameplay integration',
                'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
                'static_source_sha256': status['static_source_sha256'], 'renderer_scripts': status['scripts'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in
                                   ('review_flak_animation.py', 'review_emplacement.py', 'provenance.py')},
                'reference_inputs': {'art/environment/ground.png': r.sha(MOD/'art/environment/ground.png')},
                'blender': status['blender'], 'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -14],
                'camera_ortho_scale': 9.8, 'facing_order': 'source +Z rotations, 11.25 deg; not engine order',
                'layers': LAYERS, 'tick_ms': TICK_MS,
                'muzzle': 'reference layer rendered in place at the barrel tips; not an engine muzzle sequence',
                'frames': frames, 'checks': checks, 'saved_source_frames_reproduced': reproduced,
                'verification_directory': str(args.verification_dir), 'products': products,
                'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False,
                'ownership_verification': 'Illustrative HSV only; no engine PlayerColorShift verification'}
    if not args.validate_only:
        (args.art/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        (args.art/'preservation.json').write_text(json.dumps({
            'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
            'baseline_excluded_prefixes': baseline_doc.get('excluded_prefixes', []),
            'preexisting_files_checked': len(baseline), 'changed': altered, 'runtime_changed': False}, indent=2)+'\n')
    print(json.dumps({'frames': len(frames), 'reproduced': len(reproduced), 'checks': checks,
                      'preexisting_files_unchanged': len(baseline), 'products': list(products)}))


if __name__ == '__main__':
    main()
