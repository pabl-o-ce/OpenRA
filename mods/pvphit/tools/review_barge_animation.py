"""Validate the saved-source Lift Barge animation and compose native-scale offline reviews.

Generated from tools/review_anvil_animation.py (not edited); same checks for the four wing fans on
192 px canvases, plus the `unload` ramp clip:
  1. isolation guard first (--verification-dir / --mcp-verification-dir outside the art)
  2. receipt complete, exact inventory, source/static/renderer hashes (provenance ledger)
  3. untrimmed canvases; ownership mask on body layers; 32 distinct facings; 4 distinct rotor
     phases; fast differs from slow (blur); 8 distinct muzzle directions whose flash coverage
     shrinks over the 3 steps (Skimmer rule); unload step 0 is byte-identical to idle and the 4 ramp steps are distinct
     at every facing
  4. overlay alignment at all 32 facings with all four discs: rounding budget, near-best within
     +-1 px, and a 2 px shifted control that must fail
  5. full or sampled reproduction byte-identical; 6. preservation baseline (review_barge.EXCLUDED)
Then writes GIFs/boards, export-manifest.json and preservation.json. Not a packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_barge as static
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/aircraft-animation/barge'
SOURCE = MOD / 'art/source/aircraft/barge-animated.blend'
STATIC = MOD / 'art/source/aircraft/barge.blend'
SIZE = 192
FACINGS = tuple(range(32))
SHOWN = tuple(range(0, 32, 4))
MUZZLE_FACINGS = SHOWN
FANS = ('fan_fl', 'fan_fr', 'fan_rl', 'fan_rr')
# The wing fans sit over opaque wing, so a misplaced disc changes colour, not alpha: the metric is
# alpha-mismatch px + opaque px whose RGB differs by > 48. Measured on the first full Barge batch
# (2026-12-04): aligned 37-62 at all 32 facings, equal to the best placement within +-1 px at every
# facing; the 2 px control gives 130-188.
ALPHA_TOL = 70
NEIGHBOUR_SLACK = 6
CONTROL_MIN = 100
CONTROL_RATIO = 1.5


def inventory(samples=False):
    facings = (0, 8, 16, 24) if samples else FACINGS
    names = {f'frames/{layer}/{f:02d}/00.png' for layer in ('idle', 'assembled') for f in facings}
    names |= {f'frames/{layer}/{k:02d}.png' for layer in ('rotor', 'slow-rotor') for k in ((0, 2) if samples else range(4))}
    names |= {f'frames/muzzle/{f:02d}/{k:02d}.png' for f in ((0, 16) if samples else MUZZLE_FACINGS)
              for k in ((0,) if samples else range(3))}
    names |= {f'frames/unload/{f:02d}/{k:02d}.png' for f in facings for k in ((0, 3) if samples else range(4))}
    return names


def validate_directory(directory, expected, reference=None, compare=None):
    status = json.loads((directory / 'render-status.json').read_text())
    if status['running'] or status['error'] or status['done'] != status['total'] or status['total'] != len(expected):
        raise ValueError('Incomplete render batch: ' + str(directory))
    if set(status['outputs']) != expected or len(status['outputs']) != len(expected):
        raise ValueError('Unexpected render inventory: ' + str(directory))
    if {str(p.relative_to(directory)) for p in (directory / 'frames').rglob('*.png')} != expected:
        raise ValueError('Unexpected frame files: ' + str(directory))
    if reference is not None:
        for key in ('source_sha256', 'static_source_sha256', 'scripts', 'projection'):
            if status[key] != reference[key]:
                raise ValueError('Render inputs differ: ' + key)
    decoded = {}
    for name in sorted(expected):
        pixels, _ = r.rgba(directory / name, SIZE)
        if name.split('/')[1] in ('idle', 'assembled', 'unload'):
            r.recolor(pixels, r.COLORS['red'])
        if compare is not None and pixels != compare[name]:
            raise ValueError('Saved-source pixel mismatch: ' + name)
        decoded[name] = pixels
    return status, decoded


def over(base, top, dx, dy, size=SIZE):
    out = bytearray(base)
    for y in range(max(0, dy), min(size, size + dy)):
        for x in range(max(0, dx), min(size, size + dx)):
            i = ((y - dy)*size + x - dx)*4
            a = top[i + 3]
            if not a:
                continue
            j = (y*size + x)*4
            A, B = a/255, out[j + 3]/255
            oa = A + B*(1 - A)
            for c in range(3):
                out[j + c] = round((top[i + c]*A + out[j + c]*B*(1 - A))/oa)
            out[j + 3] = round(oa*255)
    return bytes(out)


def assemble(body, rotor, proj, muzzle=None, dx=0, dy=0):
    data = body
    for fan in FANS:
        data = over(data, rotor, round(proj[fan][0]) + dx, round(proj[fan][1]) + dy)
    if muzzle is not None:
        data = over(data, muzzle, round(proj['muzzle'][0]), round(proj['muzzle'][1]))
    return data


def alignment(decoded, projection):
    rotor = decoded['frames/slow-rotor/00.png']
    results = {}
    for f in FACINGS:
        key = f'{f:02d}'
        idle, real = decoded[f'frames/idle/{key}/00.png'], decoded[f'frames/assembled/{key}/00.png']

        def mismatch(dx, dy=0):
            data = assemble(idle, rotor, projection[key], dx=dx, dy=dy)
            alpha = sum(1 for i in range(3, len(data), 4) if abs(data[i] - real[i]) > 64)
            rgb = sum(1 for i in range(0, len(data), 4) if data[i + 3] > 200 and real[i + 3] > 200
                      and max(abs(data[i + c] - real[i + c]) for c in range(3)) > 48)
            return alpha + rgb, alpha, rgb
        aligned, alpha, rgb = mismatch(0)
        best = min(mismatch(dx, dy)[0] for dx in (-1, 0, 1) for dy in (-1, 0, 1))
        control = mismatch(2)[0]
        stats = {'aligned_mismatch_px': aligned, 'aligned_alpha_px': alpha, 'aligned_rgb_over_48_px': rgb,
                 'best_within_1px_mismatch_px': best, 'control_2px_mismatch_px': control}
        if aligned > ALPHA_TOL or aligned > best + NEIGHBOUR_SLACK:
            raise ValueError(f'Rotor overlay misaligned at facing {f}: {stats}')
        if control < max(CONTROL_MIN, CONTROL_RATIO*aligned):
            raise ValueError(f'Alignment check insensitive at facing {f}: {stats}')
        results[key] = stats
    return results


def checks(decoded, origin):
    if len({decoded[f'frames/idle/{f:02d}/00.png'] for f in FACINGS}) != 32:
        raise ValueError('Duplicate idle facings')
    for layer in ('rotor', 'slow-rotor'):
        if len({decoded[f'frames/{layer}/{k:02d}.png'] for k in range(4)}) != 4:
            raise ValueError('Duplicate rotor phases: ' + layer)
    if any(decoded[f'frames/rotor/{k:02d}.png'] == decoded[f'frames/slow-rotor/{k:02d}.png'] for k in range(4)):
        raise ValueError('Fast rotor lacks the blur disc')
    if len({decoded[f'frames/muzzle/{f:02d}/00.png'] for f in MUZZLE_FACINGS}) != 8:
        raise ValueError('Duplicate muzzle directions')
    cores = {}
    for f in MUZZLE_FACINGS:
        # Orange flash (Skimmer recipe, as in review_aircraft_animation.py): visible coverage shrinks.
        counts = [sum(1 for a in decoded[f'frames/muzzle/{f:02d}/{k:02d}.png'][3::4] if a > 32) for k in range(3)]
        if not counts[0] > counts[1] > counts[2] > 0:
            raise ValueError(f'Muzzle flash does not fade at {f}: {counts}')
        cores[f'{f:02d}'] = counts
    for f in FACINGS:
        steps = [decoded[f'frames/unload/{f:02d}/{k:02d}.png'] for k in range(4)]
        if steps[0] != decoded[f'frames/idle/{f:02d}/00.png']:
            raise ValueError(f'Unload step 0 differs from idle at {f}')
        if len(set(steps)) != 4:
            raise ValueError(f'Duplicate unload ramp steps at {f}')
    return cores


def compose(decoded, projection):
    products = []
    with tempfile.TemporaryDirectory(prefix='barge-anim-') as temporary:
        tmp = Path(temporary)
        grounds = []
        for index in (0, 4):
            p = tmp / f'ground-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', p)
            grounds.append(p)
        bodies, cache = {}, {}

        def body(f, color='red'):
            if (f, color) not in bodies:
                bodies[(f, color)] = r.recolor(decoded[f'frames/idle/{f:02d}/00.png'], r.COLORS[color])[0]
            return bodies[(f, color)]

        def sprite(name, data, native=True):
            if name not in cache:
                p = tmp / (name + '.png')
                r.write_png(p, data, SIZE)
                if native:
                    r.run('magick', p, '-resize', '50%', p)
                cache[name] = p
            return cache[name]

        def composite(canvas, placements, destination):
            args = ['magick', canvas]
            for image, x, y in placements:
                args += [image, '-geometry', f'+{x}+{y}', '-compose', 'over', '-composite']
            r.run(*args, destination)

        def gif(paths, destination, delay=4, pause=None):
            args = ['magick', '-delay', str(delay)] + paths
            if pause:
                args += ['-delay', str(pause), paths[-1]]
            r.run(*args, '-loop', '0', '-layers', 'Optimize', destination)
            products.append(destination)

        def facing_board(title, frames_for, destination, steps, pause=None, delay=4):
            bg = tmp / (destination.stem + '-bg.png')
            r.label_canvas(bg, 1300, 380, 'LIFT BARGE / ' + title,
                           'Offline / native 96px canvas / 40 ms per step / ash above, concrete below / HSV ownership preview')
            places = []
            for row, tile in enumerate(grounds):
                cell = tmp / f'cell-{row}.png'
                r.run('magick', '-size', '150x140', 'tile:' + str(tile), cell)
                places += [(cell, 18 + col*160, 82 + row*148) for col in range(8)]
            composite(bg, places, bg)
            for col, f in enumerate(SHOWN):
                r.note(bg, f'{f*11.25:g} deg', 58 + col*160, 77, 12)
            paths = []
            for k in range(steps):
                p = tmp / f'{destination.stem}-{k:02d}.png'
                composite(bg, [(frames_for(f, k), 45 + col*160, 104 + row*148)
                               for row in range(2) for col, f in enumerate(SHOWN)], p)
                paths.append(p)
            gif(paths, destination, delay, pause)
            return paths

        fast = {k: decoded[f'frames/rotor/{k:02d}.png'] for k in range(4)}
        slow = {k: decoded[f'frames/slow-rotor/{k:02d}.png'] for k in range(4)}
        proj = lambda f: projection[f'{f:02d}']
        facing_board('FLYING / FOUR FAST ROTOR OVERLAYS',
                     lambda f, k: sprite(f'fly-{f}-{k % 4}', assemble(body(f), fast[k % 4], proj(f))),
                     ART / 'native-flying.gif', 8)
        facing_board('GROUNDED / SLOW ROTOR (NO LANDED POSE)',
                     lambda f, k: sprite(f'slow-{f}-{k % 4}', assemble(body(f), slow[k % 4], proj(f))),
                     ART / 'native-grounded.gif', 8, delay=8)

        def firing(f, k):
            if k < 3:
                return sprite(f'fire-{f}-{k}', assemble(body(f), fast[k % 4], proj(f),
                                                        decoded[f'frames/muzzle/{f:02d}/{k:02d}.png']))
            return sprite(f'fly-{f}-{k % 4}', assemble(body(f), fast[k % 4], proj(f)))
        fire = facing_board('TWIN CHIN GUNS / EIGHT MUZZLE DIRECTIONS', firing, ART / 'native-firing.gif', 8, pause=50)

        def unload(f, k):
            step = (0, 0, 1, 2, 3, 3, 3, 3, 2, 1)[k]
            data = r.recolor(decoded[f'frames/unload/{f:02d}/{step:02d}.png'], r.COLORS['red'])[0]
            return sprite(f'unload-{f}-{step}-{k % 4}', assemble(data, slow[k % 4], proj(f)))
        facing_board('UNLOAD / REAR RAMP OPENS ON THE GROUND (SLOW ROTOR)', unload, ART / 'native-unload.gif', 10,
                     pause=40, delay=10)
        r.run('magick', fire[0], ART / 'native-peak-muzzle.png')
        products.append(ART / 'native-peak-muzzle.png')

        turn_bg = tmp / 'turn-bg.png'
        r.label_canvas(turn_bg, 460, 290, 'LIFT BARGE / 32-FACING TURN',
                       'idle body + four fast rotor overlays, 80 ms per facing')
        cell = tmp / 'turn-cell.png'
        r.run('magick', '-size', '220x190', 'tile:' + str(grounds[0]), cell)
        composite(turn_bg, [(cell, 120, 80)], turn_bg)
        paths = []
        for f in FACINGS:
            p = tmp / f'turn-{f:02d}.png'
            composite(turn_bg, [(sprite(f'fly-{f}-{f % 4}', assemble(body(f), fast[f % 4], proj(f))), 182, 127)], p)
            paths.append(p)
        gif(paths, ART / 'native-turn.gif', 8)

        board = ART / 'native-overlay-alignment.png'
        r.label_canvas(board, 1580, 680, 'LIFT BARGE / ROTOR OVERLAY ALIGNMENT (2x native)',
                       '3D render above / idle + four 1x4 disc overlays at projected offsets middle / alpha mismatch (red) below')
        places = []
        for col, f in enumerate(SHOWN):
            real = decoded[f'frames/assembled/{f:02d}/00.png']
            comp = assemble(decoded[f'frames/idle/{f:02d}/00.png'], slow[0], proj(f))
            diff = bytearray(SIZE*SIZE*4)
            for i in range(0, len(diff), 4):
                if abs(comp[i + 3] - real[i + 3]) > 64:
                    diff[i:i + 4] = b'\xff\x30\x30\xff'
                elif comp[i + 3] or real[i + 3]:
                    diff[i:i + 4] = b'\x55\x5e\x5c\xff'
            for row, data in enumerate((real, comp, bytes(diff))):
                places.append((sprite(f'align-{f}-{row}', data, native=False), 8 + col*196, 70 + row*200))
            r.note(board, f'{f*11.25:g} deg', 80 + col*196, 66, 12)
        composite(board, places, board)
        products.append(board)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 920, 480, 'OWNERSHIP / ASH AND CONCRETE',
                       'Idle body + four fast rotor overlays / illustrative HSV / not PlayerColorShift')
        places = []
        for row, tile in enumerate(grounds):
            for col, color in enumerate(r.COLORS):
                c = tmp / f'own-{row}-{col}.png'
                r.run('magick', '-size', '214x170', 'tile:' + str(tile), c)
                composite(c, [(sprite(f'own-{color}', assemble(body(4, color), fast[0], proj(4))), 59, 37)], c)
                places.append((c, 20 + 224*col, 76 + 195*row))
                r.note(ownership, f'{color} / {("ash", "concrete")[row]}', 25 + 224*col, 262 + 195*row)
        composite(ownership, places, ownership)
        products.append(ownership)

        rest = ART / 'native-rest-comparison.png'
        r.label_canvas(rest, 1300, 330, 'LIFT BARGE / ACCEPTED DESIGN AND ANIMATED REST',
                       'Accepted static above (blades turn with the body) / idle + slow-rotor overlays below')
        places = []
        for col, f in enumerate(SHOWN):
            pixels, _ = r.rgba(MOD / f'art/aircraft/barge/frames/assembled/{f:02d}.png', SIZE)
            places += [(sprite(f'static-{f}', r.recolor(pixels, r.COLORS['red'])[0]), 45 + col*160, 85),
                       (sprite(f'slow-{f}-0', assemble(body(f), slow[0], proj(f))), 45 + col*160, 200)]
            r.note(rest, f'{f*11.25:g} deg', 58 + col*160, 77, 12)
        composite(rest, places, rest)
        products.append(rest)
    return {p.name: r.sha(p) for p in products}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--mcp-verification-dir', type=Path)
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    args.verification_dir = r.isolated_verification(args.verification_dir, ART)
    if args.mcp_verification_dir:
        args.mcp_verification_dir = r.isolated_verification(args.mcp_verification_dir, ART)
    expected = inventory()
    receipt = json.loads((ART / 'render-status.json').read_text())
    if receipt['source_sha256'] != r.sha(SOURCE) or receipt['static_source_sha256'] != r.sha(STATIC):
        raise ValueError('A Blender source changed since export')
    for name, digest in receipt['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer helper changed: ' + name)
    receipt, decoded = validate_directory(ART, expected)
    cores = checks(decoded, receipt['projection']['00']['origin'])
    aligned = alignment(decoded, receipt['projection'])
    samples = inventory(samples=True)
    verification = json.loads((args.verification_dir / 'render-status.json').read_text())
    if verification['total'] == len(expected):
        validate_directory(args.verification_dir, expected, receipt, compare=decoded)
        reproduced = len(expected)
    elif verification['total'] == len(samples):
        validate_directory(args.verification_dir, samples, receipt, compare=decoded)
        reproduced = len(samples)
    else:
        raise ValueError('Reproduction batch has neither full nor sampled inventory')
    mcp_count = None
    if args.mcp_verification_dir:
        validate_directory(args.mcp_verification_dir, samples, receipt, compare=decoded)
        mcp_count = len(samples)
    doc, checked = static.preservation(args.baseline)

    products = {}
    if not args.validate_only:
        products = compose(decoded, receipt['projection'])
        manifest = {
            'asset': 'Lift Barge', 'status': 'offline aircraft animation candidate; no gameplay integration',
            'source': str(SOURCE.relative_to(MOD)), 'source_sha256': receipt['source_sha256'],
            'static_source_sha256': receipt['static_source_sha256'], 'renderer_scripts': receipt['scripts'],
            'blender': receipt['blender'],
            'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                               ('review_barge_animation.py', 'review_barge.py', 'review_anvil_animation.py',
                                'review_anvil.py', 'review_aircraft.py',
                                'review_aircraft_animation.py', 'review_emplacement.py', 'provenance.py')},
            'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'camera_ortho_scale': 7.35,
                         'classic_facings': False, 'idle': '32 x 1', 'rotor': '1 x 4 shared by four fans (disc + blur)',
                         'slow-rotor': '1 x 4 (sharp blades)', 'muzzle': '8 x 3 twin chin-gun flash',
                         'unload': '32 x 4 rear ramp closed -> open (step 0 = idle)',
                         'landed': None, 'overlay_sprites_centred_on_origin': True, 'frame_ms': 40},
            'projection': receipt['projection'], 'proposed_offsets': receipt['proposed_offsets'],
            'checks': {'overlay_alignment': aligned, 'mismatch_tolerance_px': ALPHA_TOL,
                       'neighbour_slack_px': NEIGHBOUR_SLACK, 'control_minimum_px': CONTROL_MIN,
                       'control_ratio': CONTROL_RATIO, 'muzzle_flash_px': cores,
                       'saved_source_frames_reproduced': reproduced, 'mcp_sample_frames_reproduced': mcp_count},
            'frames': {n: {'sha256': r.sha(ART / n), 'rgba_sha256': hashlib.sha256(d).hexdigest()}
                       for n, d in decoded.items()},
            'products': products, 'runtime_changed': False, 'in_game_verified': False,
            'weapon_mechanics_defined': False,
            'ownership_verification': 'Illustrative HSV only; no engine PlayerColorShift verification',
            'limitations': ['Proposed overlay/armament offsets are unverified in the engine',
                            'Rotor and muzzle sequence ticks, ZOffsets and facings mapping are packing-stage work',
                            'Unload ramp timing and the engine trait that plays it are packing/rules work',
                            'No wreck sprite (husk reuses idle + rotor), no icon, no packing']}
        (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (ART / 'preservation.json').write_text(json.dumps({
            'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
            'baseline_commit': doc.get('base_commit'), 'excluded_prefixes': static.EXCLUDED,
            'preexisting_files_checked': len(checked), 'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    worst = max(v['aligned_mismatch_px'] for v in aligned.values())
    weakest = min(v['control_2px_mismatch_px'] for v in aligned.values())
    print(json.dumps({'frames': len(decoded), 'alignment_worst_mismatch_px': worst, 'control_weakest_mismatch_px': weakest,
                      'muzzle_flash_px': cores['00'], 'reproduced': reproduced, 'mcp_reproduced': mcp_count,
                      'preexisting_files_unchanged': len(checked), 'products': list(products)}))


if __name__ == '__main__':
    main()
