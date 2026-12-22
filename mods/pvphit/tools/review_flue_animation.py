"""Validate the Flue Battery Carrier offline animation and compose native-size reviews (gate A, GitHub #24).

Run after tools/flue_animation.py render into art/flue-animation and --samples into an isolated
reproduction directory, and after the airburst frames exist (art/flue-burst/animation, used by fire.gif).
Checks: both receipts complete with the same inputs and geometry, exact inventory, untrimmed alpha
margins, decoded-RGBA identity with the reproduction, 8 distinct move poses per facing, loop seams
(step 0 vs closure) within SEAM_LIMIT, the body layer carries the ownership mask at every facing (the
turret at some) and both recolor mask-only, the wreck has no ownership-mask pixels, and the ENGINE COMPOSITE: the best-fitting turret
placement over the body (searched around the render projection) must equal the render projection of
the turret pivot, the engine's projection of Turreted.Offset must lie within ALIGN_LIMIT of it, and
the residual difference at the best fit must stay within RESIDUAL_LIMIT (lost turret shadow/occlusion). Rest-vs-accepted-static differences (the added tread lugs) are measured and boarded.
Helpers from tools/review_emplacement.py and tools/review_kiln_weapon_fx.py, imported unchanged.
Not a runtime packer.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r
from review_kiln_weapon_fx import mask_pixels

MOD = r.MOD
ART = MOD / 'art/flue-animation'
STATIC_ART = MOD / 'art/flue'
BURST = MOD / 'art/flue-burst/animation/frames/flue-burst'
SOURCE = MOD / 'art/source/flue/flue-animated.blend'
SIZE = 128
FACINGS = tuple(range(0, 32, 4))
SAMPLE_FACINGS = (0, 12, 20)
LENGTHS = {'rest': 1, 'move': 8, 'move-closure': 1, 'body': 1, 'turret': 1, 'wreck': 1}
TICK_MS = 40
SEAM_LIMIT = 40              # pixels differing by more than 8 levels at the loop seam
ALIGN_LIMIT = 2              # canvas px (1 on screen) between the engine turret offset and the best fit
RESIDUAL_LIMIT = .15         # share of opaque pixels still differing (>24 levels) at the best fit: the
                             # turret's shadow on the deck and hull parts in front of the turret are
                             # lost when the turret is a separate sprite, as in the engine
PX_PER_BU = 128 / 4.9        # render canvas pixels per BU
ENGINE_PX_PER_BU = (1024 / 1.84) * (1 + math.cos(math.pi/4)) / 2 * 48 / 1024   # engine projection of the balanced Turreted.Offset
RENDERERS = ('flue_animation.py', 'flue_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py',
             'provenance.py')
GROUND_PX = 7                                 # native px from sprite centre down to the ground point
RECOIL_WDIST, RECOVERY_WDIST = 85, 9          # proposal for G (FTRK Recoil 85, engine default recovery)
BURST_TICKS, BURST_DELAY, RELOAD = 2, 3, 14   # accepted FCFlueAA


def frame_path(layer, facing, step):
    return f'frames/{layer}/{facing:02d}/{step:02d}.png'


def inventory(facings):
    return {frame_path(layer, f, s) for layer, n in LENGTHS.items() for f in facings for s in range(n)}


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


def difference(a, b, threshold=8):
    """(max channel difference, pixels differing by more than `threshold` levels in any channel)."""
    worst, count = 0, 0
    for i in range(0, len(a), 4):
        d = max(abs(x - y) for x, y in zip(a[i:i+4], b[i:i+4]))
        worst = max(worst, d)
        count += d > threshold
    return worst, count


def over(dst, w, h, src, sw, sh, x, y):
    """Alpha-composite RGBA bytes `src` onto bytearray `dst` with its top-left at (x, y)."""
    for j in range(sh):
        ty = y + j
        if not 0 <= ty < h:
            continue
        for i in range(sw):
            tx = x + i
            if not 0 <= tx < w:
                continue
            s = (j*sw + i)*4
            a = src[s+3]
            if not a:
                continue
            d = (ty*w + tx)*4
            if a == 255:
                dst[d:d+4] = src[s:s+4]
                continue
            da = dst[d+3]
            out = a + da*(255 - a)//255
            for c in range(3):
                dst[d+c] = (src[s+c]*a + dst[d+c]*da*(255 - a)//255)//max(out, 1)
            dst[d+3] = out


def turret_shift(facing, pivot_y, engine=True):
    """Canvas offset (dx, dy down) of the turret pivot for a body facing."""
    t = math.radians(facing*11.25)
    x, y = -pivot_y*math.sin(t), pivot_y*math.cos(t)
    if engine:
        return round(x*ENGINE_PX_PER_BU), round(-y*ENGINE_PX_PER_BU)
    return round(x*PX_PER_BU), round(-y*PX_PER_BU*math.cos(math.pi/4))


def composite(decoded, facing, turret_facing, pivot_y, engine=True, recoil_px=(0, 0)):
    out = bytearray(decoded[frame_path('body', facing, 0)])
    dx, dy = turret_shift(facing, pivot_y, engine)
    over(out, SIZE, SIZE, decoded[frame_path('turret', turret_facing, 0)], SIZE, SIZE,
         dx + recoil_px[0], dy + recoil_px[1])
    return bytes(out)


def validate(verification):
    verification = r.isolated_verification(verification, ART)
    expected = inventory(FACINGS)
    status = receipt(ART, expected)
    repro = receipt(verification, inventory(SAMPLE_FACINGS))
    for key in ('source_sha256', 'static_source_sha256', 'scripts', 'geometry'):
        if repro[key] != status[key]:
            raise ValueError('Reproduction differs in ' + key)
    if status['static_source_sha256'] != r.sha(MOD / 'art/source/flue/flue.blend'):
        raise ValueError('Accepted static source changed')
    decoded, frames = {}, {}
    for name in sorted(expected):
        data, bounds = r.rgba(ART / name, SIZE)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds}
    for name in sorted(inventory(SAMPLE_FACINGS)):
        if r.rgba(verification / name, SIZE)[0] != decoded[name]:
            raise ValueError('Reproduction RGBA mismatch: ' + name)
    seams, static, composites, masks = {}, {}, {}, {}
    pivot_y = status['geometry']['turret_pivot_bu'][1]
    for f in FACINGS:
        move = [decoded[frame_path('move', f, s)] for s in range(8)]
        if len(set(move)) != 8:
            raise ValueError(f'Duplicate move poses at facing {f}')
        worst, count = difference(move[0], decoded[frame_path('move-closure', f, 0)])
        seams[f] = {'max_channel': worst, 'pixels_over_8': count}
        if count > SEAM_LIMIT:
            raise ValueError(f'Move loop seam too large at facing {f}: {count}')
        rest = decoded[frame_path('rest', f, 0)]
        s_data = r.rgba(STATIC_ART / f'frames/{f:02d}.png', SIZE)[0]
        worst, count = difference(rest, s_data)
        static[f] = {'max_channel': worst, 'pixels_over_8': count}
        opaque = sum(1 for a in rest[3::4] if a)
        projected, engine = turret_shift(f, pivot_y, False), turret_shift(f, pivot_y, True)
        best = None
        for dy in range(projected[1] - 3, projected[1] + 4):
            for dx in range(projected[0] - 3, projected[0] + 4):
                _, count = difference(composite(decoded, f, f, pivot_y, False,
                                                (dx - projected[0], dy - projected[1])), rest, 24)
                if best is None or count < best[0]:
                    best = (count, (dx, dy))
        error = max(abs(a - b) for a, b in zip(engine, best[1]))
        composites[f] = {'render_projection': projected, 'best_fit': best[1], 'engine': engine,
                         'engine_error_canvas_px': error, 'residual_share': round(best[0]/opaque, 4)}
        if best[1] != projected:
            raise ValueError(f'Turret layer misaligned at facing {f}: {composites[f]}')
        if error > ALIGN_LIMIT or best[0]/opaque > RESIDUAL_LIMIT:
            raise ValueError(f'Engine composite out of limits at facing {f}: {composites[f]}')
        masks[f'body/{f:02d}'] = r.recolor(decoded[frame_path('body', f, 0)], r.COLORS['red'])[1]
        try:   # the turret enamel is on the bustle, hidden from some angles; the body always shows its mask
            masks[f'turret/{f:02d}'] = r.recolor(decoded[frame_path('turret', f, 0)], r.COLORS['red'])[1]
        except ValueError as error:
            if 'No ownership mask' not in str(error):
                raise
            masks[f'turret/{f:02d}'] = 0
        if mask_pixels(decoded[frame_path('wreck', f, 0)]):
            raise ValueError(f'Ownership-mask pixels in the wreck at facing {f}')
    if not any(v for n, v in masks.items() if n.startswith('turret/')):
        raise ValueError('Turret shows no ownership mask at any facing')
    return status, frames, decoded, seams, static, composites, masks


def gifs(status, decoded):
    products = []
    pivot_y = status['geometry']['turret_pivot_bu'][1]
    with tempfile.TemporaryDirectory(prefix='flue-anim-review-') as tmp:
        tmp = Path(tmp)
        tile = tmp / 'ash.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)
        n = [0]

        def png(data, size=SIZE):
            n[0] += 1
            p = tmp / f'f{n[0]:05d}.png'
            r.write_png(p, data, size)
            return p

        def native_cell(sprites, w, h, zoom=1):
            """sprites: [(png path at canvas scale, x, y in native px)] onto an ash cell, then zoom."""
            n[0] += 1
            out = tmp / f'c{n[0]:05d}.png'
            args = ['magick', '-size', f'{w}x{h}', 'tile:' + str(tile)]
            for path, x, y in sprites:
                args += ['(', path, '-resize', '50%', ')', '-geometry', f'+{x}+{y}', '-compose', 'over', '-composite']
            args += ['-filter', 'point', '-resize', f'{zoom*100}%', out]
            r.run(*args)
            return out

        def gif(name, frames, delays):
            args = ['magick', '-loop', '0']
            for p, d in zip(frames, delays):
                args += ['-delay', str(d), p]
            out = ART / name
            r.run(*args, out)
            products.append(out)

        def strip(paths):
            n[0] += 1
            out = tmp / f's{n[0]:05d}.png'
            r.run('magick', *paths, '+append', out)
            return out

        # Move: all 8 review facings side by side, native and 2x.
        for zoom, name in ((1, 'move.gif'), (2, 'move-2x.gif')):
            frames = []
            for s in range(8):
                cells = [native_cell([(ART / frame_path('move', f, s), 8, 8)], 80, 80, zoom) for f in FACINGS]
                frames.append(strip(cells))
            gif(name, frames, [TICK_MS // 10]*8)

        # Turret traverse over a parked body (facing 4), drawn as the engine would (2x).
        frames = [native_cell([(png(composite(decoded, 4, t, pivot_y)), 16, 16)], 96, 96, 2) for t in FACINGS]
        gif('turret-traverse.gif', frames, [16]*8)

        # Fire (illustrative, 2x): body and turret at facing 12, one volley then reload; turret kicks
        # back RECOIL_WDIST and recovers RECOVERY_WDIST per tick; Flak Stack muzzle alternates between
        # the measured tips; the airburst plays at 7c0 over a stand-in aircraft.
        facing = 12
        geo = status['geometry']
        t = math.radians(facing*11.25)
        fwd = (math.sin(t), math.cos(t))            # screen (right, down) of turret forward, engine projection
        right = (-math.cos(t), math.sin(t))         # screen (right, down) of the vehicle's right side
        muzzle_sheet = MOD / 'art/motion-effects/scout-muzzle.png'
        muzzles = [tmp / f'muzzle-{i}.png' for i in range(6)]
        for i, p in enumerate(muzzles):
            r.run('magick', muzzle_sheet, '-crop', f'128x128+{i*128}+0', '+repage', p)
        burst = [BURST / f'{i:03d}.png' for i in range(8)]
        target = tmp / 'target.png'
        r.run('magick', MOD / 'art/aircraft-runtime/skimmer/idle.png', '-crop', '128x128+0+0', '+repage', target)
        W, H = 260, 240
        ox, oy = 40, 180                               # vehicle centre (native px)
        reach = 168                                    # 7c0 at 24 px per cell
        tx, ty = ox + round(fwd[0]*reach), oy + round(fwd[1]*reach)
        shots = [0, BURST_DELAY]
        period = BURST_DELAY + RELOAD
        frames = []
        for tick in range(period):
            since = [tick - s for s in shots if tick >= s]
            recoil = max([RECOIL_WDIST - RECOVERY_WDIST*d for d in since if RECOIL_WDIST - RECOVERY_WDIST*d > 0] or [0])
            kick = recoil*48/1024                     # canvas px
            rx, ry = round(-fwd[0]*kick), round(-fwd[1]*kick)
            body = png(composite(decoded, facing, facing, geo['turret_pivot_bu'][1], True, (rx, ry)))
            sprites = [(body, ox - 32, oy - 32), (target, tx - 32, ty - 32)]
            for i, s in enumerate(shots):
                d = tick - s
                side = ('left', 'right')[i]
                m = geo['muzzles'][side]['local_offset_wdist']
                if 0 <= d < 6:
                    mx = (m[0]*fwd[0] + m[1]*right[0])*24/1024
                    my = (m[0]*fwd[1] + m[1]*right[1] - m[2])*24/1024
                    tdx, tdy = turret_shift(facing, geo['turret_pivot_bu'][1])
                    # The sprite centre is the camera target, 0.75 BU above the ground: the ground point sits
                    # 7 native px lower (the sequence Offset 0,-7), and engine offsets start from the ground.
                    sprites.append((muzzles[d], round(ox + tdx/2 + mx) - 32, round(oy + GROUND_PX + tdy/2 + my) - 32))
                if 0 <= d < 8:
                    sprites.append((burst[d], tx - 16 + (-6, 7)[i], ty - 16 + (4, -3)[i]))
            frames.append(native_cell(sprites, W, H, 2))
        gif('fire.gif', frames, [TICK_MS // 10]*period)

        # Wreck: 8 facings at native size, plus 2x.
        wreck = ART / 'wreck.png'
        r.run('magick', strip([native_cell([(ART / frame_path('wreck', f, 0), 8, 8)], 80, 80, 2) for f in FACINGS]), wreck)
        products.append(wreck)

        # Rest vs accepted static (tread lugs), 2x.
        board = ART / 'rest-vs-static.png'
        top = strip([native_cell([(STATIC_ART / f'frames/{f:02d}.png', 8, 8)], 80, 80, 2) for f in FACINGS])
        bottom = strip([native_cell([(ART / frame_path('rest', f, 0), 8, 8)], 80, 80, 2) for f in FACINGS])
        r.run('magick', top, bottom, '-append', board)
        products.append(board)
    return products


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    status, frames, decoded, seams, static, composites, masks = validate(args.verification_dir)
    doc = json.loads(args.baseline.read_text())
    altered = [n for n, h in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))
    products = gifs(status, decoded)
    manifest = {
        'asset': 'Flue Battery Carrier (FC.FLUE) animation', 'version': 1, 'issue': 24,
        'status': 'offline animation review only (gate A)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'static_source_sha256': status['static_source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_flue_animation.py', 'review_emplacement.py', 'review_kiln_weapon_fx.py',
                            'provenance.py')},
        'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'review_facings': list(FACINGS),
                     'layers': LENGTHS, 'move_tick_ms': TICK_MS, 'runtime_sequence': None},
        'geometry_for_step_g': status['geometry'],
        'proposals_for_step_g': {'Armament.Recoil': RECOIL_WDIST, 'Armament.RecoilRecovery': RECOVERY_WDIST,
                                 'muzzle_sequence': 'fc-flak muzzle (art/motion-effects/scout-muzzle.png)'},
        'frames': frames, 'products': {p.name: r.sha(p) for p in products},
        'checks': {'loop_seams': seams, 'rest_vs_static': static, 'engine_composite': composites,
                   'mask_pixel_counts': masks, 'wreck_no_mask_pixels': True,
                   'reproduction_rgba_identical': sorted(inventory(SAMPLE_FACINGS))},
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['8 review facings; the 32-facing runtime frames are step P',
                        'fire.gif is an illustrative composite, not an engine capture',
                        'Muzzle LocalOffsets and Recoil are proposals tuned in the lab at step G']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'preexisting_files_checked': len(doc['files']),
        'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames),
                      'worst_seam': max(v['pixels_over_8'] for v in seams.values()),
                      'worst_engine_error_canvas_px': max(v['engine_error_canvas_px'] for v in composites.values()),
                      'worst_residual_share': max(v['residual_share'] for v in composites.values()),
                      'products': [p.name for p in products]}))


if __name__ == '__main__':
    main()
