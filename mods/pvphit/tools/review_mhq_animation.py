"""Validate the Mobile HQ offline animation and compose native-size reviews (gate A, GitHub #21).

Run after tools/mhq_animation.py render into art/mobile-hq-animation and into an isolated
reproduction directory. Checks: both receipts complete with the same inputs, exact inventory,
untrimmed alpha margins, decoded-RGBA identity with the reproduction, rest == idle step 0,
8 distinct move poses and 16 distinct idle poses per facing, loop seams (step 0 vs closure frame)
within SEAM_LIMIT, renderer provenance, and the preservation baseline. Rest-vs-accepted-static
differences are measured and boarded, not hidden (the end belt blocks become circulating shoes).
Helpers from tools/review_emplacement.py, imported unchanged. Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/mobile-hq-animation'
STATIC_ART = MOD / 'art/mobile-hq'
SOURCE = MOD / 'art/source/mobile-hq/mhq-animated.blend'
SIZE = 160
FACINGS = tuple(range(0, 32, 4))
LENGTHS = {'rest': 1, 'move': 8, 'move-closure': 1, 'idle': 16, 'idle-closure': 1}
TICKS_MS = {'move': 40, 'idle': 80}
SEAM_LIMIT = 40          # pixels allowed to differ by more than 8 levels at a loop seam
RENDERERS = ('mhq_animation.py', 'mhq_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py',
             'provenance.py')


def frame_path(layer, facing, step):
    return f'frames/{layer}/{facing:02d}/{step:02d}.png'


def receipt(directory, expected):
    d = json.loads((directory / 'render-status.json').read_text())
    if d['running'] or d['error'] or d['done'] != len(expected) or d['total'] != len(expected):
        raise ValueError('Incomplete render receipt: ' + str(directory))
    if set(d['outputs']) != expected or len(d['outputs']) != len(expected):
        raise ValueError('Unexpected receipt inventory')
    if d['source_sha256'] != r.sha(SOURCE):
        raise ValueError('Animated source changed since rendering')
    if set(d['scripts']) != set(RENDERERS):
        raise ValueError('Unexpected renderer dependency set')
    for name, digest in d['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer changed since rendering: ' + name)
    return d


def difference(a, b):
    """(max channel difference, pixels differing by more than 8 levels in any channel)."""
    worst, count = 0, 0
    for i in range(0, len(a), 4):
        d = max(abs(x - y) for x, y in zip(a[i:i+4], b[i:i+4]))
        worst = max(worst, d)
        count += d > 8
    return worst, count


def validate(verification):
    verification = r.isolated_verification(verification, ART)
    expected = {frame_path(layer, f, k) for layer, n in LENGTHS.items() for f in FACINGS for k in range(n)}
    main, other = receipt(ART, expected), receipt(verification, expected)
    for key in ('source_sha256', 'static_source_sha256', 'scripts', 'blender', 'layers', 'facings', 'ticks_ms'):
        if main[key] != other[key]:
            raise ValueError('Reproduction inputs differ: ' + key)
    if {str(p.relative_to(ART)) for p in (ART / 'frames').rglob('*.png')} != expected:
        raise ValueError('Unexpected frame files')
    data, frames = {}, {}
    for name in sorted(expected):
        rgba, bounds = r.rgba(ART / name, SIZE)
        if rgba != r.rgba(verification / name, SIZE)[0]:
            raise ValueError('Saved-source RGBA mismatch: ' + name)
        data[name] = rgba
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(rgba).hexdigest(),
                        'alpha_bounds': bounds, 'ownership_mask_pixels': r.recolor(rgba, r.COLORS['red'])[1]}
    checks = {}
    for f in FACINGS:
        rest = data[frame_path('rest', f, 0)]
        if data[frame_path('idle', f, 0)] != rest:
            raise ValueError(f'Idle step 0 differs from rest: {f}')
        if len({data[frame_path('move', f, k)] for k in range(8)}) != 8:
            raise ValueError(f'Duplicate movement poses: {f}')
        if len({data[frame_path('idle', f, k)] for k in range(16)}) != 16:
            raise ValueError(f'Duplicate idle poses: {f}')
        seams = {clip: difference(data[frame_path(clip, f, 0)], data[frame_path(clip + '-closure', f, 0)])
                 for clip in ('move', 'idle')}
        for clip, (_, count) in seams.items():
            if count > SEAM_LIMIT:
                raise ValueError(f'{clip} loop seam too large at {f}: {seams[clip]}')
        static, _ = r.rgba(STATIC_ART / f'frames/{f:02d}.png', SIZE)
        steps = {clip: [difference(data[frame_path(clip, f, k)], data[frame_path(clip, f, (k + 1) % n)])[1]
                        for k in range(n)] for clip, n in (('move', 8), ('idle', 16))}
        checks[str(f)] = {'seam_max_level_and_pixels': seams, 'step_changed_pixels': steps,
                          'rest_vs_accepted_static': difference(rest, static)}
    if len({data[frame_path('rest', f, 0)] for f in FACINGS}) != 8:
        raise ValueError('Duplicate directions')
    return main, data, frames, checks


def compose(data):
    products = []
    with tempfile.TemporaryDirectory(prefix='mhq-anim-review-') as temporary:
        tmp = Path(temporary)
        sprites = {}

        def sprite(layer, facing, step, color='red'):
            key = (layer, facing, step, color)
            if key not in sprites:
                p = tmp / ('-'.join(map(str, key)) + '.png')
                r.write_png(p, r.recolor(data[frame_path(layer, facing, step)], r.COLORS[color])[0], SIZE)
                r.run('magick', p, '-resize', '50%', p)
                sprites[key] = p
            return sprites[key]

        grounds = []
        for index in (0, 4):
            tile = tmp / f'tile-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            grounds.append(tile)

        def composite(canvas, placements, dest):
            args = ['magick', canvas]
            for path, x, y in placements:
                args += [path, '-geometry', f'+{x}+{y}', '-compose', 'over', '-composite']
            r.run(*args, dest)

        for clip, title in (('move', 'TRACK CYCLE / EIGHT DIRECTIONS'),
                            ('idle', 'PARKED LOOP / SWEEP TURN AND LAMP CHASE')):
            ms = TICKS_MS[clip]
            backdrop = tmp / (clip + '-base.png')
            r.label_canvas(backdrop, 1260, 340, 'MOBILE HQ / ' + title,
                           f'Offline / 80 px native canvas / {LENGTHS[clip]} poses at {ms} ms (proposed tick) / '
                           'ash above, concrete below / HSV ownership preview')
            placements = []
            for row, tile in enumerate(grounds):
                cell = tmp / f'cell-{row}.png'
                r.run('magick', '-size', '150x118', 'tile:' + str(tile), cell)
                placements += [(cell, 18 + col*155, 82 + row*126) for col in range(8)]
            composite(backdrop, placements, backdrop)
            for col, f in enumerate(FACINGS):
                r.note(backdrop, f'{f*11.25:g} deg', 60 + col*155, 77, 12)
            paths = []
            for k in range(LENGTHS[clip]):
                p = tmp / f'{clip}-{k:02d}.png'
                composite(backdrop, [(sprite(clip, f, k), 53 + col*155, 101 + row*126)
                                     for row in range(2) for col, f in enumerate(FACINGS)], p)
                paths.append(p)
            gif = ART / f'native-{clip}.gif'
            r.run('magick', '-delay', str(ms // 10), *paths, '-loop', '0', '-layers', 'Optimize', gif)
            products.append(gif)

        phases = ART / 'native-idle-phases.png'
        r.label_canvas(phases, 1340, 330, 'MOBILE HQ / IDLE PHASES AT 45 DEG',
                       '80 px canvases, 80 ms apart / lamp chase: front steps 2-3, keep 7-8, rear 12-13 / '
                       'quarter turn of the sweep per loop')
        placements = []
        for k in range(16):
            x, y = 20 + (k % 8)*160, 80 + (k // 8)*120
            placements.append((sprite('idle', 4, k), x, y))
        composite(phases, placements, phases)
        for k in range(16):
            r.note(phases, f'{k*80} ms', 30 + (k % 8)*160, 175 + (k // 8)*120, 11)
        products.append(phases)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 920, 480, 'MOBILE HQ / OWNERSHIP IN MOTION',
                       'Move step 4 and idle step 2 (front lamps lit) / offline HSV, not PlayerColorShift')
        placements = []
        for row, (clip, step) in enumerate((('move', 4), ('idle', 2))):
            for col, color in enumerate(r.COLORS):
                cell = tmp / f'own-{row}.png'
                if not cell.exists():
                    r.run('magick', '-size', '214x170', 'tile:' + str(grounds[row]), cell)
                x, y = 20 + 224*col, 76 + 195*row
                placements += [(cell, x, y), (sprite(clip, 4, step, color), x + 67, y + 45)]
        composite(ownership, placements, ownership)
        for row, label in enumerate(('move / ash', 'idle / concrete')):
            for col, color in enumerate(r.COLORS):
                r.note(ownership, f'{color} / {label}', 25 + 224*col, 262 + 195*row)
        products.append(ownership)

        comparison = ART / 'native-rest-comparison.png'
        r.label_canvas(comparison, 1260, 300, 'MOBILE HQ / ACCEPTED STATIC AND ANIMATION REST',
                       'Accepted static above / animated rest below / the end belt blocks are now circulating shoes')
        placements = []
        for col, f in enumerate(FACINGS):
            pixels, _ = r.rgba(STATIC_ART / f'frames/{f:02d}.png', SIZE)
            p = tmp / f'static-{f:02d}.png'
            r.write_png(p, r.recolor(pixels, r.COLORS['red'])[0], SIZE)
            r.run('magick', p, '-resize', '50%', p)
            placements += [(p, 53 + col*155, 85), (sprite('rest', f, 0), 53 + col*155, 190)]
        composite(comparison, placements, comparison)
        for col, f in enumerate(FACINGS):
            r.note(comparison, f'{f*11.25:g} deg', 60 + col*155, 77, 12)
        products.append(comparison)
    return {p.name: r.sha(p) for p in products}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    main_receipt, data, frames, checks = validate(args.verification_dir)
    doc = json.loads(args.baseline.read_text())
    altered = [n for n, h in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))
    boards = compose(data)
    manifest = {
        'asset': 'Mobile HQ (FC.MHQ)', 'version': 1, 'issue': 21,
        'status': 'offline animation review only (gate A)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': main_receipt['source_sha256'],
        'static_source_sha256': main_receipt['static_source_sha256'],
        'renderer_scripts': main_receipt['scripts'], 'blender': main_receipt['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_mhq_animation.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'forward': '-Y',
                     'clips': {k: v for k, v in LENGTHS.items() if 'closure' not in k},
                     'proposed_ticks_ms': TICKS_MS, 'seam_limit_pixels': SEAM_LIMIT, 'runtime_sequence': None},
        'frames': frames, 'checks': checks, 'boards': boards,
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['Rendered at 8 of 32 facings; the runtime batch renders all 32 at step P',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'No wreck yet (rendered with the runtime batch); sequence ticks are proposals']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'preexisting_files_checked': len(doc['files']),
        'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'boards': sorted(boards),
                      'seams_45deg': checks['4']['seam_max_level_and_pixels'],
                      'rest_vs_static': {f: c['rest_vs_accepted_static'] for f, c in checks.items()},
                      'preexisting_files_unchanged': len(doc['files'])}))


if __name__ == '__main__':
    main()
