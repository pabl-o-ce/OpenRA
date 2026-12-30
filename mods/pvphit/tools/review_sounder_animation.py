"""Validate the Sounding Tower animation (GitHub #29, gate A) and write native boards and GIFs.

Run after tools/sounder_animation.py render --mode sprites (into art/sounding-tower-animation) and
--mode verify (into an isolated directory). Helpers: tools/review_emplacement.py and
tools/provenance.py, unchanged. Checks:
  - receipt complete; animated source hash; static source = the S-accepted source; every renderer
    accepted by provenance and the scripts shared with S identical to the S manifest
  - exact inventory and playing order; untrimmed margins; no cyan
  - tower layer + head layer equals the S-accepted frames at facings 0, 8, 16 and 24 outside the
    slit (its light is animated now), except for the head's shade on the crown
  - the tower layer changes only in the slit; no repeated pictures; no jump where a loop closes
    (every step size is measured and reported)
  - waves: one empty picture, rings in all others, no repeats within a pause (a ring clear of the head
    looks the same in every pause); the playing order is as long as
    the head's and shows rings only while the head rests; no ownership colour; nothing drawn where
    the ring passes behind the head (measured)
  - make: no held frames, area never shrinks before the jaws open, slit dark until the last frame,
    and the last frame flows into the loop
  - mask-only ownership recolouring; every frame pixel-identical in the isolated reproduction;
    preservation baseline (files named with --intentional may differ)
GIFs at native 1x and 2x nearest, on ash. Nothing is packed or wired.
"""
import argparse
import colorsys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r
import review_sounder as rs

MOD = r.MOD
ART = MOD / 'art/sounding-tower-animation'
S_ART = rs.ART
SOURCE = MOD / 'art/source/sounding-tower/sounder-animated.blend'
STATIC = rs.SOURCE
LAYERS = {'idle': 8, 'damaged-idle': 8, 'head': 68, 'damaged-head': 68, 'waves': 41, 'damaged-waves': 41, 'make': 14}
TICK_MS = {'idle': 100, 'damaged-idle': 100, 'head': 80, 'damaged-head': 80, 'waves': 80, 'damaged-waves': 80, 'make': 100}
RENDERERS = set(rs.RENDERERS) | {'flak_animation.py', 'sounder_animation.py'}
REST = {0: 0, 8: 17, 16: 34, 24: 51}      # S facing -> head picture
BANNERS = 7                               # make frame; ownership colour starts here
JAWS_OPEN = 10                            # make frame
SLIT = (116, 112, 140, 166)               # slit and its glow in the 256 px frame: x0, y0, x1, y1
CROWN = (84, 76, 172, 124)                # crown top, where the head's shade falls
SHADE = 90                                # largest visible change (native size) allowed there between layers and S
STILL = 6                                 # the same for every other fixed pixel
STEP = 1.6                                # the wrap may change at most this times the median step


def rel(layer, step):
    return f'frames/{layer}/00/{step:02d}.png'


def check_receipt(status, s_manifest):
    total = sum(LAYERS.values())
    if status.get('running') or status.get('error') or status.get('done') != total or status.get('total') != total:
        raise ValueError('Render batch incomplete')
    if status['source_sha256'] != r.sha(SOURCE):
        raise ValueError('Animated source changed since rendering')
    if status['static_source_sha256'] != r.sha(STATIC) or status['static_source_sha256'] != s_manifest['source_sha256']:
        raise ValueError('Static source is not the S-accepted one')
    if set(status['scripts']) != RENDERERS:
        raise ValueError('Unexpected renderer dependency set: ' + repr(set(status['scripts']) ^ RENDERERS))
    for name, digest in status['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer changed since rendering: ' + name)
    for name, digest in s_manifest['renderer_scripts'].items():
        if not provenance.same_tool(name, status['scripts'][name], digest):
            raise ValueError('Script differs from the S-accepted render: ' + name)
    if {k: v[1] for k, v in status['layers'].items()} != LAYERS or status['tick_ms'] != TICK_MS:
        raise ValueError('Layer table differs')
    order = status['head_order']
    if len(order) != 100 or set(order) != set(range(LAYERS['head'])):
        raise ValueError('Head playing order does not use every picture')
    waves = status['waves_order']
    if len(waves) != len(order) or set(waves) != set(range(LAYERS['waves'])):
        raise ValueError('Waves playing order does not match the head')
    if any(w and h not in REST.values() and h % 17 < 14 for w, h in zip(waves, order)):
        raise ValueError('Rings while the head turns')


