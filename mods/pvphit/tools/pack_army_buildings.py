"""Validate and pack the accepted v2 army-expansion building animations into engine
PNG sheets and write sequences/army-buildings.yaml.

Inputs (owner-accepted v2 animation renders, read only):
  art/army-expansion-v2-animation/muster/frames/<layer>/00/<step>.png     (77 frames)
  art/army-expansion-v2-animation/liftdeck/frames/<layer>/00/<step>.png   (77 frames)
  art/army-expansion-v2-animation/flak/frames/<layer>/<facing>/<step>.png (397 frames)
Their receipts and the v2 provenance (v2-status.json sidecars for Muster/Lift Deck;
the Flak receipt lists the v2 scripts) are checked before anything is written.

Outputs: art/army-buildings-runtime/{muster,liftdeck,flak}/<sequence>.png (+ .yaml
sidecars), icon.png, export-manifest.json, and sequences/army-buildings.yaml.

- Muster Hall: idle, damaged-idle, make, and a door-only `build-top` overlay for
  WithProductionDoorOverlay (door opening steps 0-4 of the active cycle, with the
  interior flood). The overlay keeps only the pixels the door changes, minus any pixel
  the idle loop animates, so the body's idle loop stays visible beneath it.
- Lift Deck: idle (landing-light chase), damaged-idle, make, and the full-frame
  `active` rearm loop for WithResupplyAnimation (+ damaged-active).
- Flak Stack: the Gatewatch layout (idle, turret 32, recoil 32x4, make 5 and damaged
  variants); the final make frame is the exact idle + turret(facing 0) composite.
Every packed cell is decoded and compared with its source pixels. --validate-only
re-checks the committed sheets without writing.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile

import numpy as np

import provenance
from review_emplacement import rgba, sha

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
SRC = MOD / 'art/army-expansion-v2-animation'
SOURCES = MOD / 'art/source/army-expansion-v2'
OUT = MOD / 'art/army-buildings-runtime'
SEQUENCES = MOD / 'sequences/army-buildings.yaml'
DOOR_STEPS = 5
FLAK_LAYERS = {'idle': (1, 4), 'damaged-idle': (1, 4), 'turret': (32, 1), 'damaged-turret': (32, 1),
               'recoil': (32, 4), 'damaged-recoil': (32, 4), 'make': (1, 5)}
ENGINE_ORDER = [*range(16, 32), *range(16)]


def run(*args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def pixels(path):
    return np.frombuffer(rgba(path, 256)[0], dtype=np.uint8).reshape(256, 256, 4)


def metadata(path, count):
    raw = path.read_bytes()
    offset, fields = 8, {}
    while offset < len(raw):
        size = struct.unpack('>I', raw[offset:offset + 4])[0]
        if raw[offset + 4:offset + 8] == b'tEXt':
            key, value = raw[offset + 8:offset + 8 + size].split(b'\0', 1)
            fields[key.decode()] = value.decode()
        offset += size + 12
    if fields.get('FrameSize') != '256,256' or fields.get('FrameAmount') != str(count):
        raise ValueError('Missing engine PNG metadata: ' + str(path))


def cells_match(sheet, expected, columns):
    """Alpha must match exactly; RGB wherever alpha is non-zero (montage zeroes hidden RGB)."""
    for i, want in enumerate(expected):
        got = subprocess.check_output(['magick', str(sheet), '-crop', f'256x256+{i % columns * 256}+{i // columns * 256}',
                                       '+repage', '-depth', '8', 'RGBA:-'])
        got = np.frombuffer(got, dtype=np.uint8).reshape(256, 256, 4)
        if not np.array_equal(got[..., 3], want[..., 3]):
            raise ValueError(f'Packed alpha changed: {sheet.name} cell {i}')
        visible = want[..., 3] > 0
        if not np.array_equal(got[visible][:, :3], want[visible][:, :3]):
            raise ValueError(f'Packed colour changed: {sheet.name} cell {i}')


def check_keyframed(name):
    art = SRC / name
    receipt = json.loads((art / 'render-status.json').read_text())
    if receipt['running'] or receipt['error'] or receipt['done'] != receipt['total'] or receipt['total'] != 77:
        raise ValueError('Incomplete render batch: ' + name)
    if receipt['source_sha256'] != sha(SOURCES / f'{name}-animated.blend'):
        raise ValueError('Animated source changed after rendering: ' + name)
    side = json.loads((art / 'v2-status.json').read_text())
    if side['render_status_sha256'] != sha(art / 'render-status.json'):
        raise ValueError('Receipt changed after the v2 sidecar: ' + name)
    for script, digest in list(receipt['scripts'].items()) + list(side['v2_scripts'].items()):
        if not provenance.accepted(script, digest):
            raise ValueError(f'Renderer dependency changed ({name}): {script}')
    return receipt, side


def check_flak():
    art = SRC / 'flak'
    receipt = json.loads((art / 'sprites-status.json').read_text())
    if receipt.get('running') or receipt.get('error') or receipt['done'] != receipt['total'] or receipt['total'] != 397:
        raise ValueError('Incomplete Flak animation batch')
    if receipt['source_sha256'] != sha(SOURCES / 'flak-animated.blend'):
        raise ValueError('Flak animated source changed after rendering')
    if not {'flak_v2.py', 'flak_v2_animation.py', 'army_gothic_parts.py', 'army_gothic_parts_b.py'} <= set(receipt['scripts']):
        raise ValueError('Flak receipt does not list the v2 scripts')
    for script, digest in receipt['scripts'].items():
        if not provenance.accepted(script, digest):
            raise ValueError('Flak renderer dependency changed: ' + script)
    return receipt


def keyframed_frames(name, layer):
    folder = SRC / name / 'frames' / layer / '00'
    return sorted(folder.glob('*.png'))


def door_overlay(active_paths, mechanics_paths, idle_paths, rest_path, threshold=12, margin=2):
    """Door-only overlay frames. The door region is the bounding box of rows/columns
    with at least 4 pixels that the door opening changes by more than `threshold`
    (mechanics vs rest; render noise stays below it), grown by `margin`. Pixels the
    idle loop animates are removed so the body's idle loop shows beneath. Colour comes
    from the active frames (door plus interior flood)."""
    rest = pixels(rest_path).astype(int)
    strong = np.zeros((256, 256), bool)
    for path in mechanics_paths[1:DOOR_STEPS]:
        strong |= np.abs(pixels(path).astype(int) - rest).max(axis=2) > threshold
    rows = np.where(strong.sum(axis=1) >= 4)[0]
    cols = np.where(strong.sum(axis=0) >= 4)[0]
    if not len(rows) or not len(cols):
        raise ValueError('No door motion found')
    box = np.zeros((256, 256), bool)
    box[max(0, rows.min() - margin):rows.max() + margin + 1, max(0, cols.min() - margin):cols.max() + margin + 1] = True
    idle = [pixels(p).astype(int) for p in idle_paths]
    animated = np.zeros((256, 256), bool)
    for frame in idle[1:]:
        animated |= np.abs(frame - idle[0]).max(axis=2) > threshold
    mask = box & ~animated
    frames = []
    for path in active_paths[:DOOR_STEPS]:
        frame = pixels(path).copy()
        frame[~mask] = 0
        frames.append(frame)
    return frames, mask


def write_sheet(stage, sequence, frames, dotnet, env):
    """frames: list of HxWx4 arrays. Writes <sequence>.png with engine metadata."""
    columns = min(8, len(frames))
    with tempfile.TemporaryDirectory(dir=stage) as cells:
        paths = []
        for i, frame in enumerate(frames):
            p = Path(cells) / f'{i:03d}.rgba'
            p.write_bytes(frame.tobytes())
            png = p.with_suffix('.png')
            run('magick', '-size', '256x256', '-depth', '8', 'RGBA:' + str(p), 'PNG32:' + str(png))
            paths.append(png)
        output = stage / (sequence + '.png')
        run('magick', 'montage', *paths, '-background', 'none', '-tile', f'{columns}x', '-geometry', '256x256+0+0',
            'PNG32:' + str(output))
    output.with_suffix('.yaml').write_text(f'FrameSize: 256,256\nFrameAmount: {len(frames)}\n')
    run(dotnet, ROOT / 'bin/OpenRA.Utility.dll', 'pvphit', '--png-sheet-import', output, env=env, cwd=ROOT)
    metadata(output, len(frames))
    cells_match(output, frames, columns)
    return output


def icon(stage, frame):
    src = stage / 'icon-source.png'
    with tempfile.TemporaryDirectory(dir=stage) as cells:
        raw = Path(cells) / 'icon.rgba'
        raw.write_bytes(frame.tobytes())
        run('magick', '-size', '256x256', '-depth', '8', 'RGBA:' + str(raw), 'PNG32:' + str(src))
    run('magick', src, '-trim', '+repage', '-resize', '60x44', '-gravity', 'center', '-background', '#20272c',
        '-extent', '64x48', 'PNG32:' + str(stage / 'icon.png'))
    src.unlink()


def sequence_lines(image, sequence, length, tick, facings=1, extra=()):
    lines = [f'\t{sequence}:', f'\t\tFilename: pvphit|art/army-buildings-runtime/{image}/{sequence}.png',
             '\t\tScale: 0.5', '\t\tOffset: 0,-14', f'\t\tLength: {length}', f'\t\tTick: {tick}']
    if facings > 1:
        order = [f * length + k for f in ENGINE_ORDER for k in range(length)]
        lines += ['\t\tFacings: 32', '\t\tUseClassicFacings: false', '\t\tFrames: ' + ','.join(map(str, order))]
    return lines + list(extra)


def plan():
    """Return {asset: [(sequence, frames, length, tick, facings)]} with numpy frames, plus notes."""
    out, notes = {}, {}
    # Muster Hall
    m = {layer: keyframed_frames('muster', layer) for layer in
         ('rest', 'idle', 'damaged-idle', 'make', 'active', 'active-mechanics', 'damaged-active')}
    door, mask = door_overlay(m['active'], m['active-mechanics'], m['idle'], m['rest'][0])
    damaged_door = []
    for path in m['damaged-active'][:DOOR_STEPS]:
        frame = pixels(path).copy()
        frame[~mask] = 0
        damaged_door.append(frame)
    if not mask.any() or len({f.tobytes() for f in door}) != DOOR_STEPS:
        raise ValueError('Muster door overlay is empty or frozen')
    notes['muster'] = {'door_mask_pixels': int(mask.sum()),
                       'door_mask_bounds': [int(v) for v in (*np.argwhere(mask).min(0), *np.argwhere(mask).max(0))]}
    out['muster'] = [('idle', [pixels(p) for p in m['idle']], 8, 80, 1),
                     ('damaged-idle', [pixels(p) for p in m['damaged-idle']], 8, 80, 1),
                     ('make', [pixels(p) for p in m['make']], 12, 160, 1),
                     ('build-top', door, DOOR_STEPS, 80, 1),
                     ('damaged-build-top', damaged_door, DOOR_STEPS, 80, 1)]
    # Lift Deck
    ld = {layer: keyframed_frames('liftdeck', layer) for layer in
          ('idle', 'damaged-idle', 'make', 'active', 'damaged-active')}
    out['liftdeck'] = [('idle', [pixels(p) for p in ld['idle']], 8, 80, 1),
                       ('damaged-idle', [pixels(p) for p in ld['damaged-idle']], 8, 80, 1),
                       ('make', [pixels(p) for p in ld['make']], 12, 160, 1),
                       ('active', [pixels(p) for p in ld['active']], 16, 80, 1),
                       ('damaged-active', [pixels(p) for p in ld['damaged-active']], 16, 80, 1)]
    # Flak Stack (Gatewatch layout)
    flak = {}
    for layer, (facings, length) in FLAK_LAYERS.items():
        paths = [SRC / 'flak/frames' / layer / f'{f:02d}' / f'{k:02d}.png' for f in range(facings) for k in range(length)]
        missing = [p for p in paths if not p.is_file()]
        if missing:
            raise ValueError(f'Missing Flak frames ({layer}): {missing[:3]}')
        flak[layer] = [pixels(p) for p in paths]
    for prefix in ('', 'damaged-'):
        if len({f.tobytes() for f in flak[prefix + 'turret']}) != 32:
            raise ValueError('Duplicate Flak turret facings')
        for f in range(32):
            loop = flak[prefix + 'recoil'][f * 4:f * 4 + 4]
            if not np.array_equal(loop[0], flak[prefix + 'turret'][f]) or not np.array_equal(loop[-1], loop[0]):
                raise ValueError('Flak recoil endpoint mismatch')
    with tempfile.TemporaryDirectory(prefix='flak-endpoint-') as temporary:
        endpoint = Path(temporary) / 'endpoint.png'
        run('magick', SRC / 'flak/frames/idle/00/00.png', SRC / 'flak/frames/turret/00/00.png',
            '-compose', 'over', '-composite', 'PNG32:' + str(endpoint))
        flak['make'][-1] = pixels(endpoint)
    out['flak'] = [(layer, flak[layer], length, 400 if layer == 'make' else 80, facings)
                   for layer, (facings, length) in FLAK_LAYERS.items()]
    icons = {'muster': pixels(m['rest'][0]), 'liftdeck': pixels(ld['idle'][0]), 'flak': flak['make'][-1]}
    return out, icons, notes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dotnet', default=str(MOD / '.work/dotnet/dotnet'))
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    receipts = {'muster': check_keyframed('muster'), 'liftdeck': check_keyframed('liftdeck'), 'flak': check_flak()}
    sheets, icons, notes = plan()
    if args.validate_only:
        for asset, entries in sheets.items():
            for sequence, frames, *_ in entries:
                cells_match(OUT / asset / (sequence + '.png'), frames, min(8, len(frames)))
        print('Validated every packed cell of the three army-expansion buildings against the v2 renders.')
        return
    if OUT.exists() or SEQUENCES.exists():
        raise FileExistsError('Packed runtime art or sequences exist; they are not overwritten')
    env = dict(os.environ, ENGINE_DIR=str(ROOT))
    lines = ['# Generated by tools/pack_army_buildings.py from the owner-accepted v2 animations;',
             '# preserve full 256x256 canvases.']
    manifest = {'packer_sha256': sha(Path(__file__)), 'assets': {}}
    with tempfile.TemporaryDirectory(prefix='army-buildings-pack-', dir=MOD / '.work') as temporary:
        stage_root = Path(temporary)
        for asset, entries in sheets.items():
            stage = stage_root / asset
            stage.mkdir()
            image = 'fc-' + asset
            lines.append(f'{image}:')
            for sequence, frames, length, tick, facings in entries:
                write_sheet(stage, sequence, frames, args.dotnet, env)
                lines += sequence_lines(asset, sequence, length, tick, facings)
            icon(stage, icons[asset])
            lines += ['\ticon:', f'\t\tFilename: pvphit|art/army-buildings-runtime/{asset}/icon.png']
            if asset == 'flak':
                lines += ['\tmuzzle:', '\t\tFilename: pvphit|art/motion-effects/scout-muzzle.png',
                          '\t\tScale: 0.5', '\t\tOffset: 0,0', '\t\tLength: 6', '\t\tTick: 40']
            manifest['assets'][asset] = {
                'image': image, 'source_animation': str((SRC / asset).relative_to(MOD)),
                'animated_source': f'art/source/army-expansion-v2/{asset}-animated.blend',
                'sequences': {s: {'frames': len(f), 'length': l, 'tick_ms': t, 'facings': fc}
                              for s, f, l, t, fc in entries},
                'frame_rgba_sha256': {s: [hashlib.sha256(x.tobytes()).hexdigest() for x in f]
                                      for s, f, *_ in entries},
                **notes.get(asset, {})}
        OUT.mkdir(parents=True)
        for asset in sheets:
            (OUT / asset).mkdir()
            for path in (stage_root / asset).iterdir():
                if path.is_file():
                    shutil.copy2(path, OUT / asset / path.name)
            manifest['assets'][asset]['sheets'] = {p.name: sha(p) for p in sorted((OUT / asset).glob('*.png'))}
    manifest['renderer_receipts'] = {'muster': receipts['muster'][0]['scripts'], 'muster_v2': receipts['muster'][1]['v2_scripts'],
                                     'liftdeck': receipts['liftdeck'][0]['scripts'],
                                     'liftdeck_v2': receipts['liftdeck'][1]['v2_scripts'],
                                     'flak': receipts['flak']['scripts']}
    manifest['contract'] = {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'ortho_scale': 9.8,
                            'flak_engine_source_facings': ENGINE_ORDER, 'flak_make_endpoint': 'idle 0 + turret source facing 0',
                            'muster_door_overlay': f'active steps 0-{DOOR_STEPS - 1}, door-changed pixels minus idle-animated pixels'}
    (OUT / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    SEQUENCES.write_text('\n'.join(lines) + '\n')
    print(json.dumps({a: {s: len(f) for s, f, *_ in e} for a, e in sheets.items()} | {'notes': notes}))


if __name__ == '__main__':
    main()
