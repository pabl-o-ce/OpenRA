"""Infantry Phase 0 size test: validate block-out renders and compose offline review boards.

  python3 tools/review_infantry_sizing.py baseline --out .work/infantry-size-<date>/baseline.json
  python3 tools/review_infantry_sizing.py review --render RENDER_DIR --verification-dir VERIFY_DIR \
      --baseline BASELINE_JSON

Uses the standard library, ImageMagick and the accepted review_emplacement helpers (imported
unchanged). Boards go to art/army-expansion-infantry/size/; frames stay in the .work render dir.
Nothing here packs runtime art or touches rules, sequences or maps. Ownership colours use the
offline HSV mask helper, not the engine's PlayerColorShift.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import tempfile

import review_emplacement as r

MOD = r.MOD
ART = MOD/'art/army-expansion-infantry/size'
SOURCE = MOD/'art/source/army-expansion-infantry/infantry-blockout.blend'
CANVAS = 96
HEIGHTS = {'h18': 1.8, 'h22': 2.2, 'h26': 2.6}
FACINGS = tuple(range(8))
RUN_FRAMES = 6
PX_PER_BU = 128/4.9           # vehicle studio density, shared by every family compared here
ELEVATION = 0.7071067811865476  # cos 45: vertical world offset -> screen offset
CANDIDATE_FRAMES = (48, 56, 64, 72, 80)


def tracked():
    out = subprocess.check_output(['git', 'ls-files', '-z', '--', '.'], cwd=MOD)
    return sorted(p for p in out.decode().split('\0') if p)


def baseline(path):
    path = Path(path)
    if path.exists():
        raise FileExistsError('Baseline already recorded: '+str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    files = {p: r.sha(MOD/p) for p in tracked() if (MOD/p).is_file()}
    path.write_text(json.dumps({'scope': 'git-tracked files under mods/pvphit', 'files': files}, indent=1)+'\n')
    return len(files)


def compare(path):
    files = json.loads(Path(path).read_text())['files']
    changed = sorted(p for p, digest in files.items() if not (MOD/p).is_file() or r.sha(MOD/p) != digest)
    return changed


def decode(path):
    """RGBA bytes and alpha bounds; the roomy render canvas itself must never clip."""
    actual = r.run('magick', 'identify', '-format', '%wx%h %[channels]', path).decode()
    if not actual.startswith(f'{CANVAS}x{CANVAS} ') or 'a' not in actual.split()[1]:
        raise ValueError(f'Unexpected RGBA canvas: {path}: {actual}')
    data = r.run('magick', path, '-depth', '8', 'RGBA:-')
    opaque = [i for i, a in enumerate(data[3::4]) if a]
    if not opaque:
        raise ValueError(f'Empty image: {path}')
    bounds = [min(i % CANVAS for i in opaque), min(i // CANVAS for i in opaque),
              max(i % CANVAS for i in opaque), max(i // CANVAS for i in opaque)]
    if min(bounds[:2]) < 1 or max(bounds[2:]) > CANVAS-2:
        raise ValueError(f'Render canvas clipped: {path}: {bounds}')
    return data, bounds


def expected():
    names = set()
    for h in HEIGHTS:
        names |= {f'{h}/stand/{f}.png' for f in FACINGS}
        names |= {f'{h}/run/{f}-{i}.png' for f in FACINGS for i in range(RUN_FRAMES)}
        names.add(f'{h}/lying.png')
    return names


def receipt_ok(receipt, total):
    return not receipt['running'] and not receipt['error'] and receipt['done'] == receipt['total'] == total


def needed(extent):
    """Smallest square frame (multiple of 8) holding an extent with the reviewers' 2 px margin."""
    side = max(extent)+1+4
    return -(-side//8)*8


def png(tmp, data, name, rgb=None):
    if rgb:
        data, _ = r.recolor(data, rgb)
    p = tmp/name
    r.write_png(p, data, CANVAS)
    return p


def half(path, size):
    """Native gameplay size: the 0.5 sequence scale every pvphit family uses."""
    r.run('magick', path, '-resize', '50%', path)
    return size//2


def reference(tmp, name):
    """Current-roster frame 0 as RGBA, size, and ground-anchor y in the full-size frame."""
    p = tmp/f'ref-{name}.png'
    if name in ('scout', 'tank'):
        body = MOD/f'art/motion/{name}/body.png'
        turret = MOD/('art/vehicles/scout/turret.png' if name == 'scout' else 'art/motion/tank/turret.png')
        r.run('magick', body, '-crop', '128x128+0+0', '+repage', p)
        t = tmp/'turret.png'
        r.run('magick', turret, '-crop', '128x128+0+0', '+repage', t)
        r.run('magick', p, t, '-compose', 'over', '-composite', p)
        inputs = [body, turret]
        size, target = 128, .75
    elif name == 'cinder':
        src = MOD/'art/directorate-expansion/cinder/intact/00.png'
        r.run('magick', src, p)
        inputs, size, target = [src], 128, .75
    else:
        src = MOD/'art/core-buildings/hq/idle.png'
        r.run('magick', src, '-crop', '256x256+0+0', '+repage', p)
        inputs, size, target = [src], 256, 1.5
    data, _ = r.rgba(p, size)
    data, _ = r.recolor(data, r.COLORS['red'])
    r.write_png(p, data, size)
    return p, size, size/2+target*PX_PER_BU*ELEVATION, {str(i.relative_to(MOD)): r.sha(i) for i in inputs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('baseline').add_argument('--out', type=Path, required=True)
    review = sub.add_parser('review')
    review.add_argument('--render', type=Path, required=True)
    review.add_argument('--verification-dir', type=Path, required=True)
    review.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'baseline':
        print(json.dumps({'baseline_files': baseline(args.out)}))
        return
    # Checked before anything is read or written: the boards below write into ART.
    r.isolated_verification(args.verification_dir, ART)
    r.isolated_verification(args.render, ART)

    receipt = json.loads((args.render/'render-status.json').read_text())
    if not receipt_ok(receipt, len(expected())) or set(receipt['outputs']) != expected():
        raise ValueError('Incomplete or unexpected render batch')
    if receipt['sources'] != {SOURCE.name: r.sha(SOURCE)}:
        raise ValueError('Saved block-out source changed since rendering')
    for name, digest in receipt['scripts'].items():
        if r.sha(MOD/'tools'/name) != digest:
            raise ValueError('Renderer dependency changed: '+name)
    anchor = receipt['anchor_px']

    decoded, frames, masks = {}, {}, {}
    for name in sorted(expected()):
        data, bounds = decode(args.render/name)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(args.render/name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds}
        if '/lying' not in name:
            masks[name] = r.recolor(data, r.COLORS['red'])[1]
    for h in HEIGHTS:
        if len({decoded[f'{h}/stand/{f}.png'] for f in FACINGS}) != len(FACINGS):
            raise ValueError('Duplicate stand directions: '+h)
        if len({decoded[f'{h}/run/0-{i}.png'] for i in range(RUN_FRAMES)}) != RUN_FRAMES:
            raise ValueError('Run frames do not change: '+h)

    verify = json.loads((args.verification_dir/'render-status.json').read_text())
    if not receipt_ok(verify, 3*len(HEIGHTS)) or not verify['verify']:
        raise ValueError('Incomplete saved-source reproduction')
    if any(verify[k] != receipt[k] for k in ('sources', 'scripts', 'anchor_px', 'canvas', 'ortho_scale')):
        raise ValueError('Verification inputs differ')
    reproduced = []
    for name in verify['outputs']:
        if decode(args.verification_dir/name)[0] != decoded[name]:
            raise ValueError('Saved-source render differs: '+name)
        reproduced.append(name)

    # Extents relative to the ground anchor decide the frame size; the anchor can sit anywhere
    # in the runtime frame (sequence Offset), so only width and height of the union matter.
    metrics = {}
    for h, height in HEIGHTS.items():
        upright = [frames[n]['alpha_bounds'] for n in frames if n.startswith(h+'/') and '/lying' not in n]
        union = [min(b[0] for b in upright), min(b[1] for b in upright),
                 max(b[2] for b in upright), max(b[3] for b in upright)]
        lying = frames[f'{h}/lying.png']['alpha_bounds']
        stand = frames[f'{h}/stand/0.png']['alpha_bounds']
        upright_frame = needed((union[2]-union[0], union[3]-union[1]))
        lying_frame = needed((lying[2]-lying[0], lying[3]-lying[1]))
        metrics[h] = {'height_bu': height,
                      'stand_px_tall_native': round((stand[3]-stand[1]+1)/2, 1),
                      'upright_union_bounds': union, 'lying_bounds': lying,
                      'frame_needed_upright': upright_frame, 'frame_needed_lying': lying_frame,
                      'fits_64': max(upright_frame, lying_frame) <= 64,
                      'anchor_in_64_frame': None}
        if metrics[h]['fits_64']:
            # Where the ground anchor would land if the upright union is centred in a 64 frame.
            cx, cy = (union[0]+union[2])/2, (union[1]+union[3])/2
            metrics[h]['anchor_in_64_frame'] = [round(32+anchor[0]-cx, 1), round(32+anchor[1]-cy, 1)]

    ART.mkdir(parents=True, exist_ok=True)
    reference_inputs = {'art/environment/ground.png': r.sha(MOD/'art/environment/ground.png')}
    with tempfile.TemporaryDirectory(prefix='infantry-size-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp/f'ground-{index}.png'
            r.run('magick', MOD/'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)

        # 1. Size comparison on a shared ground line, ash row then concrete row.
        comparison = ART/'native-size-comparison.png'
        refs = [('Relay Scout', 'scout'), ('K-6 Tank', 'tank'), ('Cinder', 'cinder'), ('Headquarters', 'hq')]
        width, row_h, baseline_y = 1040, 190, 140
        r.label_canvas(comparison, width, 80+2*row_h+40, 'INFANTRY SIZE TEST / NATIVE SCALE',
                       'Block-out soldier at three heights beside the current roster - scale 0.5, aligned on the '
                       'ground anchor - ash row, concrete row - offline composite')
        items = []
        for label, name in refs:
            p, size, anchor_y, inputs = reference(tmp, name)
            reference_inputs.update(inputs)
            items.append((label, p, size, anchor_y))
        for h, height in HEIGHTS.items():
            p = png(tmp, decoded[f'{h}/stand/1.png'], f'stand-{h}.png', r.COLORS['red'])
            items.append((f'{height} BU / {metrics[h]["stand_px_tall_native"]:g} px', p, CANVAS, anchor[1]))
        for row, tile in enumerate(tiles):
            strip = tmp/'strip.png'
            r.run('magick', '-size', f'{width-40}x{row_h}', 'tile:'+str(tile), strip)
            x = 10
            for label, p, size, anchor_y in items:
                q = tmp/'item.png'
                r.run('magick', p, q)
                shown = half(q, size)
                slot = max(shown, 7*len(label))+24   # label width decides the spacing
                r.paste(strip, q, x+(slot-24-shown)//2, round(baseline_y - anchor_y/2))
                if row == 0:
                    r.note(comparison, label, 20+x, 98, 12)
                x += slot
            r.paste(comparison, strip, 20, 105+row*(row_h+5))
        r.note(comparison, 'Last three: block-out soldier, model height in Blender units / measured standing '
               'height in native pixels (facing 45 deg). 1 cell = 24 px.', 20, 80+2*row_h+60, 13)

        # 2. Ownership colours on ash and concrete.
        ownership = ART/'native-ownership.png'
        r.label_canvas(ownership, 760, 90+len(HEIGHTS)*120, 'INFANTRY SIZE TEST / OWNERSHIP AND GROUND',
                       'Offline HSV recolour of the green mask (not PlayerColorShift) - ash left, concrete right')
        for row, h in enumerate(HEIGHTS):
            r.note(ownership, f'{HEIGHTS[h]} BU', 20, 140+row*120, 15)
            for col, (color, rgb) in enumerate(r.COLORS.items()):
                cell, left, right = tmp/'cell.png', tmp/'left.png', tmp/'right.png'
                r.run('magick', '-size', '70x80', 'tile:'+str(tiles[0]), left)
                r.run('magick', '-size', '70x80', 'tile:'+str(tiles[1]), right)
                r.run('magick', left, right, '+append', cell)
                p = png(tmp, decoded[f'{h}/stand/1.png'], 'own.png', rgb)
                half(p, CANVAS)
                for x in (11, 81):
                    r.paste(cell, p, x, 16)
                r.paste(ownership, cell, 110+col*160, 80+row*120)
                if row == 0:
                    r.note(ownership, color, 115+col*160, 76, 12)

        # 3. Eight directions per height.
        directions = ART/'native-directions.png'
        r.label_canvas(directions, 620, 90+len(HEIGHTS)*80, 'INFANTRY SIZE TEST / EIGHT DIRECTIONS',
                       'Standing block-out at native size, 45-degree steps, red ownership')
        for row, h in enumerate(HEIGHTS):
            r.note(directions, f'{HEIGHTS[h]} BU', 20, 115+row*80, 14)
            for col in FACINGS:
                p = png(tmp, decoded[f'{h}/stand/{col}.png'], 'dir.png', r.COLORS['red'])
                half(p, CANVAS)
                r.paste(directions, p, 100+col*62, 75+row*80)

        # 4. Native run loops, all eight directions side by side on ash.
        gifs = []
        for h in HEIGHTS:
            stills = []
            for i in range(RUN_FRAMES):
                still = tmp/f'run-{h}-{i}.png'
                r.run('magick', '-size', f'{8*56}x56', 'tile:'+str(tiles[0]), still)
                for f in FACINGS:
                    p = png(tmp, decoded[f'{h}/run/{f}-{i}.png'], 'run.png', r.COLORS['red'])
                    half(p, CANVAS)
                    r.paste(still, p, 4+f*56, 4)
                stills.append(still)
            gif = ART/f'native-run-{h}.gif'
            r.run('magick', '-delay', '10', '-loop', '0', *stills, gif)
            gifs.append(gif)

        # 5. Widest death pose against candidate frame sizes.
        lying = ART/'lying-fit.png'
        r.label_canvas(lying, 640, 250, 'INFANTRY SIZE TEST / WIDEST DEATH POSE',
                       'Collapsed sideways at render size (2x native); dashed box = 64x64 frame, centred')
        for col, h in enumerate(HEIGHTS):
            p = png(tmp, decoded[f'{h}/lying.png'], 'lying.png', None)
            boxed = tmp/'box.png'
            left, top, right, bottom = metrics[h]['lying_bounds']
            cx, cy = (left+right)/2, (top+bottom)/2
            r.run('magick', p, '-fill', 'none', '-stroke', '#e8c84a', '-strokewidth', '1',
                  '-draw', f'stroke-dasharray 3 3 rectangle {cx-32},{cy-32} {cx+31},{cy+31}', boxed)
            r.paste(lying, boxed, 40+col*200, 85)
            m = metrics[h]
            r.note(lying, f'{HEIGHTS[h]} BU: needs {m["frame_needed_lying"]} px', 40+col*200, 205, 13)

    products = [comparison, ownership, directions, *gifs, lying]
    changed = compare(args.baseline)
    manifest = {'status': 'offline infantry size test (Phase 0); block-out only, not wired into the live mod',
                'source': str(SOURCE.relative_to(MOD)), 'source_sha256': receipt['sources'][SOURCE.name],
                'renderer_scripts': receipt['scripts'], 'blender': receipt['blender'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_infantry_sizing.py',
                                                                     'review_emplacement.py')},
                'render_canvas': CANVAS, 'ortho_scale': receipt['ortho_scale'],
                'camera_target_z': receipt['camera_target_z'], 'anchor_px_in_render': anchor,
                'px_per_bu_render': round(PX_PER_BU, 3), 'scale': .5,
                'heights': metrics, 'reference_inputs': reference_inputs, 'frames': frames,
                'ownership_mask_pixels': masks, 'saved_source_samples_reproduced': reproduced,
                'products': {p.name: r.sha(p) for p in products},
                'preexisting_files_changed': changed, 'runtime_changed': False,
                'in_game_verified': False, 'balance_values_defined': False}
    (ART/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps({'frames': len(frames), 'reproduced': len(reproduced), 'changed_preexisting': changed,
                      'heights': {h: {k: m[k] for k in ('stand_px_tall_native', 'frame_needed_upright',
                                                          'frame_needed_lying', 'fits_64')}
                                  for h, m in metrics.items()}}, indent=1))
    if changed:
        raise SystemExit('Pre-existing files changed: '+', '.join(changed))


if __name__ == '__main__':
    main()
