"""Validate Cinder offline animation and compose reviews at native scale.

Uses the existing ImageMagick/standard-library review helper. This is neither a
runtime packer nor a PlayerColorShift test. No existing static reviews are edited.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/directorate-expansion-animation/cinder'
SOURCE = MOD / 'art/source/directorate-expansion/cinder-animated.blend'
FACINGS = tuple(range(0, 32, 4))
LENGTHS = {'rest': 1, 'move': 8, 'fire-mechanics': 12, 'fire': 12}


def frame_path(layer, facing, step):
    return f'frames/{layer}/{facing:02d}/{step:02d}.png'


def receipt(directory, expected):
    d = json.loads((directory / 'render-status.json').read_text())
    if d['running'] or d['error'] or d['done'] != len(expected) or d['total'] != len(expected):
        raise ValueError('Incomplete render receipt: ' + str(directory))
    if len(d['outputs']) != len(expected) or set(d['outputs']) != expected:
        raise ValueError('Unexpected receipt inventory')
    if {str(p.relative_to(directory)) for p in (directory / 'frames').rglob('*.png')} != expected:
        raise ValueError('Unexpected exported files')
    if d['source_sha256'] != r.sha(SOURCE):
        raise ValueError('Animated source changed after export')
    if d['static_source_sha256'] != r.sha(MOD / 'art/source/directorate-expansion/cinder.blend'):
        raise ValueError('Static source changed')
    for name, digest in d['scripts'].items():
        if r.sha(MOD / 'tools' / name) != digest:
            raise ValueError('Renderer dependency changed: ' + name)
    return d


def validate(art, verification):
    expected = {frame_path(layer, f, k) for layer, count in LENGTHS.items()
                for f in FACINGS for k in range(count)}
    main = receipt(art, expected)
    other = receipt(verification, expected)
    for key in ('source_sha256', 'static_source_sha256', 'scripts', 'blender', 'layers', 'facings', 'frame_ms'):
        if main[key] != other[key]:
            raise ValueError('Reproduction inputs differ: ' + key)
    data, frames = {}, {}
    for name in sorted(expected):
        rgba, bounds = r.rgba(art / name, 128)
        reproduced, _ = r.rgba(verification / name, 128)
        if rgba != reproduced:
            raise ValueError('Saved-source RGBA mismatch: ' + name)
        _, mask = r.recolor(rgba, r.COLORS['red'])
        data[name] = rgba
        frames[name] = {'sha256': r.sha(art / name), 'rgba_sha256': hashlib.sha256(rgba).hexdigest(),
                        'alpha_bounds': bounds, 'ownership_mask_pixels': mask}
    checks = {}
    for f in FACINGS:
        rest = data[frame_path('rest', f, 0)]
        for layer in ('fire-mechanics', 'fire'):
            for k in (0, 11):
                if data[frame_path(layer, f, k)] != rest:
                    raise ValueError(f'Firing endpoint differs from rest: {layer} {f} {k}')
        if len({data[frame_path('move', f, k)] for k in range(8)}) != 8:
            raise ValueError('Duplicate movement poses: ' + str(f))
        if data[frame_path('fire-mechanics', f, 2)] == rest:
            raise ValueError('Missing recoil/valve motion')
        if data[frame_path('fire', f, 2)] == data[frame_path('fire-mechanics', f, 2)]:
            raise ValueError('Missing vapor discharge')
        # Report, rather than hide, the native loop seam versus interior changes.
        diffs = []
        for k in range(8):
            a, b = data[frame_path('move', f, k)], data[frame_path('move', f, (k + 1) % 8)]
            diffs.append(sum(a[i:i+4] != b[i:i+4] for i in range(0, len(a), 4)))
        checks[str(f)] = {'move_changed_pixels': diffs, 'rest_mask_pixels': frames[frame_path('rest', f, 0)]['ownership_mask_pixels'],
                          'peak_fire_mask_pixels': frames[frame_path('fire', f, 2)]['ownership_mask_pixels']}
    if len({data[frame_path('rest', f, 0)] for f in FACINGS}) != 8:
        raise ValueError('Duplicate directions')
    return main, data, frames, checks


def validate_mcp(directory, main, data):
    """Compare the connected Blender sample batch with the complete offline export."""
    d = json.loads((directory / 'render-status.json').read_text())
    sample_steps = {'rest': (0,), 'move': (0, 2, 4, 7),
                    'fire-mechanics': (0, 2, 4, 11), 'fire': (0, 2, 4, 11)}
    expected = {frame_path(layer, facing, step) for layer, steps in sample_steps.items()
                for facing in FACINGS for step in steps}
    if d['running'] or d['error'] or d['done'] != d['total'] or d['total'] != len(expected):
        raise ValueError('Incomplete live Blender sample render')
    if set(d['outputs']) != expected or len(d['outputs']) != len(expected):
        raise ValueError('Unexpected live Blender sample inventory')
    for key in ('source_sha256', 'static_source_sha256', 'scripts'):
        if d[key] != main[key]:
            raise ValueError('Live Blender sample inputs differ: ' + key)
    for name in d['outputs']:
        pixels, _ = r.rgba(directory/name, 128)
        if pixels != data[name]:
            raise ValueError('Live Blender decoded RGBA mismatch: ' + name)
    return len(expected), d['blender']


def compose(art, data):
    products = []
    with tempfile.TemporaryDirectory(prefix='cinder-review-') as temporary:
        tmp = Path(temporary)
        sprites = {}

        def sprite(layer, facing, step, color='red'):
            key = (layer, facing, step, color)
            if key not in sprites:
                p = tmp / ('-'.join(map(str, key)) + '.png')
                pixels = r.recolor(data[frame_path(layer, facing, step)], r.COLORS[color])[0]
                r.write_png(p, pixels, 128)
                r.run('magick', p, '-resize', '50%', p)
                sprites[key] = p
            return sprites[key]

        grounds = []
        for index in (0, 4):
            tile = tmp / f'tile-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            grounds.append(tile)

        def base(path, width, height, title, subtitle):
            r.label_canvas(path, width, height, title, subtitle)

        def composites(canvas, placements, dest):
            args = ['magick', canvas]
            for path, x, y in placements:
                args += [path, '-geometry', f'+{x}+{y}', '-compose', 'over', '-composite']
            r.run(*args, dest)

        def gif(paths, dest, pause=False):
            args = ['magick', '-delay', '4'] + paths
            if pause:
                args += ['-delay', '60', paths[-1]]
            r.run(*args, '-loop', '0', '-layers', 'Optimize', dest)
            products.append(dest)

        for layer, title in [('move', 'MOVEMENT / EIGHT DIRECTIONS'),
                             ('fire-mechanics', 'VALVE + NOZZLE RECOVERY / EFFECT HIDDEN'),
                             ('fire', 'PRESSURE DISCHARGE / EIGHT DIRECTIONS')]:
            backdrop = tmp / (layer + '-base.png')
            base(backdrop, 1060, 330, 'CINDER / ' + title,
                 'Offline / 64px native canvas / 40 ms per pose / ash above, concrete below / HSV ownership preview')
            placements = []
            for row, tile in enumerate(grounds):
                cell = tmp / f'ground-{layer}-{row}.png'
                r.run('magick', '-size', '124x100', 'tile:' + str(tile), cell)
                for col, facing in enumerate(FACINGS):
                    placements.append((cell, 18 + col*130, 82 + row*122))
            composites(backdrop, placements, backdrop)
            for col, facing in enumerate(FACINGS):
                r.note(backdrop, f'{facing * 11.25:g} deg', 42 + col*130, 77, 12)
            paths = []
            for k in range(LENGTHS[layer]):
                p = tmp / f'{layer}-board-{k:02d}.png'
                composites(backdrop, [(sprite(layer, f, k), 48 + col*130, 99 + row*122)
                                     for row in range(2) for col, f in enumerate(FACINGS)], p)
                paths.append(p)
            gif(paths, art / f'native-{layer}.gif', pause=layer != 'move')
            if layer == 'fire':
                r.run('magick', paths[2], art / 'native-peak-discharge.png')
                products.append(art / 'native-peak-discharge.png')

        # Every facing, every ownership color, on both actual ground references.
        ownership = art / 'native-ownership.png'
        base(ownership, 1080, 1015, 'CINDER / PEAK DISCHARGE AND OWNERSHIP',
             'Eight directions / four illustrative HSV colors / ash left, concrete right / offline, not PlayerColorShift')
        placements = []
        for row, f in enumerate(FACINGS):
            r.note(ownership, f'{f * 11.25:g} deg', 18, 91 + row*115, 12)
            for col, color in enumerate(r.COLORS):
                for ground, tile in enumerate(grounds):
                    cell = tmp / f'ownership-ground-{ground}.png'
                    if not cell.exists():
                        r.run('magick', '-size', '120x88', 'tile:' + str(tile), cell)
                    x, y = 20 + col*265 + ground*120, 98 + row*115
                    placements.extend([(cell, x, y), (sprite('fire', f, 2, color), x+28, y+12)])
        composites(ownership, placements, ownership)
        products.append(ownership)

        phases = art / 'native-firing-phases.png'
        base(phases, 1100, 440, 'CINDER / FIRING PHASES',
             '64px canvases / left to right: 0-440 ms / paired discharge is presentation only; no reload contract')
        placements = []
        for row, (layer, f, label) in enumerate([('fire', 0, 'Front / vapor'), ('fire', 8, 'Side / vapor'),
                                                ('fire-mechanics', 28, 'Mechanics / 315 deg')]):
            r.note(phases, label, 20, 91 + row*113, 13)
            for k in range(12):
                placements.append((sprite(layer, f, k), 20+k*90, 105+row*113))
                r.note(phases, f'{k*40} ms', 22+k*90, 186+row*113, 11)
        composites(phases, placements, phases)
        products.append(phases)

        comparison = art / 'native-rest-comparison.png'
        base(comparison, 1060, 285, 'CINDER / PRESERVED DESIGN AND ANIMATION REST',
             'Original static source above / new animated rest below / same native scale and ownership treatment')
        placements = []
        for col, f in enumerate(FACINGS):
            original = MOD / f'art/directorate-expansion/cinder/intact/{f:02d}.png'
            pixels, _ = r.rgba(original, 128)
            p = tmp / f'original-{f:02d}.png'
            r.write_png(p, r.recolor(pixels, r.COLORS['red'])[0], 128)
            r.run('magick', p, '-resize', '50%', p)
            placements.extend([(p, 48+col*130, 89), (sprite('rest', f, 0), 48+col*130, 193)])
            r.note(comparison, f'{f*11.25:g} deg', 42+col*130, 77, 12)
        composites(comparison, placements, comparison)
        products.append(comparison)
    return {p.name: r.sha(p) for p in products}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--art', type=Path, default=ART)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--mcp-verification-dir', type=Path)
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    # A reproduction inside the reviewed art would compare the export with itself.
    args.verification_dir = r.isolated_verification(args.verification_dir, args.art)
    if args.mcp_verification_dir:
        args.mcp_verification_dir = r.isolated_verification(args.mcp_verification_dir, args.art)
    status, data, frames, checks = validate(args.art, args.verification_dir)
    mcp_frames, mcp_blender = (validate_mcp(args.mcp_verification_dir, status, data)
                               if args.mcp_verification_dir else (None, None))
    baseline = json.loads(args.baseline.read_text())['files']
    changed = [name for name, digest in baseline.items()
               if not (MOD/name).is_file() or r.sha(MOD/name) != digest]
    if changed:
        raise ValueError('Preexisting files changed: ' + repr(changed))
    products = {} if args.validate_only else compose(args.art, data)
    manifest = {'status': 'offline Cinder animation candidate; no gameplay integration',
                'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
                'static_source_sha256': status['static_source_sha256'], 'renderer_scripts': status['scripts'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_cinder_animation.py', 'review_emplacement.py')},
                'reference_inputs': {str(p.relative_to(MOD)): r.sha(p) for p in
                                     [MOD/'art/environment/ground.png'] +
                                     [MOD/f'art/directorate-expansion/cinder/intact/{f:02d}.png' for f in FACINGS]},
                'frame_size': [128, 128], 'scale': .5, 'offset': [0, -7], 'camera_ortho_scale': 4.9,
                'frame_ms': 40, 'frames': frames, 'direction_checks': checks,
                'saved_source_frames_reproduced': len(frames),
                'blender_mcp_sample_frames_reproduced': mcp_frames,
                'blender_mcp_version': mcp_blender,
                'verification_directory': str(args.verification_dir), 'products': products,
                'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False,
                'ownership_verification': 'Illustrative HSV only; no engine PlayerColorShift verification'}
    if not args.validate_only:
        (args.art/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        (args.art/'preservation.json').write_text(json.dumps({
            'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
            'preexisting_files_checked': len(baseline), 'changed': changed,
            'runtime_changed': False}, indent=2)+'\n')
    print(json.dumps({'frames': len(frames), 'reproduced': len(frames),
                      'preexisting_files_unchanged': len(baseline), 'products': list(products)}))


if __name__ == '__main__':
    main()
