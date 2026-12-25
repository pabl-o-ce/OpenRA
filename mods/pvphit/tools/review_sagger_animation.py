"""Validate the Sagger Troop Carrier offline animation and compose native-size reviews (gate A, GitHub #25).

Run after tools/sagger_animation.py render into art/sagger-animation and --samples into an isolated
reproduction directory. tools/review_flue_animation.py is imported unchanged; its receipt(), inventory(),
difference(), over(), turret_shift() and composite() are driven through its module globals (ART, SOURCE,
LENGTHS, RENDERERS), and its SEAM / ALIGN / RESIDUAL limits apply as they are.
Checks: both receipts complete with the same inputs and geometry, exact inventory, untrimmed alpha
margins, RGBA-identical reproduction, 8 distinct move poses per facing, loop seams, 5 distinct ramp poses
at the rear-visible facings, the engine composite of body + turret (closed: vs the rest render; open: vs
the accepted S ramp frames), the ownership mask on the body at every facing and none on turret or wreck.
Not a runtime packer.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import tempfile

import provenance  # noqa: F401  (hash dependency of the host receipt check)
import review_emplacement as r
import review_flue_animation as h
from review_kiln_weapon_fx import mask_pixels

MOD = r.MOD
ART = MOD / 'art/sagger-animation'
STATIC_ART = MOD / 'art/sagger'
STATIC = MOD / 'art/source/sagger/sagger.blend'
SOURCE = MOD / 'art/source/sagger/sagger-animated.blend'
SIZE, FACINGS, SAMPLE_FACINGS, TICK_MS = h.SIZE, h.FACINGS, h.SAMPLE_FACINGS, h.TICK_MS
RAMP_FACINGS, REAR_FACINGS, RAMP_MS = (4, 12, 20, 28), (12, 16, 20), 80
RECOIL_WDIST, RECOVERY_WDIST = 60, 9          # proposal for G: settles inside the 10-tick reload
RELOAD, RANGE_CELLS = 10, 4                   # accepted FCSaggerGun
MUZZLE = MOD / 'art/motion-effects/scout-muzzle.png'

h.ART, h.SOURCE = ART, SOURCE
h.LENGTHS = {'rest': 1, 'move': 8, 'move-closure': 1, 'body': 5, 'turret': 1, 'wreck': 1}
h.RENDERERS = ('sagger_animation.py', 'sagger_visuals.py') + h.RENDERERS
frame_path = h.frame_path


def drawn(decoded, facing, turret_facing, step, dx, dy):
    """Body step `step` with the turret layer placed at canvas offset (dx, dy)."""
    out = bytearray(decoded[frame_path('body', facing, step)])
    h.over(out, SIZE, SIZE, decoded[frame_path('turret', turret_facing, 0)], SIZE, SIZE, dx, dy)
    return bytes(out)


def fit(decoded, facing, pivot_y, step, reference):
    """Compare body + turret layers with a whole render.

    The host requires best fit == rounded projection. The Sagger pivot is only 1 canvas px off centre, so at
    diagonal facings the true offset (.74, .52 px) lies between pixels and a neighbour can win: 1 px is
    accepted here. In exchange the residual limit also applies at the engine's own placement.
    """
    projected, engine = h.turret_shift(facing, pivot_y, False), h.turret_shift(facing, pivot_y, True)
    best = min((h.difference(drawn(decoded, facing, facing, step, dx, dy), reference, 24)[1], (dx, dy))
               for dy in range(projected[1] - 3, projected[1] + 4)
               for dx in range(projected[0] - 3, projected[0] + 4))
    opaque = sum(1 for v in reference[3::4] if v)
    share = best[0]/opaque
    engine_share = h.difference(drawn(decoded, facing, facing, step, *engine), reference, 24)[1]/opaque
    error = max(abs(p - q) for p, q in zip(engine, best[1]))
    result = {'render_projection': projected, 'best_fit': best[1], 'engine': engine,
              'engine_error_canvas_px': error, 'residual_share': round(share, 4),
              'residual_share_at_engine': round(engine_share, 4)}
    if max(abs(p - q) for p, q in zip(projected, best[1])) > 1 or error > h.ALIGN_LIMIT \
            or max(share, engine_share) > h.RESIDUAL_LIMIT:
        raise ValueError(f'Engine composite out of limits at facing {facing}, body step {step}: {result}')
    return result


def validate(verification):
    verification = r.isolated_verification(verification, ART)
    expected = h.inventory(FACINGS)
    status = h.receipt(ART, expected)
    repro = h.receipt(verification, h.inventory(SAMPLE_FACINGS))
    for key in ('source_sha256', 'static_source_sha256', 'scripts', 'geometry'):
        if repro[key] != status[key]:
            raise ValueError('Reproduction differs in ' + key)
    if status['static_source_sha256'] != r.sha(STATIC):
        raise ValueError('Accepted static source changed')
    if {str(p.relative_to(ART)) for p in (ART / 'frames').rglob('*.png')} != expected:
        raise ValueError('Unexpected frame files')
    decoded, frames = {}, {}
    for name in sorted(expected):
        data, bounds = r.rgba(ART / name, SIZE)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds}
    for name in sorted(h.inventory(SAMPLE_FACINGS)):
        if r.rgba(verification / name, SIZE)[0] != decoded[name]:
            raise ValueError('Reproduction RGBA mismatch: ' + name)
    pivot_y = status['geometry']['turret_pivot_bu'][1]
    checks = {'loop_seams': {}, 'move_step_pixels': {}, 'rest_vs_static': {}, 'engine_composite': {},
              'engine_composite_ramp_open_vs_S': {}, 'mask_pixel_counts': {}}
    for f in FACINGS:
        move = [decoded[frame_path('move', f, s)] for s in range(8)]
        if len(set(move)) != 8:
            raise ValueError(f'Duplicate move poses at facing {f}')
        worst, count = h.difference(move[0], decoded[frame_path('move-closure', f, 0)])
        checks['loop_seams'][f] = {'max_channel': worst, 'pixels_over_8': count}
        if count > h.SEAM_LIMIT:
            raise ValueError(f'Move loop seam too large at facing {f}: {count}')
        checks['move_step_pixels'][f] = [h.difference(move[s], move[(s + 1) % 8])[1] for s in range(8)]
        rest = decoded[frame_path('rest', f, 0)]
        worst, count = h.difference(rest, r.rgba(STATIC_ART / f'frames/{f:02d}.png', SIZE)[0])
        checks['rest_vs_static'][f] = {'max_channel': worst, 'pixels_over_8': count}
        checks['engine_composite'][f] = fit(decoded, f, pivot_y, 0, rest)
        body = [decoded[frame_path('body', f, s)] for s in range(5)]
        if f in REAR_FACINGS and len(set(body)) != 5:
            raise ValueError(f'Duplicate ramp poses at facing {f}')
        if f in RAMP_FACINGS:
            checks['engine_composite_ramp_open_vs_S'][f] = fit(
                decoded, f, pivot_y, 4, r.rgba(STATIC_ART / f'ramp/{f:02d}.png', SIZE)[0])
        for s in range(5):
            checks['mask_pixel_counts'][f'body/{f:02d}/{s:02d}'] = r.recolor(body[s], r.COLORS['red'])[1]
        for layer in ('turret', 'wreck'):
            if mask_pixels(decoded[frame_path(layer, f, 0)]):
                raise ValueError(f'Ownership-mask pixels in the {layer} at facing {f}')
    return status, frames, decoded, checks


def gifs(status, decoded):
    products = []
    geo = status['geometry']
    pivot_y = geo['turret_pivot_bu'][1]
    with tempfile.TemporaryDirectory(prefix='sagger-anim-review-') as tmp:
        tmp = Path(tmp)
        tile = tmp / 'ash.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)
        n = [0]

        def fresh(kind):
            n[0] += 1
            return tmp / f'{kind}{n[0]:05d}.png'

        def png(data):
            p = fresh('f')
            r.write_png(p, r.recolor(data, r.COLORS['red'])[0], SIZE)
            return p

        def cell(sprites, w, height, zoom=1, extra=()):
            """sprites: [(canvas-scale png, x, y native px)] on ash; extra: raw magick draw args; then zoom."""
            out = fresh('c')
            args = ['magick', '-size', f'{w}x{height}', 'tile:' + str(tile)]
            for path, x, y in sprites:
                args += ['(', path, '-resize', '50%', ')', '-geometry', f'{x:+d}{y:+d}', '-compose', 'over', '-composite']
            r.run(*args, *extra, '-filter', 'point', '-resize', f'{zoom*100}%', out)
            return out

        def strip(paths):
            out = fresh('s')
            r.run('magick', *paths, '+append', out)
            return out

        def gif(name, frames, delays):
            args = ['magick', '-loop', '0']
            for p, d in zip(frames, delays):
                args += ['-delay', str(d), p]
            r.run(*args, ART / name)
            products.append(ART / name)

        moving = {(f, s): png(decoded[frame_path('move', f, s)]) for f in FACINGS for s in range(8)}
        for zoom, name in ((1, 'move.gif'), (2, 'move-2x.gif')):
            gif(name, [strip([cell([(moving[f, s], 8, 8)], 80, 80, zoom) for f in FACINGS]) for s in range(8)],
                [TICK_MS // 10]*8)

        # Ramp: closed, swing open, hold, snap shut (body + turret as the engine draws them).
        opened = [strip([cell([(png(drawn(decoded, f, f, s, *h.turret_shift(f, pivot_y))), 12, 12)], 88, 88, 2)
                         for f in RAMP_FACINGS]) for s in range(5)]
        gif('ramp.gif', opened, [100] + [RAMP_MS // 10]*3 + [150])

        gif('turret-traverse.gif', [cell([(png(h.composite(decoded, 4, t, pivot_y)), 16, 16)], 96, 96, 2)
                                    for t in FACINGS], [16]*8)

        # Fire (illustrative, 2x, facing 12): one barrel per 10-tick reload, alternating; puffs at 4c0.
        facing = 12
        t = math.radians(facing*11.25)
        fwd, right = (math.sin(t), math.cos(t)), (-math.cos(t), math.sin(t))
        muzzles = [tmp / f'muzzle-{i}.png' for i in range(6)]
        for i, p in enumerate(muzzles):
            r.run('magick', MUZZLE, '-crop', f'128x128+{i*128}+0', '+repage', p)
        W, H, ox, oy = 190, 170, 50, 115
        tx, ty = ox + round(fwd[0]*RANGE_CELLS*24), oy + round(fwd[1]*RANGE_CELLS*24)
        shift = h.turret_shift(facing, pivot_y)
        frames = []
        for tick in range(2*RELOAD):
            side, d = ('left', 'right')[tick // RELOAD], tick % RELOAD
            kick = max(RECOIL_WDIST - RECOVERY_WDIST*d, 0)*48/1024
            body = png(drawn(decoded, facing, facing, 0, shift[0] + round(-fwd[0]*kick), shift[1] + round(-fwd[1]*kick)))
            sprites = [(body, ox - 32, oy - 32)]
            if d < 6:
                m = geo['muzzles'][side]['bu']      # render projection: where the tips are on this sprite
                bx, by, bz = m[0], m[1], m[2]
                c, s = math.cos(t), math.sin(t)
                wx, wy = bx*c - by*s, bx*s + by*c
                q = h.PX_PER_BU/2
                sx, sy = wx*q, -(wy*math.cos(math.pi/4) + (bz - .75)*math.cos(math.pi/4))*q
                sprites.append((muzzles[d], round(ox + sx) - 32, round(oy + sy) - 32))
            extra = []
            if d < 4:
                px, py = tx + (-3, 4)[tick // RELOAD], ty + (3, -2)[tick // RELOAD]
                extra = ['-fill', f'rgba(214,190,140,{.85 - .2*d})', '-draw', f'circle {px},{py - d} {px + 1 + d*.6},{py - d}']
            frames.append(cell(sprites, W, H, 2, extra))
        gif('fire.gif', frames, [TICK_MS // 10]*len(frames))

        wreck = ART / 'wreck.png'
        r.run('magick', strip([cell([(ART / frame_path('wreck', f, 0), 8, 8)], 80, 80, 2) for f in FACINGS]), wreck)
        board = ART / 'rest-vs-static.png'
        r.run('magick', strip([cell([(png(r.rgba(STATIC_ART / f'frames/{f:02d}.png', SIZE)[0]), 8, 8)], 80, 80, 2) for f in FACINGS]),
              strip([cell([(png(decoded[frame_path('rest', f, 0)]), 8, 8)], 80, 80, 2) for f in FACINGS]), '-append', board)
        products += [wreck, board]
    return products


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--intentional', nargs='*', default=[])
    args = parser.parse_args()
    status, frames, decoded, checks = validate(args.verification_dir)
    doc = json.loads(args.baseline.read_text())
    altered = [n for n, digest in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != digest]
    if set(altered) - set(args.intentional):
        raise ValueError('Preexisting files changed: ' + repr(altered))
    products = gifs(status, decoded)
    composites = list(checks['engine_composite'].values()) + list(checks['engine_composite_ramp_open_vs_S'].values())
    manifest = {
        'asset': 'Sagger Troop Carrier (FC.SAGGER) animation', 'version': 1, 'issue': 25,
        'status': 'offline animation review only (gate A)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'static_source_sha256': status['static_source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_sagger_animation.py', 'review_flue_animation.py', 'review_emplacement.py',
                            'review_kiln_weapon_fx.py', 'provenance.py')},
        'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'review_facings': list(FACINGS),
                     'layers': h.LENGTHS, 'move_tick_ms': TICK_MS, 'ramp_tick_ms': RAMP_MS,
                     'body_steps': 'closed, then ramp at -31, -62, -94, -125 degrees', 'runtime_sequence': None},
        'geometry_for_step_g': status['geometry'],
        'proposals_for_step_g': {'Armament.Recoil': RECOIL_WDIST, 'Armament.RecoilRecovery': RECOVERY_WDIST,
                                 'muzzle_sequence': str(MUZZLE.relative_to(MOD))},
        'frames': frames, 'products': {p.name: r.sha(p) for p in products},
        'checks': dict(checks, turret_and_wreck_no_mask_pixels=True,
                       reproduction_rgba_identical=sorted(h.inventory(SAMPLE_FACINGS))),
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['8 review facings; the 32-facing runtime frames are step P',
                        'fire.gif is an illustrative composite; its target puffs are drawn, not the engine effect',
                        'Muzzle LocalOffsets and Recoil are proposals; measure the height on a lab recording at G']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'preexisting_files_checked': len(doc['files']),
        'changed': altered, 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames),
                      'worst_seam': max(v['pixels_over_8'] for v in checks['loop_seams'].values()),
                      'least_move_step_change': min(min(v) for v in checks['move_step_pixels'].values()),
                      'worst_rest_vs_static': max(v['pixels_over_8'] for v in checks['rest_vs_static'].values()),
                      'worst_engine_error_canvas_px': max(v['engine_error_canvas_px'] for v in composites),
                      'worst_residual_share': max(v['residual_share_at_engine'] for v in composites),
                      'products': [p.name for p in products]}))


if __name__ == '__main__':
    main()