def has_mask(data):
    return any(data[i+3] and .27 <= h <= .42 and s > .15 for i in range(0, len(data), 4)
               for h, s, _ in [colorsys.rgb_to_hsv(*(c / 255 for c in data[i:i+3]))])


def pixels(path):
    return r.run('magick', path, '-depth', '8', 'RGBA:-')


def frame_facts(path):
    """Decoded pixels plus the facts that need a full scan (run in worker processes)."""
    if path.parts[-3].endswith('waves') and path.stem == '00':
        data = r.run('magick', path, '-depth', '8', 'RGBA:-')
        if any(data[3::4]):
            raise ValueError('The empty waves picture is not empty')
        return data, data, {'sha256': r.sha(path), 'rgba_sha256': hashlib.sha256(data).hexdigest(), 'alpha_bounds': None,
                            'opaque_px': 0, 'mask_px': 0}, False
    data, bounds = r.rgba(path, 256)
    cyan = any(data[i+3] > 100 and data[i+2] > 110 and data[i+1] > 90 and data[i+2] > data[i] + 50
               for i in range(0, len(data), 4))
    if (path.parts[-3].endswith('waves') or path.parts[-3] == 'make' and int(path.stem) < BANNERS) and not has_mask(data):
        recoloured, mask = data, 0                      # no banners yet, so nothing to recolour
    else:
        recoloured, mask = r.recolor(data, r.COLORS['red'])
    return data, recoloured, {'sha256': r.sha(path), 'rgba_sha256': hashlib.sha256(data).hexdigest(), 'alpha_bounds': bounds,
                              'opaque_px': sum(1 for v in data[3::4] if v > 128), 'mask_px': mask}, cyan


def native(paths):
    """Opacity-weighted native-size pixels of one frame, or of frames laid over each other."""
    args = ['magick', paths[0]]
    for p in paths[1:]:
        args += [p, '-compose', 'over', '-composite']
    data = r.run(*args, '-resize', '50%', '-depth', '8', 'RGBA:-')
    return [tuple(c * data[i+3] / 255 for c in data[i:i+3]) + (data[i+3],) for i in range(0, len(data), 4)]


def largest(a, c, only=None, skip=()):
    """Largest visible channel change inside `only` (or everywhere) and outside every `skip` window."""
    inside = lambda i, w: w[0] <= i % 128 * 2 < w[2] and w[1] <= i // 128 * 2 < w[3]
    return round(max((abs(p - q) for i, (u, v) in enumerate(zip(a, c)) if u != v
                      and (only is None or inside(i, only)) and not any(inside(i, w) for w in skip)
                      for p, q in zip(u, v)), default=0), 1)


def moved(a, c):
    return sum(1 for u, v in zip(a, c) if u != v and max(abs(p - q) for p, q in zip(u, v)) > 24)


def slit_lit(data):
    return sum(1 for y in range(SLIT[1], SLIT[3]) for x in range(SLIT[0], SLIT[2])
               for i in [(y * 256 + x) * 4] if data[i] > 200 and data[i+1] > 70 and data[i] - data[i+2] > 90)


