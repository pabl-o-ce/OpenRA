"""Validate, review and pack the 32-facing Flue Battery Carrier (FC.FLUE) runtime art (GitHub #24, step P).

Needs the renders from tools/flue_runtime_render.py under art/flue-runtime/render/ and the A-accepted
airburst frames in art/flue-burst/animation. Modes:
  review    validate, then write native-size boards and the icon preview
  pack      validate, then write sheets, icon, export-manifest.json, sequences/flue.yaml and register
            that file in mod.yaml Sequences
  pack --validate-only  decode the committed sheets and compare every cell, check the generated
            sequences text and the mod.yaml entry; write nothing
--reproduction DIR additionally requires decoded-RGBA identity with a second, isolated render.

Accepted-art check (no tolerance): facings 0,4,...,28 of rest/body/turret/wreck are decoded-RGBA
identical to the A-accepted art/flue-animation frames. Runtime move is body-only (the engine draws the
turret as its own sprite) and has no accepted twin: its opaque pixels must lie inside the accepted full
move frame at the same facing/step and its 8 steps must differ. The airburst frames must match the
A-accepted manifest's sha256. Owner decisions (#24): move 8 x 40 ms, 1-frame idle, separate 32-facing
turret, own wreck, Flak Stack muzzle reused, fc-flue-burst 8 x 40 ms. Layout and engine facing order
follow tools/pack_mhq.py (8 columns, facing-major, 16..31,0..15).
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import tempfile

import provenance
from review_emplacement import rgba, sha, write_png

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
ART = MOD/'art/flue-runtime'
RENDER = ART/'render'
ACCEPTED = MOD/'art/flue-animation'
BURST = MOD/'art/flue-burst/animation'
SOURCE = MOD/'art/source/flue/flue-animated.blend'
SEQUENCES = MOD/'sequences/flue.yaml'
MOD_YAML = MOD/'mod.yaml'
SEQ_ENTRY = '\tpvphit|sequences/flue.yaml'
SEQ_AFTER = '\tpvphit|sequences/kiln-weapon-fx.yaml'
SIZE, BURST_SIZE = 128, 64
DIRECTIONS = [*range(16, 32), *range(16)]
# layer: (render pass, steps)
LAYERS = {'move': ('body', 8), 'body': ('body', 1), 'rest': ('full', 1), 'turret': ('full', 1), 'wreck': ('full', 1)}
SHEETS = {'idle': 'body', 'move': 'move', 'turret': 'turret', 'wreck': 'wreck'}
TICK_MS, BURST_FRAMES = 40, 8
ICON_FACING = 4
BACKGROUND = '#3b3631'
COLUMNS = 8


def run(*args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def metadata(path, size, count):
    raw = path.read_bytes(); offset = 8; fields = {}
    while offset < len(raw):
        n = struct.unpack('>I', raw[offset:offset+4])[0]
        if raw[offset+4:offset+8] == b'tEXt':
            key, value = raw[offset+8:offset+8+n].split(b'\0', 1)
            fields[key.decode()] = value.decode()
        offset += n+12
    if fields.get('FrameSize') != f'{size},{size}' or fields.get('FrameAmount') != str(count):
        raise ValueError('Missing engine PNG metadata: '+str(path))


def cells_match(sheet, size, expected):
    """montage zeroes RGB under fully transparent pixels: alpha exact, RGB exact where alpha > 0."""
    whole = subprocess.check_output(['magick', str(sheet), '-depth', '8', 'RGBA:-'])
    width = COLUMNS*size
    for i, want in enumerate(expected):
        x0, y0 = i % COLUMNS*size, i//COLUMNS*size
        got = b''.join(whole[((y0+y)*width+x0)*4:((y0+y)*width+x0+size)*4] for y in range(size))
        if len(got) != len(want) or got[3::4] != want[3::4] or any(
                got[p:p+3] != want[p:p+3] for p in range(0, len(want), 4) if want[p+3]):
            raise ValueError(f'Packed pixels changed: {sheet.name} cell {i}')


def frame_paths(base):
    return {layer: [base/stage/'frames'/layer/f'{f:02d}'/f'{k:02d}.png' for f in range(32) for k in range(n)]
            for layer, (stage, n) in LAYERS.items()}


def validate(reproduction=None):
    receipt = json.loads((RENDER/'runtime-status.json').read_text())
    accepted_manifest = json.loads((ACCEPTED/'export-manifest.json').read_text())
    statuses = {}
    for stage in ('body', 'full'):
        s = json.loads((RENDER/stage/'render-status.json').read_text())
        if s.get('running') or s.get('error') or s['done'] != s['total'] or s['total'] != receipt['totals'][stage]:
            raise ValueError('Incomplete render pass: '+stage)
        if s['source_sha256'] != sha(SOURCE) or list(s['facings']) != list(range(32)):
            raise ValueError('Render pass does not cover the accepted source at 32 facings: '+stage)
        statuses[stage] = s
    if receipt['source_sha256'] != sha(SOURCE) or accepted_manifest['source_sha256'] != sha(SOURCE):
        raise ValueError('Source differs from the A-accepted animation')
    if receipt['geometry'] != accepted_manifest['geometry_for_step_g']:
        raise ValueError('Measured geometry differs from the A-accepted manifest')
    for name, digest in {**statuses['body']['scripts'], **receipt['scripts']}.items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer dependency changed: '+name)
    paths = frame_paths(RENDER)
    pixels, hashes = {}, {}
    for layer, files in paths.items():
        stage = LAYERS[layer][0]
        if set(files) != set((RENDER/stage/'frames'/layer).rglob('*.png')):
            raise ValueError('Incomplete or unexpected frames: '+layer)
        pixels[layer] = []
        for path in files:
            data, bounds = rgba(path, SIZE)
            pixels[layer].append(data)
            hashes[str(path.relative_to(RENDER))] = {'sha256': sha(path), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                                                     'bounds': bounds}
    for layer in ('rest', 'body', 'turret', 'wreck'):
        if len(set(pixels[layer])) != 32:
            raise ValueError('Duplicate facings: '+layer)
    accepted = {}
    for layer in ('rest', 'body', 'turret', 'wreck'):
        for f in range(0, 32, 4):
            ref = rgba(ACCEPTED/'frames'/layer/f'{f:02d}'/'00.png', SIZE)[0]
            if pixels[layer][f] != ref:
                raise ValueError(f'Runtime render departs from the accepted animation: {layer} {f}')
        accepted[layer] = {'frames_compared': 8, 'decoded_rgba_identical': True}
    outside = 0
    for f in range(32):
        cells = pixels['move'][f*8:(f+1)*8]
        if len(set(cells)) != 8:
            raise ValueError(f'Frozen move: {f}')
        if f % 4 == 0:
            for k, cell in enumerate(cells):
                ref = rgba(ACCEPTED/'frames/move'/f'{f:02d}'/f'{k:02d}.png', SIZE)[0]
                outside += sum(1 for a, b in zip(cell[3::4], ref[3::4]) if a and not b)
    if outside:
        raise ValueError(f'Body-only move has {outside} opaque pixels outside the accepted move frames')
    accepted['move'] = {'frames_compared': 64, 'opaque_subset_of_accepted_full_move': True, 'distinct_steps': True}
    burst_manifest = json.loads((BURST/'export-manifest.json').read_text())
    burst_paths = [BURST/'frames/flue-burst'/f'{i:03d}.png' for i in range(BURST_FRAMES)]
    burst_pixels = []
    for p in burst_paths:
        rel = str(p.relative_to(BURST))
        if sha(p) != burst_manifest['frames'][rel]['sha256']:
            raise ValueError('Airburst frame differs from the A-accepted animation: '+rel)
        burst_pixels.append(rgba(p, BURST_SIZE)[0])
        hashes['flue-burst/'+rel] = {'sha256': sha(p)}
    repro = None
    if reproduction:
        if not provenance.isolated(reproduction, MOD/'art'):
            raise ValueError('Reproduction must be outside the art directory')
        for layer, files in frame_paths(reproduction).items():
            for i, path in enumerate(files):
                if rgba(path, SIZE)[0] != pixels[layer][i]:
                    raise ValueError(f'Reproduction differs: {path.relative_to(reproduction)}')
        repro = {'directory': str(reproduction), 'frames': sum(len(v) for v in pixels.values()),
                 'decoded_rgba_identical': True}
    return {'receipt': receipt, 'statuses': statuses, 'paths': paths, 'pixels': pixels, 'hashes': hashes,
            'accepted': accepted, 'reproduction': repro, 'burst_paths': burst_paths, 'burst_pixels': burst_pixels,
            'burst_manifest_sha256': sha(BURST/'export-manifest.json'),
            'accepted_manifest_sha256': sha(ACCEPTED/'export-manifest.json')}


def icon(data, destination):
    run('magick', data['paths']['rest'][ICON_FACING], '-trim', '+repage', '-resize', '60x44', '-gravity', 'center',
        '-background', '#20272c', '-extent', '64x48', 'PNG32:'+str(destination))


def over(dst, src, x, y, size=SIZE):
    """Alpha-composite RGBA bytes src (size^2) onto bytearray dst (size^2) at offset (x, y)."""
    for j in range(size):
        ty = y + j
        if not 0 <= ty < size:
            continue
        for i in range(size):
            tx = x + i
            if not 0 <= tx < size:
                continue
            s = (j*size + i)*4
            a = src[s+3]
            if not a:
                continue
            d = (ty*size + tx)*4
            if a == 255:
                dst[d:d+4] = src[s:s+4]
                continue
            da = dst[d+3]
            out = a + da*(255 - a)//255
            for c in range(3):
                dst[d+c] = (src[s+c]*a + dst[d+c]*da*(255 - a)//255)//max(out, 1)
            dst[d+3] = out


def engine_composite(data, body, f, k=0):
    """Body cell plus the turret drawn where the engine puts it (Turreted.Offset, 24 px per cell)."""
    forward = data['receipt']['geometry']['turreted_offset_wdist'][0]
    t = math.radians(f*11.25)
    # Turret forward at render facing f is (sin t, -cos t) in Blender x/y; screen down is -y.
    dx, dy = forward*math.sin(t)*48/1024, forward*math.cos(t)*48/1024
    out = bytearray(data['pixels'][body][f*LAYERS[body][1] + k])
    over(out, data['pixels']['turret'][f], round(dx), round(dy))
    return bytes(out)


def review(data):
    with tempfile.TemporaryDirectory(prefix='flue-runtime-review-') as tmp:
        tmp = Path(tmp)
        n = [0]

        def tile(path, size=SIZE):
            n[0] += 1
            out = tmp/f't{n[0]:05d}.png'
            run('magick', path, '-background', BACKGROUND, '-flatten', '-resize', '50%', 'PNG32:'+str(out))
            return out

        def grid(tiles, name, cell=80):
            sheet = tmp/f'{name}.png'
            run('magick', 'montage', *tiles, '-tile', '8x4', '-geometry', f'{cell}x{cell}+2+2', '-background', '#1c1a18',
                'PNG32:'+str(sheet))
            return sheet

        def raw(data_bytes):
            n[0] += 1
            out = tmp/f'r{n[0]:05d}.png'
            write_png(out, data_bytes, SIZE)
            return out
        shutil.copy2(grid([tile(raw(engine_composite(data, 'body', f))) for f in range(32)], 'directions'),
                     ART/'native-directions-32.png')
        shutil.copy2(grid([tile(data['paths']['turret'][f]) for f in range(32)], 'turret'), ART/'native-turret-32.png')
        shutil.copy2(grid([tile(data['paths']['wreck'][f]) for f in range(32)], 'wreck'), ART/'native-wreck-32.png')
        frames = [grid([tile(raw(engine_composite(data, 'move', f, k))) for f in range(32)], f'move-{k}') for k in range(8)]
        run('magick', '-delay', str(TICK_MS//10), '-loop', '0', *frames, str(ART/'native-move-32.gif'))
        bursts = [tile(p) for p in data['burst_paths']]
        run('magick', '-delay', str(TICK_MS//10), '-loop', '0', '-dispose', 'previous', *bursts, str(ART/'native-burst.gif'))
        icon(data, ART/'icon-preview.png')
    print('review boards written to', ART.relative_to(MOD))


def sequence_text():
    def seq(name, sheet, length, tick, offset='0,-7'):
        order = [f*length+k for f in DIRECTIONS for k in range(length)]
        return [f'\t{name}:', f'\t\tFilename: pvphit|art/flue-runtime/{sheet}.png', '\t\tScale: 0.5',
                f'\t\tOffset: {offset}', '\t\tFacings: 32', '\t\tUseClassicFacings: false',
                '\t\tFrames: '+','.join(map(str, order)), f'\t\tLength: {length}', f'\t\tTick: {tick}']
    lines = ['# Generated by tools/pack_flue.py (GitHub #24); full-canvas uniform facings. Owner: move 40 ms,',
             '# 1-frame idle, separate turret, Flak Stack muzzle reused, own wreck, fc-flue-burst 8 x 40 ms.',
             'fc-flue:', *seq('idle', 'idle', 1, TICK_MS), *seq('move', 'move', 8, TICK_MS),
             *seq('turret', 'turret', 1, TICK_MS),
             '\tmuzzle:', '\t\tFilename: pvphit|art/motion-effects/scout-muzzle.png', '\t\tScale: 0.5',
             '\t\tOffset: 0,0', '\t\tLength: 6', '\t\tTick: 40',
             '\ticon:', '\t\tFilename: pvphit|art/flue-runtime/icon.png',
             '', 'fc-flue-wreck:', *seq('idle', 'wreck', 1, TICK_MS),
             '', 'fc-flue-burst:', '\tidle:', '\t\tFilename: pvphit|art/flue-runtime/burst.png', '\t\tScale: 0.5',
             '\t\tOffset: 0,0', '\t\tFacings: 1', '\t\tUseClassicFacings: false',
             '\t\tFrames: '+','.join(map(str, range(BURST_FRAMES))), f'\t\tLength: {BURST_FRAMES}', f'\t\tTick: {TICK_MS}']
    return '\n'.join(lines)+'\n'


def register(validate_only):
    lines = MOD_YAML.read_text().split('\n')
    if SEQ_ENTRY in lines:
        return 'already registered'
    if validate_only:
        raise ValueError('mod.yaml does not register sequences/flue.yaml')
    if lines.count(SEQ_AFTER) != 1:
        raise ValueError('Cannot find the kiln-weapon-fx sequences entry in mod.yaml')
    lines.insert(lines.index(SEQ_AFTER)+1, SEQ_ENTRY)
    MOD_YAML.write_text('\n'.join(lines))
    return 'registered'


def pack(data, dotnet, validate_only):
    items = {sheet: (data['paths'][layer], data['pixels'][layer], SIZE) for sheet, layer in SHEETS.items()}
    items['burst'] = (data['burst_paths'], data['burst_pixels'], BURST_SIZE)
    if validate_only:
        for name, (_, pixels, size) in items.items():
            metadata(ART/f'{name}.png', size, len(pixels))
            cells_match(ART/f'{name}.png', size, pixels)
        if SEQUENCES.read_text() != sequence_text():
            raise ValueError('sequences/flue.yaml differs from the generated text')
        register(True)
        return
    env = dict(os.environ, ENGINE_DIR=str(ROOT))
    with tempfile.TemporaryDirectory(prefix='.pack-', dir=ART) as tmp:
        stage = Path(tmp)
        for name, (paths, pixels, size) in items.items():
            out = stage/f'{name}.png'
            run('magick', 'montage', *paths, '-background', 'none', '-tile', f'{COLUMNS}x',
                '-geometry', f'{size}x{size}+0+0', 'PNG32:'+str(out))
            out.with_suffix('.yaml').write_text(f'FrameSize: {size},{size}\nFrameAmount: {len(paths)}\n')
            run(dotnet, ROOT/'bin/OpenRA.Utility.dll', 'pvphit', '--png-sheet-import', out, env=env, cwd=ROOT,
                stdout=subprocess.DEVNULL)
            out.with_suffix('.yaml').unlink(missing_ok=True)
            metadata(out, size, len(paths))
            cells_match(out, size, pixels)
        icon(data, stage/'icon.png')
        for p in stage.iterdir():
            os.replace(p, ART/p.name)
    SEQUENCES.write_text(sequence_text())
    registered = register(False)
    manifest = {'unit': 'flue', 'issue': 24, 'source': str(SOURCE.relative_to(MOD)), 'source_sha256': sha(SOURCE),
                'renderer': {k: v for k, v in data['receipt'].items()},
                'render_passes': {k: {x: y for x, y in v.items() if x != 'outputs'} for k, v in data['statuses'].items()},
                'accepted_animation_manifest_sha256': data['accepted_manifest_sha256'],
                'accepted_burst_manifest_sha256': data['burst_manifest_sha256'],
                'packer_sha256': sha(Path(__file__)), 'frames': data['hashes'],
                'sheets': {f'{name}.png': sha(ART/f'{name}.png') for name in [*items, 'icon']},
                'sequences_sha256': sha(SEQUENCES), 'mod_yaml': registered,
                'accepted_art_check': data['accepted'], 'reproduction': data['reproduction'],
                'geometry_for_step_g': data['receipt']['geometry'],
                'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'ortho_scale': 4.9,
                             'facings': 32, 'engine_source_facings': DIRECTIONS, 'ordering': 'facing-major',
                             'columns': COLUMNS, 'move_tick_ms': TICK_MS, 'icon_source_facing': ICON_FACING,
                             'sequences': {'fc-flue': {'idle': 1, 'move': 8, 'turret': 1, 'muzzle': 6, 'icon': 1},
                                           'fc-flue-wreck': {'idle': 1},
                                           'fc-flue-burst': {'idle': BURST_FRAMES, 'frame_px': BURST_SIZE}}}}
    (ART/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('review', 'pack'))
    p.add_argument('--reproduction', type=Path)
    p.add_argument('--dotnet', default=str(MOD/'.work/dotnet/dotnet'))
    p.add_argument('--validate-only', action='store_true')
    a = p.parse_args()
    data = validate(a.reproduction.resolve() if a.reproduction else None)
    print(f'validated {len(data["hashes"])} frames; accepted-art check {json.dumps(data["accepted"])}', flush=True)
    if a.mode == 'review':
        review(data)
    else:
        pack(data, a.dotnet, a.validate_only)
        print('Validated committed sheets cell by cell.' if a.validate_only else
              'packed sheets, sequences/flue.yaml and mod.yaml entry')


if __name__ == '__main__':
    main()
