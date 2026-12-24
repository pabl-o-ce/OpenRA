"""Validate the Crucible Spire effects (GitHub #22, gate A) and write native boards and GIFs.

Run after tools/spire_fx_visuals.py render --mode review (into art/spire-fx), --mode frames (into
art/spire-fx/animation and again into an isolated reproduction directory) and --mode verify (isolated).
The unchanged #26 helpers in tools/review_kiln_weapon_fx.py (receipt + provenance, rel, ownership-mask
test) and tools/review_emplacement.py (RGBA decode with untrimmed-margin check, board drawing) are
pointed at these assets through their module globals.

review_kiln_weapon_fx_animation.validate() is not reused: it treats every multi-frame asset as a
timeline and requires a fade-out, but spire-arc frames are engine step orientations, not time.
Checks here:
  - review and frames receipts complete, same source and scripts; review keys byte-identical (RGBA)
    to the full frames; exact inventories; no ownership-mask pixels
  - spire-arc: each frame's principal axis matches its TeslaZap step orientation (+-12 degrees),
    bright frames (0-3) thinner and brighter than dim frames (4-7)
  - spire-impact: no held frames, fades out (last/peak alpha <= .25)
  - verify and full-frame reproductions identical (decoded RGBA); preservation baseline
arc-preview.gif re-implements the TeslaZapRenderable step walk (fixed seed) to show the segments
tiled from the Spire emitter to a target. Illustrative only; in-game screenshots come at G.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import tempfile

import review_emplacement as r
import review_kiln_weapon_fx as k

MOD = r.MOD
ART = MOD / 'art/spire-fx'
ANIM = ART / 'animation'
TOWER = MOD / 'art/crucible-spire-animation/frames'
ARC, IMPACT = 'spire-arc', 'spire-impact'
SPECS = {ARC: (8, 1, 32, 40), IMPACT: (6, 1, 64, 40)}
REVIEW = {ARC: list(range(8)), IMPACT: [0, 1, 2, 3, 5]}
HERO = {ARC: 0, IMPACT: 1}
VERIFY = [(ARC, 3), (ARC, 5), (IMPACT, 2)]
ORIENT_DEG = {0: -45, 1: 0, 2: 90, 3: 45}      # image-space axis angle (y down) per step orientation
k.ART, k.SOURCE, k.SPECS = ART, MOD / 'art/source/effects/spire-fx.blend', SPECS
k.RENDERERS = ('spire_fx_visuals.py', 'kiln_weapon_fx_visuals.py', 'refine_visuals.py', 'provenance.py')
# TeslaZapRenderable.Steps: dx, dy, sprite offset x, y, frame.
STEPS = [(8, 8, 4, 4, 0), (-8, -8, -4, -4, 0), (8, 0, 4, 4, 1), (-8, 0, -4, 4, 1),
         (0, 8, 4, 4, 2), (0, -8, 4, -4, 2), (-8, 8, -4, 4, 3), (8, -8, 4, -4, 3)]


def axis_angle(data, size):
    """Alpha-weighted principal axis angle in image space, degrees in (-90, 90]."""
    pts = [(i % size, i // size, a) for i, a in enumerate(data[3::4]) if a > 16]
    w = sum(a for *_, a in pts)
    mx, my = sum(x*a for x, _, a in pts) / w, sum(y*a for _, y, a in pts) / w
    sxx = sum((x-mx)**2*a for x, _, a in pts) / w
    syy = sum((y-my)**2*a for _, y, a in pts) / w
    sxy = sum((x-mx)*(y-my)*a for x, y, a in pts) / w
    angle = math.degrees(.5 * math.atan2(2*sxy, sxx - syy))
    # image y is down; report the axis with screen-down positive like the engine steps
    minor = (sxx + syy) / 2 - math.sqrt(((sxx - syy) / 2)**2 + sxy**2)    # minor-axis variance
    return round(-angle if angle != -90 else 90, 1), round(math.sqrt(max(minor, 0)), 2)


def validate(verification, reproduction):
    verification = r.isolated_verification(verification, ART)
    reproduction = r.isolated_verification(reproduction, ART)
    review = json.loads((ART / 'review-status.json').read_text())
    keys = {k.rel(a, 0, s) for a, steps in REVIEW.items() for s in steps}
    expected = keys | {k.rel(a, 0, s, True) for a, s in HERO.items()}
    k.check_receipt(review, len(expected))
    if set(review['outputs']) != expected:
        raise ValueError('Unexpected review receipt')
    frames_status = json.loads((ANIM / 'frames-status.json').read_text())
    full = {k.rel(a, 0, s) for a, (n, *_) in SPECS.items() for s in range(n)}
    k.check_receipt(frames_status, len(full))
    if set(frames_status['outputs']) != full:
        raise ValueError('Unexpected frames receipt')
    if frames_status['source_sha256'] != review['source_sha256'] or frames_status['scripts'] != review['scripts']:
        raise ValueError('Frames not rendered from the reviewed source/scripts')
    found = {str(p.relative_to(ANIM)) for p in (ANIM / 'frames').rglob('*.png')}
    if found != full:
        raise ValueError('Unexpected frame files: ' + repr(found ^ full))
    decoded, frames = {}, {}
    for name in sorted(full):
        data, bounds = r.rgba(ANIM / name, SPECS[name.split('/')[1]][2])
        if k.mask_pixels(data):
            raise ValueError('Ownership-mask coloured pixels in an effect: ' + name)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ANIM / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds, 'alpha_sum': sum(data[3::4])}
    for name in sorted(keys):
        if r.rgba(ART / name, SPECS[name.split('/')[1]][2])[0] != decoded[name]:
            raise ValueError('Review key frame differs from the full frames: ' + name)
    for name in (n for n in expected if n.startswith('heroes/')):
        r.rgba(ART / name, SPECS[name.split('/')[1]][2] * 4)
    # Arc segments: orientation and bright/dim contrast.
    arc = {}
    for step in range(8):
        name = k.rel(ARC, 0, step)
        angle, width = axis_angle(decoded[name], 32)
        want = ORIENT_DEG[step % 4]
        diff = abs((angle - want + 90) % 180 - 90)
        if diff > 12:
            raise ValueError(f'{name}: axis {angle} deg, expected {want}')
        rgb = decoded[name]
        peak = max(rgb[i] + rgb[i+1] + rgb[i+2] for i in range(0, len(rgb), 4) if rgb[i+3] > 200)
        arc[name] = {'axis_deg': angle, 'expected_deg': want, 'half_width_px': width, 'peak_rgb_sum': peak}
    for step in range(4):
        b, d = arc[k.rel(ARC, 0, step)], arc[k.rel(ARC, 0, step + 4)]
        if not (b['half_width_px'] < d['half_width_px'] and b['peak_rgb_sum'] > d['peak_rgb_sum']):
            raise ValueError(f'Bright segment {step} not thinner/brighter than dim {step + 4}: {b} {d}')
    seq = [k.rel(IMPACT, 0, s) for s in range(SPECS[IMPACT][0])]
    for x, y in zip(seq, seq[1:]):
        if decoded[x] == decoded[y]:
            raise ValueError(f'Held frame: {x} == {y}')
    sums = [frames[n]['alpha_sum'] for n in seq]
    fade = round(sums[-1] / max(sums), 3)
    if fade > .25:
        raise ValueError(f'{IMPACT} does not fade out: {fade}')
    receipt = json.loads((verification / 'verify-status.json').read_text())
    k.check_receipt(receipt, len(VERIFY))
    if receipt['source_sha256'] != review['source_sha256'] or receipt['scripts'] != review['scripts']:
        raise ValueError('Verify source/scripts differ')
    for a, s in VERIFY:
        name = k.rel(a, 0, s)
        if r.rgba(verification / name, SPECS[a][2])[0] != decoded[name]:
            raise ValueError('Verify RGBA mismatch: ' + name)
    repro = json.loads((reproduction / 'frames-status.json').read_text())
    k.check_receipt(repro, len(full))
    if repro['source_sha256'] != review['source_sha256'] or repro['scripts'] != review['scripts']:
        raise ValueError('Reproduction source/scripts differ')
    for name in sorted(full):
        if r.rgba(reproduction / name, SPECS[name.split('/')[1]][2])[0] != decoded[name]:
            raise ValueError('Reproduction RGBA mismatch: ' + name)
    return review, frames, arc, fade


def zap_path(src, dst, rng):
    """TeslaZapRenderable.DrawZapWandering/DrawZap in screen px: returns [(x, y, frame)] sprite centres."""
    def pdf():      # WDist.FromPDF(r, 2): sum of 2 uniforms in [-1024,1024) / 2 ... as engine length units
        return (rng.randint(-1024, 1023) + rng.randint(-1024, 1023)) / 2

    def draw(a, b):
        dist = (b[0] - a[0], b[1] - a[1])
        q = (-dist[1], dist[0])
        c = -(a[0]*q[0] + a[1]*q[1])
        z, out = list(a), []
        while abs(b[0] - z[0]) > 5 or abs(b[1] - z[1]) > 5:
            here = (b[0]-z[0])**2 + (b[1]-z[1])**2
            cands = [t for t in STEPS if (b[0]-z[0]-t[0])**2 + (b[1]-z[1]-t[1])**2 < here]
            t = min(cands, key=lambda t: abs((z[0]+t[0])*q[0] + (z[1]+t[1])*q[1] + c))
            out.append((z[0] + t[2], z[1] + t[3], t[4]))
            z[0] += t[0]
            z[1] += t[1]
            if len(out) >= 1000:
                break
        return out, tuple(z)

    dist = (dst[0] - src[0], dst[1] - src[1])
    length = math.hypot(*dist)
    norm = (-dist[1] / length, dist[0] / length)

    def wander(f):
        off = pdf() * length / 4096
        return (src[0] + f*dist[0] + off*norm[0], src[1] + f*dist[1] + off*norm[1])

    points = [src] + ([wander(1/3), wander(2/3)] if rng.randrange(2) else [wander(1/2)]) + [dst]
    sprites, start = [], points[0]
    for p in points[1:]:
        segs, start = draw(start, p)
        sprites += segs
    return sprites


def gifs(arc_stats):
    products, references = [], {'art/environment/ground.png': r.sha(MOD / 'art/environment/ground.png')}
    with tempfile.TemporaryDirectory(prefix='spire-fx-review-') as tmp:
        tmp = Path(tmp)
        tile = tmp / 'ash.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)
        native = {}
        for a, (n, _, size, _) in SPECS.items():
            for s in range(n):
                p = tmp / f'{a}-{s}.png'
                r.run('magick', ANIM / k.rel(a, 0, s), '-resize', '50%', p)
                native[a, s] = (p, size // 2)

        # Segment board: bright and dim at native and 8x.
        board = ART / 'arc-segments.png'
        r.label_canvas(board, 640, 250, 'SPIRE ARC / TESLAZAP SEGMENTS',
                       'Frames 0-3 bright, 4-7 dim; per engine step: down-right, horizontal, vertical, down-left; 4x and native 16 px')
        for s in range(8):
            p8 = tmp / f'seg8-{s}.png'
            cell = tmp / 'cell.png'
            r.run('magick', '-size', '64x64', 'tile:' + str(tile), cell)
            r.run('magick', native[ARC, s][0], '-filter', 'point', '-resize', '400%', p8)
            r.paste(cell, p8, 0, 0)
            r.paste(board, cell, 20 + 76*s, 80)
            r.paste(board, native[ARC, s][0], 44 + 76*s, 160)
            r.note(board, ('bright ' if s < 4 else 'dim ') + str(s % 4), 24 + 76*s, 210)
        products.append(board)

        # Arc preview: tower charge, three zaps re-rolled per frame (as the engine does), impact at the target.
        w, h, zoom = 260, 150, 2
        tower_x, tower_y = 10, 18
        idle = TOWER / 'idle/00/00.png'
        emitter = emitter_point(TOWER / 'active/00/06.png')
        src = (tower_x + emitter[0] / 2, tower_y + emitter[1] / 2)
        dst = (tower_x + 64 + 6*24, tower_y + 92)           # six cells to the right, ground level
        rng = random.Random(22)
        seq = [('active', s, None, None) for s in range(6)]
        seq += [('active', 6, 'zap', 0), ('active', 7, 'zap', 1), ('active', 8, None, 2)]
        seq += [('idle', s % 8, None, 3 + s) for s in range(3)] + [('idle', 3, None, None)]
        frames = []
        for i, (layer, step, zap, impact) in enumerate(seq):
            p = tmp / f'preview-{i}.png'
            t = TOWER / layer / '00' / f'{step:02d}.png'
            args = ['magick', '-size', f'{w}x{h}', 'tile:' + str(tile),
                    '(', t, '-resize', '50%', ')', '-geometry', f'+{tower_x}+{tower_y}', '-composite']
            if impact is not None:
                ip, isz = native[IMPACT, impact]
                args += [ip, '-geometry', f'+{int(dst[0] - isz/2)}+{int(dst[1] - isz/2)}', '-composite']
            if zap:
                for kind, count in (('dim', 2), ('bright', 1)):
                    for _ in range(count):
                        for x, y, f in zap_path(src, dst, rng):
                            sp, ssz = native[ARC, f + (4 if kind == 'dim' else 0)]
                            args += [sp, '-geometry', f'+{int(x - ssz/2)}+{int(y - ssz/2)}', '-compose', 'over',
                                     '-composite']
            args += ['-filter', 'point', '-resize', f'{zoom*100}%', p]
            r.run(*args)
            frames.append(p)
        out = ART / 'arc-preview.gif'
        args = ['magick', '-loop', '0']
        for i, p in enumerate(frames):
            args += ['-delay', '10' if i < len(frames) - 1 else '80', p]
        r.run(*args, out)
        products.append(out)

        out = ART / 'impact.gif'
        args = ['magick', '-loop', '0', '-dispose', 'previous']
        for s in range(SPECS[IMPACT][0]):
            p = tmp / f'imp-{s}.png'
            r.run('magick', '-size', '48x48', 'tile:' + str(tile), native[IMPACT, s][0], '-gravity', 'center',
                  '-compose', 'over', '-composite', '-filter', 'point', '-resize', '400%', p)
            args += ['-delay', '4', p]
        blank = tmp / 'blank.png'
        r.run('magick', '-size', '48x48', 'tile:' + str(tile), '-filter', 'point', '-resize', '400%', blank)
        r.run(*args, '-delay', '50', blank, out)
        products.append(out)
    references['art/crucible-spire-animation/frames (tower, gate A render)'] = 'see review_spire_animation manifest'
    return products, references, {'emitter_px_native': [emitter[0] / 2, emitter[1] / 2], 'target_cells': 6}


def emitter_point(path):
    """Centroid of the near-white flash pixels in the upper half of a 256 px tower frame."""
    data, _ = r.rgba(path, 256)
    pts = [(i % 256, i // 256) for i in range(256*128)
           if data[4*i+3] > 200 and min(data[4*i:4*i+3]) > 200]
    if not pts:
        raise ValueError('No emitter flash found in ' + str(path))
    return (sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--reproduction-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--intentional', nargs='*', default=[])
    args = parser.parse_args()
    review, frames, arc, fade = validate(args.verification_dir, args.reproduction_dir)
    doc = json.loads(args.baseline.read_text())
    altered = [n for n, h in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    unexpected = [n for n in altered if n not in args.intentional]
    if unexpected:
        raise ValueError('Preexisting files changed: ' + repr(unexpected))
    products, references, preview = gifs(arc)
    manifest = {
        'assets': ['fc-spire-arc', 'fc-spire-impact'], 'issue': 22, 'status': 'offline animation review only (gate A)',
        'source': str(k.SOURCE.relative_to(MOD)), 'source_sha256': review['source_sha256'],
        'renderer_scripts': review['scripts'], 'blender': review['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_spire_fx.py', 'review_kiln_weapon_fx.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'spire-arc': {'frames': 8, 'frame_px': 32, 'scale': .5, 'offset': [0, 0],
                                   'sequences': {'bright': {'Start': 0, 'Length': 4}, 'dim': {'Start': 4, 'Length': 4}},
                                   'frame_order': 'TeslaZapRenderable.Steps frame index: 0 \\, 1 -, 2 |, 3 /',
                                   'projectile': 'TeslaZap'},
                     'spire-impact': {'frames': 6, 'frame_px': 64, 'tick_ms': 40, 'scale': .5, 'offset': [0, 0]},
                     'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'preview': preview,
        'checks': {'review_keys_identical_to_frames': True, 'arc_orientation': arc, 'impact_fade': fade,
                   'impact_no_held_frames': True, 'no_ownership_mask_pixels': True,
                   'verify_and_reproduction_rgba_identical': True},
        'runtime_changed': False, 'in_game_verified': False}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline), 'baseline_commit': doc.get('base_commit'),
        'preexisting_files_checked': len(doc['files']), 'changed_intentional': altered, 'runtime_changed': False},
        indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'arc_axes': {n: v['axis_deg'] for n, v in arc.items()},
                      'impact_fade': fade, 'intentional_changes': altered, 'products': [p.name for p in products]}))


if __name__ == '__main__':
    main()