def validate(verification):
    s_manifest = json.loads((S_ART / 'export-manifest.json').read_text())
    status = json.loads((ART / 'sprites-status.json').read_text())
    check_receipt(status, s_manifest)
    expected = {rel(layer, k) for layer, n in LAYERS.items() for k in range(n)}
    if set(status['outputs']) != expected or {str(p.relative_to(ART)) for p in (ART / 'frames').rglob('*.png')} != expected:
        raise ValueError('Unexpected frame set')
    names = sorted(expected)
    receipt = json.loads((r.isolated_verification(verification, ART) / 'verify-status.json').read_text())
    check_receipt(receipt, s_manifest)
    if receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction scripts differ')
    with ProcessPoolExecutor(10) as pool:
        ours = pool.map(frame_facts, [ART / n for n in names])
        again = pool.map(pixels, [verification / n for n in names])
        decoded, red, frames = {}, {}, {}
        for name, (data, recoloured, facts, cyan), copy in zip(names, ours, again):
            if cyan:
                raise ValueError('Cyan pixels: ' + name)
            if copy != data:
                raise ValueError('Reproduction RGBA mismatch: ' + name)
            decoded[name], red[name], frames[name] = data, recoloured, facts
    with ThreadPoolExecutor(10) as pool:
        small = dict(zip(names, pool.map(lambda n: native([ART / n]), names)))
    measured = {'layers_vs_S': {}, 'steps': {}}
    for state, prefix in (('intact', ''), ('damaged', 'damaged-')):
        for facing, picture in REST.items():
            accepted = f'frames/{state}/{facing:02d}.png'
            if r.sha(S_ART / accepted) != s_manifest['frames'][accepted]['sha256']:
                raise ValueError('S frame is not the accepted one: ' + accepted)
            both = native([ART / rel(prefix + 'idle', 0), ART / rel(prefix + 'head', picture)])
            goal = native([S_ART / accepted])
            shade, rest = largest(both, goal, CROWN), largest(both, goal, None, (CROWN, SLIT))
            measured['layers_vs_S'][f'{state} {facing}'] = {'crown_shade': shade, 'elsewhere': rest}
            if shade > SHADE or rest > STILL:
                raise ValueError(f'Layers differ from step S: {state} {facing} {shade} {rest}')
        base = [small[rel(prefix + 'idle', k)] for k in range(LAYERS['idle'])]
        drift = max(largest(base[0], c, None, (SLIT,)) for c in base[1:])
        if drift > STILL:
            raise ValueError(f'Tower changes outside the slit: {state} {drift}')
        measured[state + '_tower_drift'] = drift
        order = status['head_order']
        for layer, play in ((prefix + 'idle', list(range(LAYERS['idle']))), (prefix + 'head', order)):
            if len({frames[rel(layer, k)]['rgba_sha256'] for k in range(LAYERS[layer])}) != LAYERS[layer]:
                raise ValueError('Repeated picture in ' + layer)
            steps = [moved(small[rel(layer, x)], small[rel(layer, y)]) for x, y in zip(play, play[1:] + play[:1]) if x != y]
            wrap = moved(small[rel(layer, play[-1])], small[rel(layer, play[0])])
            measured['steps'][layer] = {'median': sorted(steps)[len(steps) // 2], 'largest': max(steps), 'wrap': wrap}
            if wrap > STEP * max(1, sorted(steps)[len(steps) // 2]):
                raise ValueError(f'Loop jumps at the wrap: {layer} {measured["steps"][layer]}')
    for prefix in ('', 'damaged-'):
        facts = [frames[rel(prefix + 'waves', k)] for k in range(LAYERS['waves'])]
        seen = {}
        for k, f in enumerate(facts):
            seen.setdefault(f['rgba_sha256'], set()).add(-1 if not k else (k - 1) % 10)
        if any(len(moments) > 1 for moments in seen.values()) or any(not f['alpha_bounds'] for f in facts[1:]):
            raise ValueError('Waves repeat a picture or lack a ring')
        if any(f['mask_px'] for f in facts):
            raise ValueError('Ownership colour in the waves: ' + repr([f['mask_px'] for f in facts]))
        measured[prefix + 'waves_visible_px'] = [sum(v > 40 for v in decoded[rel(prefix + 'waves', k)][3::4]) for k in range(1, 11)]
    make = [rel('make', k) for k in range(LAYERS['make'])]
    if any(decoded[x] == decoded[y] for x, y in zip(make, make[1:])):
        raise ValueError('Held frame in make')
    masks = [frames[name]['mask_px'] for name in make]
    if max(masks[:BANNERS]) > 10 or min(masks[BANNERS:]) < 400:
        raise ValueError(f'Ownership colour must start with the banners: {masks}')
    area = [frames[name]['opaque_px'] for name in make]
    if any(y < x for x, y in zip(area[:JAWS_OPEN], area[1:JAWS_OPEN])):
        raise ValueError(f'Make shrinks before the jaws open: {area}')
    lit = [slit_lit(decoded[name]) for name in make]
    if any(lit[:-1]) or not lit[-1]:
        raise ValueError(f'The slit must light only in the last make frame: {lit}')
    start = native([ART / rel('idle', 0), ART / rel('head', 0)])
    measured['make_to_loop'] = {'crown_shade': largest(small[make[-1]], start, CROWN),
                                'elsewhere': largest(small[make[-1]], start, None, (CROWN,))}
    if measured['make_to_loop']['crown_shade'] > SHADE or measured['make_to_loop']['elsewhere'] > STILL:
        raise ValueError(f'Make does not flow into the loop: {measured["make_to_loop"]}')
    measured.update(make_opaque_px=area, make_mask_px=masks, make_slit_lit_px=lit)
    return status, frames, decoded, red, measured


def boards(decoded, red, order, waves):
    products, references = [], {'art/environment/ground.png': r.sha(MOD / 'art/environment/ground.png')}
    with tempfile.TemporaryDirectory(prefix='sounder-anim-review-') as tmp, ThreadPoolExecutor(12) as pool:
        tmp = Path(tmp)
        tile, ground = tmp / 'ash.png', tmp / 'ground.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)
        r.run('magick', '-size', '128x128', 'tile:' + str(tile), ground)
        sprite = lambda name: tmp / ('s-' + name.replace('/', '-'))

        def shrink(name):
            r.write_png(sprite(name), red[name], 256)
            r.run('magick', sprite(name), '-resize', '50%', sprite(name))
        list(pool.map(shrink, red))

        def scene(names, zoom, off=False):
            """Sprites over ash; `off` adds the engine's dark tint for a building without power."""
            p = tmp / f'c-{zoom}-{int(off)}-{"+".join(n.replace("/", "-") for n in names) or "bare"}'
            p = p.with_suffix('.png')
            if not p.exists():
                args = ['magick', ground]
                for n in names:
                    args += ['(', sprite(n), *(('-fill', 'black', '-colorize', '70') if off else ()), ')', '-compose', 'over', '-composite']
                r.run(*args, '-filter', 'point', '-resize', f'{zoom*100}%', p)
            return p

        def sheet(out, title, subtitle, rows, columns):
            """rows: list of (label, [sprite name lists]); cells are 2x crops."""
            r.label_canvas(out, 20 + columns * 116, 66 + sum(176 * -(-len(cells) // columns) for _, cells in rows), title, subtitle)
            y = 66
            for label, cells in rows:
                for i, names in enumerate(cells):
                    p = tmp / f'crop-{len(list(tmp.glob("crop-*")))}.png'
                    r.run('magick', scene(names, 2), '-crop', '112x158+72+24', '+repage', p)
                    r.paste(out, p, 20 + 116 * (i % columns), y + 176 * (i // columns))
                r.note(out, label, 24, y + 170, 12)
                y += 176 * -(-len(cells) // columns)
            products.append(out)
        both = lambda prefix, k: [rel(prefix + 'idle', 0), rel(prefix + 'head', k)]
        for prefix, title in (('', 'INTACT'), ('damaged-', 'DAMAGED')):
            sheet(ART / f'native-{prefix}layers.png', f'SOUNDING TOWER / {title} LAYERS',
                  'Tower alone (8 frames, 100 ms), then the first quarter turn and its three jaw twitches - 2x nearest-neighbour',
                  [(prefix + 'idle', [[rel(prefix + 'idle', k)] for k in range(8)]),
                   (prefix + 'head over ' + prefix + 'idle', [both(prefix, k) for k in range(17)])], 9)
            sheet(ART / f'native-{prefix}waves.png', f'SOUNDING TOWER / {title} SOUND RINGS',
                  'First, second and last pause, 80 ms per picture - 2x nearest-neighbour',
                  [(f'pause {q + 1}', [[rel(prefix + 'idle', 0), rel(prefix + 'head', order[q*25+15+i]), rel(prefix + 'waves', waves[q*25+15+i])]
                                       for i in range(10)]) for q in (0, 1, 3)], 10)
        sheet(ART / 'native-build-up.png', 'SOUNDING TOWER / BUILD-UP', '14 frames, 100 ms - 2x nearest-neighbour',
              [('make', [[rel('make', k)] for k in range(14)])], 7)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 270, 'OWNERSHIP / JAWS SEEN FROM BEHIND',
                       'Offline HSV colour previews of tower and head picture 34 - native 0.5 scale - not PlayerColorShift')
        for col, (color, rgb) in enumerate(r.COLORS.items()):
            cell = tmp / f'own-{color}.png'
            r.run('magick', '-size', '128x128', 'tile:' + str(tile), cell)
            for name in both('', 34):
                p = tmp / 'own.png'
                r.write_png(p, r.recolor(decoded[name], rgb)[0], 256)
                r.run('magick', p, '-resize', '50%', p)
                r.paste(cell, p, 0, 0)
            r.paste(ownership, cell, 40 + 202 * col, 80)
            r.note(ownership, color, 45 + 202 * col, 230)
        products.append(ownership)

        def loop(prefix, first, last, off=False):
            """(sprites, off) every 80 ms of the running tower between two times in ms."""
            return [([rel(prefix + 'idle', t // 100 % 8), rel(prefix + 'head', order[t // 80 % 100])]
                     + ([] if off else [rel(prefix + 'waves', waves[t // 80 % 100])] if waves[t // 80 % 100] else []), off)
                    for t in range(first, last, 80)]
        make = [([rel('make', k)], False) for k in range(14)]
        plans = {'native-idle.gif': [(80, c) for c in loop('', 0, 8000)],
                 'native-damaged-idle.gif': [(80, c) for c in loop('damaged-', 0, 8000)],
                 'native-make.gif': [(400, ([], False))] + [(100, c) for c in make] + [(80, c) for c in loop('', 0, 3200)],
                 'native-sell.gif': [(80, c) for c in loop('', 0, 1040)] + [(100, c) for c in make[::-1]] + [(600, ([], False))],
                 'native-power-off.gif': [(80, c) for c in loop('', 0, 1520)]
                                         + [(2000, loop('', 1440, 1520, True)[0])]
                                         + [(80, c) for c in loop('', 1520, 4000)]}

        def gif(job):
            name, plan, zoom = job
            out = ART / (name if zoom == 1 else name.replace('.gif', '-2x.gif'))
            args = ['magick', '-loop', '0']
            for ms, (names, off) in plan:
                args += ['-delay', str(ms // 10), scene(names, zoom, off)]
            r.run(*args, '+dither', '-colors', '255', '-layers', 'optimize', out)
            return out
        cells = {(tuple(names), zoom, off) for plan in plans.values() for _, (names, off) in plan for zoom in (1, 2)}
        list(pool.map(lambda c: scene(list(c[0]), c[1], c[2]), cells))
        products += list(pool.map(gif, [(name, plan, zoom) for name, plan in plans.items() for zoom in (1, 2)]))
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--intentional', nargs='*', default=[])
    args = parser.parse_args()
    status, frames, decoded, red, measured = validate(args.verification_dir)
    baseline = json.loads(args.baseline.read_text())['files']
    altered = [n for n, digest in baseline.items() if not (MOD / n).is_file() or r.sha(MOD / n) != digest]
    if set(altered) - set(args.intentional):
        raise ValueError('Preexisting files changed: ' + repr(sorted(set(altered) - set(args.intentional))))
    products, references = boards(decoded, red, status['head_order'], status['waves_order'])
    manifest = {
        'asset': 'Sounding Tower', 'actor': 'FC.SOUNDER', 'image': 'fc-sounder', 'issue': 29,
        'status': 'offline animation review only (step A)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'static_source_sha256': status['static_source_sha256'], 'renderer_scripts': status['scripts'],
        'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in ('review_sounder_animation.py', 'review_sounder.py',
                                                                 'review_emplacement.py', 'provenance.py')},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'layers': LAYERS, 'tick_ms': TICK_MS,
                     'head_order': status['head_order'], 'head_rest_pictures': REST,
                     'waves_order': status['waves_order'],
                     'wiring': 'idle = body; head = WithIdleOverlay (pause without power, hidden while building); waves = second WithIdleOverlay, paused with the head and also hidden without power; make = whole building',
                     'death': 'shared FCVehicleDeath', 'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'cyan_pixels': 0, 'mask_only_recoloring': True,
                   'every_frame_reproduced': True, **measured},
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['No in-game evidence or engine palette acceptance', 'GIFs use illustrative HSV recoloring',
                        'The power-off tint in the GIF imitates the engine overlay']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline), 'preexisting_files_checked': len(baseline),
        'changed_intentional': altered, 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'frames': len(frames), 'preexisting_files_unchanged': len(baseline) - len(altered), **measured}, indent=1))


if __name__ == '__main__':
    main()
