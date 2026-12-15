"""Validate the saved-source Draft Skimmer animation and compose native-scale offline reviews.

Modelled on tools/review_lance_animation.py. Checks, in order:
  1. isolation guard: --verification-dir (and --mcp-verification-dir) must be outside the art
  2. main receipt complete, exact inventory, source/static/renderer hashes (provenance ledger)
  3. 128 RGBA untrimmed canvases; ownership mask present on body layers; distinct facings,
     distinct rotor phases, a fading 3-step muzzle in eight distinct directions
  4. overlay alignment at all 32 facings: idle + slow-rotor/00 composited at the projected disc
     offsets must reproduce the 3D 'assembled' silhouette (alpha), and a 2 px shifted control
     must fail - proving the 1x4 flat-disc overlay tracks the body
  5. a full or sampled saved-source reproduction matches byte for byte
  6. preservation baseline unchanged outside the parallel sessions' paths
Then writes native GIFs/boards, export-manifest.json and preservation.json. Not a packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_aircraft as static
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/aircraft-animation/skimmer'
SOURCE = MOD / 'art/source/aircraft/skimmer-animated.blend'
STATIC = MOD / 'art/source/aircraft/skimmer.blend'
FACINGS = tuple(range(32))
SHOWN = tuple(range(0, 32, 4))
MUZZLE_FACINGS = tuple(range(0, 32, 4))
# Measured on the full batch (2026-12-03): at whole-pixel facings (0, 8, 16, 24) the composite
# matches the 3D render with 0 alpha-mismatch pixels; elsewhere each disc offset is rounded to
# whole pixels (as the engine must) and leaves 0-24 px along the rims. Rules: stay inside that
# rounding budget, be (near) the best whole-pixel placement within +-1 px, and a 2 px shifted
# control must clearly fail - so a wrong offset or facing mapping cannot pass.
ALPHA_TOL = 26
NEIGHBOUR_SLACK = 6
CONTROL_MIN = 12
CONTROL_RATIO = 1.5


def inventory(samples=False):
    facings = (0, 8, 16, 24) if samples else FACINGS
    names = {f'frames/{layer}/{f:02d}/00.png' for layer in ('idle', 'assembled') for f in facings}
    names |= {f'frames/{layer}/{k:02d}.png' for layer in ('rotor', 'slow-rotor') for k in ((0, 2) if samples else range(4))}
    names |= {f'frames/muzzle/{f:02d}/{k:02d}.png' for f in ((0, 16) if samples else MUZZLE_FACINGS)
              for k in ((0,) if samples else range(3))}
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
        pixels, _ = r.rgba(directory / name, 128)
        if name.split('/')[1] in ('idle', 'assembled'):
            r.recolor(pixels, r.COLORS['red'])
        if compare is not None and pixels != compare[name]:
            raise ValueError('Saved-source pixel mismatch: ' + name)
        decoded[name] = pixels
    return status, decoded


def over(base, top, dx, dy):
    """Straight-alpha 'over' of a 128 px sprite shifted by whole pixels."""
    out = bytearray(base)
    for y in range(max(0, dy), min(128, 128 + dy)):
        for x in range(max(0, dx), min(128, 128 + dx)):
            i = ((y - dy)*128 + x - dx)*4
            a = top[i + 3]
            if not a:
                continue
            j = (y*128 + x)*4
            A, B = a/255, out[j + 3]/255
            oa = A + B*(1 - A)
            for c in range(3):
                out[j + c] = round((top[i + c]*A + out[j + c]*B*(1 - A))/oa)
            out[j + 3] = round(oa*255)
    return bytes(out)


def place(base, sprite, offset, shift=0):
    return over(base, sprite, round(offset[0]) + shift, round(offset[1]))


def assemble(body, rotor, proj, muzzle=None):
    data = body
    for key in ('fan_l', 'fan_r'):
        data = place(data, rotor, proj[key])
    if muzzle is not None:
        data = place(data, muzzle, proj['muzzle'])
    return data


def alignment(decoded, projection):
    rotor = decoded['frames/slow-rotor/00.png']
    results = {}
    for f in FACINGS:
        key = f'{f:02d}'
        idle, real = decoded[f'frames/idle/{key}/00.png'], decoded[f'frames/assembled/{key}/00.png']
        stats = {}

        def mismatch(dx, dy=0):
            data = idle
            for fan in ('fan_l', 'fan_r'):
                data = over(data, rotor, round(projection[key][fan][0]) + dx, round(projection[key][fan][1]) + dy)
            alpha = sum(1 for i in range(3, len(data), 4) if abs(data[i] - real[i]) > 64)
            rgb = sum(1 for i in range(0, len(data), 4) if data[i + 3] > 200 and real[i + 3] > 200
                      and max(abs(data[i + c] - real[i + c]) for c in range(3)) > 48)
            return alpha, rgb
        aligned, rgb = mismatch(0)
        best = min(mismatch(dx, dy)[0] for dx in (-1, 0, 1) for dy in (-1, 0, 1))
        control = mismatch(2)[0]
        stats = {'aligned_alpha_px': aligned, 'aligned_rgb_over_48_px': rgb,
                 'best_within_1px_alpha_px': best, 'control_2px_alpha_px': control}
        if aligned > ALPHA_TOL or aligned > best + NEIGHBOUR_SLACK:
            raise ValueError(f'Rotor overlay misaligned at facing {f}: {stats}')
        if control < max(CONTROL_MIN, CONTROL_RATIO*aligned):
            raise ValueError(f'Alignment check insensitive at facing {f}: {stats}')
        results[key] = stats
    return results


def checks(decoded):
    if len({decoded[f'frames/idle/{f:02d}/00.png'] for f in FACINGS}) != 32:
        raise ValueError('Duplicate idle facings')
    for layer in ('rotor', 'slow-rotor'):
        if len({decoded[f'frames/{layer}/{k:02d}.png'] for k in range(4)}) != 4:
            raise ValueError('Duplicate rotor phases: ' + layer)
    if any(decoded[f'frames/rotor/{k:02d}.png'] == decoded[f'frames/slow-rotor/{k:02d}.png'] for k in range(4)):
        raise ValueError('Fast rotor lacks the blur disc')
    if len({decoded[f'frames/muzzle/{f:02d}/00.png'] for f in MUZZLE_FACINGS}) != 8:
        raise ValueError('Duplicate muzzle directions')
    fades = {}
    for f in MUZZLE_FACINGS:
        counts = [sum(1 for a in decoded[f'frames/muzzle/{f:02d}/{k:02d}.png'][3::4] if a > 32) for k in range(3)]
        if not counts[0] > counts[1] > counts[2] > 0:
            raise ValueError(f'Muzzle flash does not fade at {f}: {counts}')
        fades[f'{f:02d}'] = counts
    return fades


def compose(decoded, projection):
    products = []
    with tempfile.TemporaryDirectory(prefix='skimmer-anim-') as temporary:
        tmp = Path(temporary)
        grounds = []
        for index in (0, 4):
            p = tmp / f'ground-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', p)
            grounds.append(p)
        bodies = {}

        def body(f, color='red'):
            key = (f, color)
            if key not in bodies:
                bodies[key] = r.recolor(decoded[f'frames/idle/{f:02d}/00.png'], r.COLORS[color])[0]
            return bodies[key]
        cache = {}

        def sprite(name, data, native=True):
            if name not in cache:
                p = tmp / (name + '.png')
                r.write_png(p, data, 128)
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

        def facing_board(layer_title, frames_for, destination, steps, pause=None, delay=4):
            bg = tmp / (destination.stem + '-bg.png')
            r.label_canvas(bg, 1060, 330, 'DRAFT SKIMMER / ' + layer_title,
                           'Offline / native 64px canvas / 40 ms per step / ash above, concrete below / HSV ownership preview')
            places = []
            for row, tile in enumerate(grounds):
                cell = tmp / f'cell-{row}.png'
                r.run('magick', '-size', '124x100', 'tile:' + str(tile), cell)
                places += [(cell, 18 + col*130, 82 + row*122) for col in range(8)]
            composite(bg, places, bg)
            for col, f in enumerate(SHOWN):
                r.note(bg, f'{f*11.25:g} deg', 42 + col*130, 77, 12)
            paths = []
            for k in range(steps):
                p = tmp / f'{destination.stem}-{k:02d}.png'
                composite(bg, [(frames_for(f, k), 48 + col*130, 99 + row*122)
                               for row in range(2) for col, f in enumerate(SHOWN)], p)
                paths.append(p)
            gif(paths, destination, delay, pause)
            return paths

        fast = {k: decoded[f'frames/rotor/{k:02d}.png'] for k in range(4)}
        slow = {k: decoded[f'frames/slow-rotor/{k:02d}.png'] for k in range(4)}
        proj = lambda f: projection[f'{f:02d}']
        facing_board('FLYING / FAST ROTOR OVERLAY',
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
        fire_frames = facing_board('CHIN CANNON / EIGHT MUZZLE DIRECTIONS', firing, ART / 'native-firing.gif', 8, pause=50)
        r.run('magick', fire_frames[0], ART / 'native-peak-muzzle.png')
        products.append(ART / 'native-peak-muzzle.png')

        turn_bg = tmp / 'turn-bg.png'
        r.label_canvas(turn_bg, 420, 250, 'DRAFT SKIMMER / 32-FACING TURN',
                       'idle body + fast rotor overlay, 80 ms per facing')
        cell = tmp / 'turn-cell.png'
        r.run('magick', '-size', '180x150', 'tile:' + str(grounds[0]), cell)
        composite(turn_bg, [(cell, 120, 80)], turn_bg)
        paths = []
        for f in FACINGS:
            p = tmp / f'turn-{f:02d}.png'
            composite(turn_bg, [(sprite(f'fly-{f}-{f % 4}', assemble(body(f), fast[f % 4], proj(f))), 178, 113)], p)
            paths.append(p)
        gif(paths, ART / 'native-turn.gif', 8)

        alignment_board = ART / 'native-overlay-alignment.png'
        r.label_canvas(alignment_board, 1100, 520, 'DRAFT SKIMMER / ROTOR OVERLAY ALIGNMENT (2x native)',
                       '3D render above / idle + 1x4 disc overlay at projected offsets middle / alpha mismatch (red) below')
        places = []
        for col, f in enumerate(SHOWN):
            real = decoded[f'frames/assembled/{f:02d}/00.png']
            comp = assemble(decoded[f'frames/idle/{f:02d}/00.png'], slow[0], proj(f))
            diff = bytearray(128*128*4)
            for i in range(0, len(diff), 4):
                if abs(comp[i + 3] - real[i + 3]) > 64:
                    diff[i:i + 4] = b'\xff\x30\x30\xff'
                elif comp[i + 3] or real[i + 3]:
                    diff[i:i + 4] = b'\x55\x5e\x5c\xff'
            for row, data in enumerate((real, comp, bytes(diff))):
                places.append((sprite(f'align-{f}-{row}', data, native=False), 8 + col*136, 70 + row*148))
            r.note(alignment_board, f'{f*11.25:g} deg', 40 + col*136, 66, 12)
        composite(alignment_board, places, alignment_board)
        products.append(alignment_board)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 450, 'OWNERSHIP / ASH AND CONCRETE',
                       'Idle body + fast rotor overlay / illustrative HSV / not PlayerColorShift')
        places = []
        for row, tile in enumerate(grounds):
            for col, color in enumerate(r.COLORS):
                c = tmp / f'own-{row}-{col}.png'
                r.run('magick', '-size', '192x148', 'tile:' + str(tile), c)
                composite(c, [(sprite(f'own-{color}', assemble(body(4, color), fast[0], proj(4))), 64, 42)], c)
                places.append((c, 20 + 202*col, 76 + 180*row))
                r.note(ownership, f'{color} / {("ash", "concrete")[row]}', 25 + 202*col, 242 + 180*row)
        composite(ownership, places, ownership)
        products.append(ownership)

        rest = ART / 'native-rest-comparison.png'
        r.label_canvas(rest, 1060, 285, 'DRAFT SKIMMER / ACCEPTED DESIGN AND ANIMATED REST',
                       'Accepted static v2 above (blades turn with the body) / idle + slow-rotor overlay below')
        places = []
        for col, f in enumerate(SHOWN):
            pixels, _ = r.rgba(MOD / f'art/aircraft/skimmer/frames/assembled/{f:02d}.png', 128)
            places += [(sprite(f'static-{f}', r.recolor(pixels, r.COLORS['red'])[0]), 48 + col*130, 89),
                       (sprite(f'slow-{f}-0', assemble(body(f), slow[0], proj(f))), 48 + col*130, 193)]
            r.note(rest, f'{f*11.25:g} deg', 42 + col*130, 77, 12)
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
    # A reproduction inside the reviewed art would compare the export with itself.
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
    fades = checks(decoded)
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
            'asset': 'Draft Skimmer', 'status': 'offline aircraft animation candidate; no gameplay integration',
            'source': str(SOURCE.relative_to(MOD)), 'source_sha256': receipt['source_sha256'],
            'static_source_sha256': receipt['static_source_sha256'], 'renderer_scripts': receipt['scripts'],
            'blender': receipt['blender'],
            'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                               ('review_aircraft_animation.py', 'review_aircraft.py', 'review_emplacement.py', 'provenance.py')},
            'contract': {'frame_size': [128, 128], 'scale': .5, 'offset': [0, -7], 'camera_ortho_scale': 4.9,
                         'classic_facings': False, 'idle': '32 x 1', 'rotor': '1 x 4 (flat disc + blur)',
                         'slow-rotor': '1 x 4 (sharp blades)', 'muzzle': '8 x 3', 'landed': None,
                         'overlay_sprites_centred_on_origin': True, 'frame_ms': 40},
            'projection': receipt['projection'], 'proposed_offsets': receipt['proposed_offsets'],
            'checks': {'overlay_alignment': aligned, 'alpha_tolerance_px': ALPHA_TOL,
                       'neighbour_slack_px': NEIGHBOUR_SLACK, 'control_minimum_px': CONTROL_MIN,
                       'control_ratio': CONTROL_RATIO, 'muzzle_fade_alpha_px': fades,
                       'saved_source_frames_reproduced': reproduced, 'mcp_sample_frames_reproduced': mcp_count},
            'frames': {n: {'sha256': r.sha(ART / n), 'rgba_sha256': hashlib.sha256(d).hexdigest()}
                       for n, d in decoded.items()},
            'products': products, 'runtime_changed': False, 'in_game_verified': False,
            'weapon_mechanics_defined': False,
            'ownership_verification': 'Illustrative HSV only; no engine PlayerColorShift verification',
            'limitations': ['Proposed overlay/armament offsets are unverified in the engine',
                            'Rotor and muzzle sequence ticks, ZOffsets and facings mapping are packing-stage work',
                            'No wreck sprite (husk reuses idle + rotor), no icon, no packing']}
        (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (ART / 'preservation.json').write_text(json.dumps({
            'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
            'baseline_commit': doc.get('base_commit'), 'excluded_prefixes': static.EXCLUDED,
            'preexisting_files_checked': len(checked), 'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    worst = max(v['aligned_alpha_px'] for v in aligned.values())
    weakest = min(v['control_2px_alpha_px'] for v in aligned.values())
    print(json.dumps({'frames': len(decoded), 'alignment_worst_alpha_px': worst, 'control_weakest_alpha_px': weakest,
                      'reproduced': reproduced, 'mcp_reproduced': mcp_count,
                      'preexisting_files_unchanged': len(checked), 'products': list(products)}))


if __name__ == '__main__':
    main()
