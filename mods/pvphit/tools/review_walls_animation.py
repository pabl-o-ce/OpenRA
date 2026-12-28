"""Validate the Kiln walls build-up (GitHub #23 step A) and write GIFs and a stage board.

    python3 tools/review_walls_animation.py --verification-dir DIR --baseline DIR [--intentional FILE ...]

Uses the compose helpers of tools/review_walls.py. Checks both walls: complete receipts from the accepted
step S source, 80 frames each, margins, byte-identical reproduction, every stage differs from the one before
it, the covered area never shrinks, and stage 5 equals the accepted idle frame outside the ownership plates.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

import review_emplacement as r
import review_walls as w

MOD = r.MOD
ART = MOD / 'art/walls-animation'
STAGES, TICK_MS = 5, 80
RENDERERS = w.RENDERERS | {'walls_animation.py'}


def near(mask, px):
    """Grow a boolean image by px pixels."""
    out = mask.copy()
    for _ in range(px):
        g = out.copy()
        g[1:] |= out[:-1]
        g[:-1] |= out[1:]
        g[:, 1:] |= out[:, :-1]
        g[:, :-1] |= out[:, 1:]
        out = g
    return out


def validate(verification):
    w.RENDERERS = RENDERERS
    report, frames = {}, {}
    for wall in w.WALLS:
        source = MOD / f'art/source/walls/{wall}.blend'
        accepted = json.loads((w.ART / wall / 'review-status.json').read_text())['source_sha256']
        if r.sha(source) != accepted:
            raise ValueError(f'Source is not the accepted step S source: {wall}')
        status = json.loads((ART / wall / 'review-status.json').read_text())
        w.check_receipt(status, source, 80)
        verify = r.isolated_verification(verification / wall, ART)
        w.check_receipt(json.loads((verify / 'verify-status.json').read_text()), source, 80)
        expected = {f'frames/make/{s:02d}-{m:02d}.png' for s in range(STAGES) for m in range(16)}
        found = {str(p.relative_to(ART / wall)) for p in (ART / wall / 'frames').rglob('*.png')}
        if set(status['outputs']) != expected or found != expected:
            raise ValueError(f'Unexpected frame files: {wall}')
        worst_loss, worst_jump = 0, 0.
        for m in range(16):
            previous = None
            for s in range(STAGES):
                name = f'frames/make/{s:02d}-{m:02d}.png'
                data, _ = r.rgba(ART / wall / name, w.N)
                if data != r.rgba(verify / name, w.N)[0]:
                    raise ValueError(f'Saved-source RGBA mismatch: {wall} {name}')
                image = np.frombuffer(data, np.uint8).reshape(w.N, w.N, 4).astype(np.float32) / 255
                if previous is not None:
                    if np.abs(image - previous).max() < .1:
                        raise ValueError(f'Stage does not change: {wall} {name}')
                    lost = int(((previous[..., 3] > .9) & (image[..., 3] < .5)).sum())
                    worst_loss = max(worst_loss, lost)
                    if lost:
                        raise ValueError(f'Covered area shrinks: {wall} {name}: {lost} px')
                frames[wall, s, m] = previous = image
            idle = w.load(w.ART / wall / f'frames/idle/{m:02d}.png')
            green = (idle[..., 1] > idle[..., 0] * 1.35) & (idle[..., 1] > idle[..., 2] * 1.35) & (idle[..., 3] > 0)
            diff = np.abs(idle * idle[..., 3:] - previous * previous[..., 3:]).max(-1)
            if diff.max() < .1:
                raise ValueError(f'Stage 5 equals idle: {wall} {m}')
            # The plates also shade and reflect on the parts right next to them, so allow a small border.
            jump = float(diff[~near(green, 4)].max())
            worst_jump = max(worst_jump, jump)
            if jump > .12:
                raise ValueError(f'Stage 5 does not match idle outside the plates: {wall} {m}: {jump:.3f}')
            frames[wall, STAGES, m] = idle
        report[wall] = {'source_sha256': status['source_sha256'], 'scripts': status['scripts'], 'frames': 80,
                        'reproduced': 80, 'covered_pixels_lost': worst_loss, 'largest_change_to_idle': round(worst_jump, 4),
                        'sha256': {n: r.sha(ART / wall / n) for n in sorted(expected)}}
    return report, frames


# Each scene: (columns, rows, existing cells, new cells); drawn once per wall.
SCENES = (
    ('single', 3, 3, (), ((1, 1),)),
    ('line', 12, 3, ((1, 1),), tuple((x, 1) for x in range(2, 11))),
    ('corner', 6, 6, ((1, 1), (2, 1), (3, 1)), ((4, 1), (4, 2), (4, 3), (4, 4))),
    ('junction', 7, 6, tuple((x, 1) for x in range(1, 6)), ((3, 2), (3, 3), (3, 4))),
)


def moment(frames, wall, cols, rows, old, new, step, kind):
    """step -1: before placing; 0-4: build stages; 5: finished."""
    canvas = w.ground(cols, rows, kind)
    cells = set(old) | (set(new) if step >= 0 else set())
    shapes = w.masks(cells)
    for x, y in sorted(cells, key=lambda c: (c[1], c[0])):
        stage = STAGES if (x, y) in old else step
        sprite = frames[wall, stage, shapes[x, y]]
        if stage == STAGES:
            sprite = w.tint(sprite)
        w.place(canvas, sprite, x, y)
    return canvas


def gif(path, images, delays, tmp):
    args = ['magick']
    for i, (image, delay) in enumerate(zip(images, delays)):
        p = tmp / f'{path.stem}-{i}.png'
        w.save(p, image)
        args += ['-delay', str(delay), str(p)]
    subprocess.run(args + ['-loop', '0', '-layers', 'OptimizePlus', str(path)], check=True)
    return path


def boards(frames, tmp):
    products = []
    delays = [70] + [TICK_MS // 10] * STAGES + [130]
    for name, cols, rows, old, new in SCENES:
        steps = [np.concatenate([moment(frames, wall, cols, rows, old, new, s, kind)
                                 for wall, kind in (('baffle', 'ash'), ('fender', 'concrete'))], 0 if cols > 8 else 1)
                 for s in range(-1, STAGES + 1)]
        products.append(gif(ART / f'native-{name}-2x.gif', steps, delays, tmp))
        products.append(gif(ART / f'native-{name}.gif', [w.native(s) for s in steps], delays, tmp))
    items, notes, y = [], [], 70
    for wall in w.WALLS:
        for name, cols, rows, old, new in (SCENES[2], ('line', 7, 3, ((1, 1),), tuple((x, 1) for x in range(2, 6)))):
            for s in range(STAGES + 1):
                items.append((moment(frames, wall, cols, rows, old, new, s, 'concrete')[24:-24, 24:-24], 20 + s * 300, y))
            y += rows * 48 - 40
    for s in range(STAGES + 1):
        notes.append((f'stage {s + 1}, {s * TICK_MS} ms' if s < STAGES else f'finished, {STAGES * TICK_MS} ms',
                      24 + s * 300, y + 18, 13))
    products.append(w.text_board(ART / 'build-up-stages.png', (6 * 300 + 30, y + 36), 'KILN WALLS / BUILD-UP',
                                 '2x zoom. A corner and a line joining finished segments; the finished ones show the red ownership preview',
                                 items, notes, tmp))
    return products


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--verification-dir', type=Path, required=True)
    p.add_argument('--baseline', type=Path, required=True)
    p.add_argument('--intentional', nargs='*', default=[])
    a = p.parse_args()
    report, frames = validate(a.verification_dir)
    compare = subprocess.run([sys.executable, str(MOD / 'tools/expansion_preservation.py'), 'compare', str(a.baseline)]
                             + (['--intentional', *a.intentional] if a.intentional else []),
                             cwd=MOD, capture_output=True, text=True)
    if compare.returncode:
        raise SystemExit('Preservation compare failed\n' + compare.stdout[-1500:] + compare.stderr[-800:])
    with tempfile.TemporaryDirectory(prefix='walls-animation-') as tmp:
        products = boards(frames, Path(tmp))
    manifest = {'walls': report, 'tick_ms': TICK_MS, 'frame_index': 'stage * 16 + neighbour mask',
                'preservation': {'baseline': a.baseline.name, 'intentional': a.intentional, 'passed': True},
                'reviewer_sha256': r.sha(Path(__file__)), 'products': {q.name: r.sha(q) for q in products}}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    for wall, v in report.items():
        print(f"{wall}: 80 frames reproduced, stage 5 to idle {v['largest_change_to_idle']}, lost {v['covered_pixels_lost']} px")
    print('PASS')


if __name__ == '__main__':
    main()
