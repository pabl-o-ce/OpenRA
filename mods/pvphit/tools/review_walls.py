"""Validate the Kiln walls static review (GitHub #23 step S) and compose native-size boards.

    python3 tools/review_walls.py --verification-dir DIR --baseline DIR [--intentional FILE ...]
    python3 tools/review_walls.py --draft DIR        boards from a draft render, no validation

Checks both walls (tools/walls_visuals.py): complete receipts, untrimmed margins, 48 distinct frames,
ownership plates in every shape, ember glow only on the damaged Baffle Wall, byte-identical saved-source
reproduction, and the join test: every valid neighbour pair in every stage combination, placed one cell
apart as the game does, must have no see-through gap. The largest brightness step near the seam is only
reported (cap edges and bead lines count too), so judge the match on sample-base.png. Offline review only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/walls'
WALLS = {'baffle': 'BAFFLE WALL', 'fender': 'KILN FENDER'}
STAGES = ('idle', 'scratched', 'damaged')
RENDERERS = {'flak_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py', 'emplacement_visuals.py',
             'walls_visuals.py', 'army_gothic_parts.py'}
N, CELL, OFF_Y = 128, 48, -14                 # source pixels: canvas, one cell, sprite offset (0,-7) x 2
HEROES = {'baffle': ('idle/14', 'scratched/10', 'damaged/10'), 'fender': ('idle/14', 'scratched/14', 'damaged/14')}
GROUND = {'ash': 0, 'concrete': 4}


def load(path, w=N, h=N):
    raw = subprocess.check_output(['magick', str(path), '-crop', f'{w}x{h}+0+0', '+repage', '-depth', '8', 'RGBA:-'])
    return np.frombuffer(raw, np.uint8).reshape(h, w, 4).astype(np.float32) / 255


def over(canvas, sprite, x, y):
    """Alpha-over sprite with its top-left at (x, y) on an RGBA canvas (straight alpha), clipped."""
    h, w = sprite.shape[:2]
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, canvas.shape[1]), min(y + h, canvas.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    s, c = sprite[y0-y:y1-y, x0-x:x1-x], canvas[y0:y1, x0:x1]
    a, ca = s[..., 3:], c[..., 3:]
    out = a + ca * (1 - a)
    c[..., :3] = np.where(out > 0, (s[..., :3] * a + c[..., :3] * ca * (1 - a)) / np.maximum(out, 1e-6), 0)
    c[..., 3:] = out


def place(canvas, sprite, col, row, off_y=OFF_Y, off_x=0):
    """Draw a sprite centred on a cell with its source-pixel offset, as the engine does."""
    h, w = sprite.shape[:2]
    over(canvas, sprite, int(col * CELL + CELL / 2 - w / 2 + off_x), int(row * CELL + CELL / 2 - h / 2 + off_y))


def save(path, image):
    h, w = image.shape[:2]
    subprocess.run(['magick', '-size', f'{w}x{h}', '-depth', '8', 'RGBA:-', str(path)], check=True,
                   input=(np.clip(image, 0, 1) * 255 + .5).astype(np.uint8).tobytes())


def ground(cols, rows, kind):
    tile = load_crop(MOD / 'art/environment/ground.png', GROUND[kind] * 24, 24)
    tile[..., 3] = 1
    return np.tile(tile.repeat(2, 0).repeat(2, 1), (rows, cols, 1)).copy()


def load_crop(path, x, size, y=0):
    raw = subprocess.check_output(['magick', str(path), '-crop', f'{size}x{size}+{x}+{y}', '+repage', '-depth', '8',
                                   'RGBA:-'])
    return (np.frombuffer(raw, np.uint8).reshape(size, size, 4).astype(np.float32) / 255).copy()


def tint(sprite, color='red'):
    data, _ = r.recolor((sprite * 255 + .5).astype(np.uint8).tobytes(), r.COLORS[color])
    return np.frombuffer(data, np.uint8).reshape(sprite.shape).astype(np.float32) / 255


def native(image):
    """Average 2x2 source pixels (premultiplied) = normal game zoom."""
    p = image.copy()
    p[..., :3] *= p[..., 3:]
    p = (p[0::2, 0::2] + p[1::2, 0::2] + p[0::2, 1::2] + p[1::2, 1::2]) / 4
    p[..., :3] /= np.maximum(p[..., 3:], 1e-6)
    return p


def masks(cells):
    return {(x, y): sum(bit for bit, dx, dy in ((1, 0, -1), (2, 1, 0), (4, 0, 1), (8, -1, 0)) if (x+dx, y+dy) in cells)
            for x, y in cells}


# --- validation ----------------------------------------------------------------------

def check_receipt(state, source, total):
    if state.get('running') or state.get('error') or state.get('done') != total or state.get('total') != total:
        raise ValueError('Render batch incomplete')
    if state['source_sha256'] != r.sha(source):
        raise ValueError('Source changed since rendering')
    if set(state['scripts']) != RENDERERS:
        raise ValueError('Unexpected renderer dependency set')
    for name, digest in state['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer changed since rendering: ' + name)


def ember(s):
    """Bright saturated orange, well above any firebrick or brass tone."""
    return int(((s[..., 3] > .8) & (s[..., 0] > .80) & (s[..., 1] < .62) & (s[..., 2] < .30)).sum())


def join_test(frames, rise):
    """Pairs of neighbours at cell spacing. Returns pairs checked and the worst seam numbers."""
    # Rows (columns) that belong to the wall itself, from the intact straight piece: fallen debris is not a wall.
    wall_rows = frames['idle', 10][:, N//2-CELL//2+3:N//2+CELL//2-3, 3].min(1) > .98
    wall_cols = frames['idle', 5][N//2-10:N//2+20, :, 3].min(0) > .98
    checked, worst_step, lines = 0, 0., N
    for bit, other, axis in ((2, 8, 'x'), (4, 1, 'y')):
        for stage in STAGES:
            for m in range(16):
                if not m & bit:
                    continue
                a = frames[stage, m]
                for stage2 in STAGES:
                    for m2 in range(16):
                        if not m2 & other:
                            continue
                        c = np.zeros((N + CELL, N + CELL, 4), np.float32)
                        over(c, a, 0, 0)
                        over(c, frames[stage2, m2], CELL if axis == 'x' else 0, CELL if axis == 'y' else 0)
                        # Lines that are solid just inside both cells must stay solid all the way across.
                        n = frames[stage2, m2]
                        if axis == 'x':
                            seam = N // 2 + CELL // 2
                            solid = (a[:, seam-6:seam-3, 3].min(1) > .98) & (n[:, seam-CELL+3:seam-CELL+6, 3].min(1) > .98) & wall_rows
                            across = c[:N, seam-6:seam+6][solid]
                            step = np.abs(np.diff(across[:, 4:8, :3].mean((0, 2)))).max()
                        else:
                            seam = N // 2 + 14 + CELL // 2      # the raised top meets its neighbour `rise` px higher
                            top = seam - rise
                            solid = (a[top-3:top, :, 3].min(0) > .98) & (n[seam-CELL+1:seam-CELL+4, :, 3].min(0) > .98) & wall_cols
                            across = c[top-3:seam+4, :N][:, solid].transpose(1, 0, 2)
                            step = np.abs(np.diff(across[..., :3].mean((0, 2)))).max()
                        hole = across[..., 3].min(initial=1)
                        lines = min(lines, int(solid.sum()))
                        if hole < .98 or not solid.any():
                            raise ValueError(f'Gap at the join: {axis} {stage} {m} / {stage2} {m2}: {hole:.2f}')
                        worst_step = max(worst_step, float(step))
                        checked += 1
    return checked, round(worst_step, 4), lines


def validate(verification):
    report = {}
    for wall in WALLS:
        art, source = ART / wall, MOD / f'art/source/walls/{wall}.blend'
        status = json.loads((art / 'review-status.json').read_text())
        check_receipt(status, source, 51)
        expected = {f'frames/{s}/{m:02d}.png' for s in STAGES for m in range(16)} | \
                   {f'heroes/{n}.png' for n in HEROES[wall]}
        found = {str(p.relative_to(art)) for folder in ('frames', 'heroes') for p in (art / folder).rglob('*.png')}
        if set(status['outputs']) != expected or found != expected:
            raise ValueError(f'Unexpected frame files: {wall}')
        verify = r.isolated_verification(verification / wall, ART)
        receipt = json.loads((verify / 'verify-status.json').read_text())
        check_receipt(receipt, source, 48)
        frames, listing, seen = {}, {}, set()
        for name in sorted(n for n in expected if n.startswith('frames')):
            data, bounds = r.rgba(art / name, N)
            if data != r.rgba(verify / name, N)[0]:
                raise ValueError(f'Saved-source RGBA mismatch: {wall} {name}')
            digest = hashlib.sha256(data).hexdigest()
            if digest in seen:
                raise ValueError(f'Duplicate frame: {wall} {name}')
            seen.add(digest)
            team = r.recolor(data, r.COLORS['blue'])[1]
            sprite = np.frombuffer(data, np.uint8).reshape(N, N, 4).astype(np.float32) / 255
            _, stage, mask = name[:-4].split('/')
            glow = ember(sprite)
            if (glow > 0) != (wall == 'baffle' and stage == 'damaged'):
                raise ValueError(f'Ember glow wrong: {wall} {name}: {glow} px')
            if team < 12:
                raise ValueError(f'Too little ownership colour: {wall} {name}: {team} px')
            frames[stage, int(mask)] = sprite
            listing[name] = {'sha256': r.sha(art / name), 'rgba_sha256': digest, 'alpha_bounds': bounds,
                             'team_pixels': team, 'ember_pixels': glow}
        pairs, step, lines = join_test(frames, {'baffle': 25, 'fender': 16}[wall])
        report[wall] = {'source_sha256': status['source_sha256'], 'scripts': status['scripts'], 'cell_units': status['cell'],
                        'frames': listing, 'reproduced': 48, 'join_pairs': pairs, 'largest_seam_step': step,
                        'fewest_solid_lines': lines}
    return report


# --- boards ----------------------------------------------------------------------------

def frames_from(root):
    return {w: {(s, m): load(root / w / 'frames' / s / f'{m:02d}.png') for s in STAGES for m in range(16)}
            for w in WALLS}


def text_board(path, size, title, subtitle, items, notes, tmp):
    r.label_canvas(path, *size, title, subtitle)
    for i, (image, x, y) in enumerate(items):
        p = tmp / f'{path.stem}-{i}.png'
        save(p, image)
        r.paste(path, p, x, y)
    for note in notes:
        r.note(path, *note)
    return path


LAYOUT = ('BBBBBBBBB...FFFFFF',
          'B...B...B...F..F.F',
          'B...B...B...F..F.F',
          'BBBBBBB.BB..FFFFFF',
          '....B...........F.',
          'B.BBB.B..FFF.FF.F.',
          '....B.....F.......')


def layout(frames, kind, damage):
    rows, cols = len(LAYOUT), len(LAYOUT[0])
    canvas = ground(cols, rows + 1, kind)
    walls = {w: masks({(x, y) for y, line in enumerate(LAYOUT) for x, ch in enumerate(line) if ch == w[0].upper()})
             for w in WALLS}
    for y in range(rows):
        for w, cells in walls.items():
            for (cx, cy), m in sorted(cells.items()):
                if cy == y:
                    stage = STAGES[(0, 0, 1, 0, 2, 0, 0, 1, 2)[(cx * 5 + cy * 3) % 9]] if damage else 'idle'
                    place(canvas, tint(frames[w][stage, m]), cx, cy + .5)
    return canvas


def boards(root, out, tmp):
    frames, products = frames_from(root), []
    for w, title in WALLS.items():
        canvas = ground(16 * 2, 3 * 2 + 1, 'concrete')[:, :16 * 88]
        canvas = np.tile(canvas, (2, 1, 1))[:3 * 104 + 8]
        for si, s in enumerate(STAGES):
            for m in range(16):
                over(canvas, frames[w][s, m], m * 88 - 20, si * 104 - 8)
        notes = [(f'{m}', 20 + m * 88 + 38, 76 + 3 * 104 + 24, 12) for m in range(16)]
        products.append(text_board(out / f'{w}-shapes.png', (16 * 88 + 40, 430), f'{title} / 16 SHAPES x 3 STAGES',
                                   '2x zoom. Rows: idle, scratched, damaged. Number = neighbours: 1 north + 2 east + 4 south + 8 west',
                                   [(canvas, 20, 68)], notes, tmp))
    a, c = layout(frames, 'ash', False), layout(frames, 'concrete', True)
    h, wd = a.shape[0], a.shape[1]
    products.append(text_board(out / 'sample-base.png', (wd + wd // 2 + 60, 2 * h + 130), 'SAMPLE BASE / JOINS AND GAPS',
                               'Left: 2x zoom. Right: normal game zoom. Top: intact on ash. Bottom: mixed damage on concrete. Red ownership preview',
                               [(a, 20, 70), (native(a), wd + 40, 70), (c, 20, h + 95), (native(c), wd + 40, h + 95)], [], tmp))
    # Size next to accepted assets.
    items = []
    for kind in GROUND:
        g = ground(22, 5, kind)
        for x in range(4):
            place(g, tint(frames['baffle']['idle', (2, 10, 10, 8)[x]]), 1 + x, 3)
        for x in range(4):
            place(g, tint(frames['fender']['idle', (2, 10, 10, 8)[x]]), 6 + x, 3)
        for i, name in enumerate(('wall-a', 'wall-b')):
            place(g, load(MOD / f'art/environment/props/{name}.png'), 11 + i * 2, 3)
        gate = load_crop(MOD / 'art/emplacements/gatewatch-runtime/idle.png', 0, 256)
        over(gate, load_crop(MOD / 'art/emplacements/gatewatch-runtime/turret.png', 1024, 256), 0, 0)
        place(g, tint(gate), 15.5, 2.5, -28)
        place(g, tint(load_crop(MOD / 'art/motion/tank/body.png', 512, 128)), 18, 3)
        place(g, tint(load_crop(MOD / 'art/heavy/tank/turret.png', 512, 128)), 18, 3)
        trooper = MOD / 'art/army-expansion-infantry-runtime/trooper/stand.png'
        size = int(r.run('magick', 'identify', '-format', '%h', trooper))
        place(g, tint(load_crop(trooper, 0, size)), 20, 3, -24)
        items.append(g)
    gh, gw = items[0].shape[:2]
    products.append(text_board(out / 'size-comparison.png', (gw + 40, 2 * gh + gh // 2 + 130), 'SIZE AND CONTRAST',
                               'Baffle Wall, Kiln Fender, the existing scenery walls, Gatewatch, K-6 tank, Trooper. 2x zoom; bottom row normal zoom',
                               [(items[0], 20, 70), (items[1], 20, 80 + gh), (native(items[0]), 20, 95 + 2 * gh),
                                (native(items[1]), 40 + gw // 2, 95 + 2 * gh)], [], tmp))
    rows = []
    for color in r.COLORS:
        g = np.concatenate([ground(9, 3, 'ash'), ground(9, 3, 'concrete')], 1)
        for base in (0, 9):
            for x in range(4):
                place(g, tint(frames['baffle']['idle', (2, 10, 14, 8)[x]], color), base + x, 1)
                place(g, tint(frames['fender']['idle', (2, 10, 14, 8)[x]], color), base + 4.5 + x, 1)
            place(g, tint(frames['baffle']['idle', 1], color), base + 2, 2)
            place(g, tint(frames['fender']['idle', 1], color), base + 6.5, 2)
        rows.append(g)
    rh, rw = rows[0].shape[:2]
    products.append(text_board(out / 'ownership.png', (rw + 40, len(rows) * (rh + 8) + 80), 'OWNERSHIP COLOURS',
                               'Offline preview at 2x zoom, on ash and concrete; not the game shader',
                               [(g, 20, 70 + i * (rh + 8)) for i, g in enumerate(rows)], [], tmp))
    for w, title in WALLS.items():
        items, notes = [], []
        for i, (name, label) in enumerate(zip(HEROES[w], ('intact', 'scratched', 'damaged'))):
            p = root / w / 'heroes' / f'{name}.png'
            if not p.exists():
                continue
            items.append((load(p, 768, 768)[96:704, 96:672], 10 + i * 580, 66))
            notes.append((label, 40 + i * 580, 690, 16))
        if items:
            products.append(text_board(out / f'{w}-close-up.png', (1760, 710), f'{title} / CLOSE-UP',
                                       'Kiln Directorate walls (GitHub #23), original artwork, not in the game yet',
                                       items, notes, tmp))
    return products


def main():
    import tempfile
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--draft', type=Path)
    p.add_argument('--verification-dir', type=Path)
    p.add_argument('--baseline', type=Path)
    p.add_argument('--intentional', nargs='*', default=[])
    a = p.parse_args()
    with tempfile.TemporaryDirectory(prefix='walls-review-') as tmp:
        if a.draft:
            for path in boards(a.draft, a.draft, Path(tmp)):
                print(path)
            return
        if not a.verification_dir or not a.baseline:
            p.error('--verification-dir and --baseline are required')
        report = validate(a.verification_dir)
        compare = subprocess.run([sys.executable, str(MOD / 'tools/expansion_preservation.py'), 'compare', str(a.baseline)]
                                 + (['--intentional', *a.intentional] if a.intentional else []),
                                 cwd=MOD, capture_output=True, text=True)
        print(compare.stdout[-1500:], compare.stderr[-800:])
        if compare.returncode:
            raise SystemExit('Preservation compare failed')
        products = boards(ART, ART, Path(tmp))
    manifest = {'walls': report, 'preservation': {'baseline': a.baseline.name, 'intentional': a.intentional, 'passed': True},
                'reviewer_sha256': r.sha(Path(__file__)), 'boards': {q.name: r.sha(q) for q in products}}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    for w, v in report.items():
        print(f"{w}: 48 frames, reproduced {v['reproduced']}, joins {v['join_pairs']}, seam step {v['largest_seam_step']}, solid lines >= {v['fewest_solid_lines']}")
    print('PASS')


if __name__ == '__main__':
    main()
