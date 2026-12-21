"""Validate, review and pack the 32-facing Mobile HQ (FC.MHQ) runtime frames (GitHub #21, step P).

Needs the renders from tools/mhq_runtime_render.py under art/mobile-hq-runtime/render/. Modes:
  review    validate, then write native-size boards and the icon preview
  pack      validate, then write sheets, icon, export-manifest.json and sequences/mobile-hq.yaml
  --validate-only (with pack)  decode the committed sheets and compare every cell, write nothing
--reproduction DIR additionally requires decoded-RGBA identity with a second, isolated render.

Accepted-art check: facings 0,4,...,28 of rest/move/idle must be decoded-RGBA identical to the
accepted 8-direction export in art/mobile-hq-animation (same Blender 5.3.1, no tolerance).
Owner decisions 2026-12-21: idle = 16-frame parked loop at 80 ms, move = 8 frames at 40 ms,
own wreck image fc-mhq-wreck. Sheet layout and engine facing order follow pack_expansion_vehicles.py.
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

import provenance
from review_emplacement import rgba, sha

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
ART = MOD/'art/mobile-hq-runtime'
RENDER = ART/'render'
ACCEPTED = MOD/'art/mobile-hq-animation'
SOURCE = MOD/'art/source/mobile-hq/mhq-animated.blend'
SIZE = 160
DIRECTIONS = [*range(16, 32), *range(16)]
LAYERS = {'rest': 1, 'move': 8, 'idle': 16, 'wreck': 1}
TICKS = {'move': 40, 'idle': 80}
SHEETS = {'idle': 'idle', 'move': 'move', 'wreck': 'wreck'}
ICON_FACING = 4
BACKGROUND = '#3b3631'


def run(*args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def metadata(path, count):
    raw = path.read_bytes(); offset = 8; fields = {}
    while offset < len(raw):
        size = struct.unpack('>I', raw[offset:offset+4])[0]
        if raw[offset+4:offset+8] == b'tEXt':
            key, value = raw[offset+8:offset+8+size].split(b'\0', 1)
            fields[key.decode()] = value.decode()
        offset += size+12
    if fields.get('FrameSize') != f'{SIZE},{SIZE}' or fields.get('FrameAmount') != str(count):
        raise ValueError('Missing engine PNG metadata: '+str(path))


def cells_match(sheet, expected, columns=8):
    """montage zeroes RGB under fully transparent pixels: alpha exact, RGB exact where alpha > 0."""
    whole = subprocess.check_output(['magick', str(sheet), '-depth', '8', 'RGBA:-'])
    width = columns*SIZE
    for i, want in enumerate(expected):
        x0, y0 = i % columns*SIZE, i//columns*SIZE
        got = b''.join(whole[((y0+y)*width+x0)*4:((y0+y)*width+x0+SIZE)*4] for y in range(SIZE))
        if len(got) != len(want) or got[3::4] != want[3::4] or any(
                got[p:p+3] != want[p:p+3] for p in range(0, len(want), 4) if want[p+3]):
            raise ValueError(f'Packed pixels changed: {sheet.name} cell {i}')


def frame_paths(base):
    return {layer: [base/'frames'/layer/f'{f:02d}'/f'{k:02d}.png' for f in range(32) for k in range(n)]
            for layer, n in LAYERS.items()}


def validate(reproduction=None):
    status = json.loads((RENDER/'render-status.json').read_text())
    receipt = json.loads((RENDER/'runtime-status.json').read_text())
    if status.get('running') or status.get('error') or status['done'] != status['total']:
        raise ValueError('Incomplete animation batch')
    if receipt['facings'] != list(range(32)) or sorted(receipt['layers']) != sorted(LAYERS):
        raise ValueError('Runtime receipt does not cover every layer and facing')
    if receipt['source_sha256'] != sha(SOURCE) or status['source_sha256'] != sha(SOURCE):
        raise ValueError('Source changed after rendering')
    if receipt['ticks_ms'] != TICKS:
        raise ValueError('Render receipt ticks differ from the accepted 40/80 ms')
    for name, digest in {**status['scripts'], **receipt['scripts']}.items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer dependency changed: '+name)
    paths = frame_paths(RENDER)
    pixels, hashes = {}, {}
    for layer, files in paths.items():
        if set(files) != set((RENDER/'frames'/layer).rglob('*.png')):
            raise ValueError('Incomplete or unexpected frames: '+layer)
        pixels[layer] = []
        for path in files:
            data, bounds = rgba(path, SIZE)
            pixels[layer].append(data)
            hashes[str(path.relative_to(RENDER))] = {'sha256': sha(path), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                                                     'bounds': bounds}
    rest = pixels['rest']
    if len(set(rest)) != 32:
        raise ValueError('Duplicate rest facings')
    if len(set(pixels['wreck'])) != 32 or any(a == b for a, b in zip(rest, pixels['wreck'])):
        raise ValueError('Wreck facings missing or identical to rest')
    for f in range(32):
        for layer in ('move', 'idle'):
            n = LAYERS[layer]
            cells = pixels[layer][f*n:(f+1)*n]
            if len(set(cells)) != n:
                raise ValueError(f'Frozen {layer}: {f}')
        if pixels['idle'][f*16] != rest[f]:
            raise ValueError(f'Idle loop does not start at rest: {f}')
    accepted = {}
    for layer in ('rest', 'move', 'idle'):
        n = LAYERS[layer]
        for f in range(0, 32, 4):
            for k in range(n):
                ref = rgba(ACCEPTED/'frames'/layer/f'{f:02d}'/f'{k:02d}.png', SIZE)[0]
                if pixels[layer][f*n+k] != ref:
                    raise ValueError(f'Runtime render departs from the accepted animation: {layer} {f} {k}')
        accepted[layer] = {'frames_compared': 8*n, 'decoded_rgba_identical': True}
    repro = None
    if reproduction:
        if not provenance.isolated(reproduction, MOD/'art'):
            raise ValueError('Reproduction must be outside the art directory')
        for layer, files in frame_paths(reproduction).items():
            for i, path in enumerate(files):
                if rgba(path, SIZE)[0] != pixels[layer][i]:
                    raise ValueError(f'Reproduction differs: {path.relative_to(reproduction)}')
        repro = {'directory': str(reproduction), 'frames': len(hashes), 'decoded_rgba_identical': True}
    return {'status': status, 'receipt': receipt, 'paths': paths, 'pixels': pixels, 'hashes': hashes,
            'accepted': accepted, 'reproduction': repro}


def icon(data, destination):
    run('magick', data['paths']['rest'][ICON_FACING], '-trim', '+repage', '-resize', '60x44', '-gravity', 'center',
        '-background', '#20272c', '-extent', '64x48', 'PNG32:'+str(destination))


def review(data):
    with tempfile.TemporaryDirectory(prefix='mhq-runtime-review-') as tmp:
        tmp = Path(tmp)

        def grid(layer, step, name):
            n = LAYERS[layer]
            tiles = []
            for f in range(32):
                out = tmp/f'{name}-{f:02d}.png'
                run('magick', data['paths'][layer][f*n+step], '-background', BACKGROUND, '-flatten', '-resize', '50%',
                    'PNG32:'+str(out))
                tiles.append(out)
            sheet = tmp/f'{name}.png'
            run('magick', 'montage', *tiles, '-tile', '8x4', '-geometry', '80x80+2+2', '-background', '#1c1a18',
                'PNG32:'+str(sheet))
            return sheet
        shutil.copy2(grid('rest', 0, 'rest'), ART/'native-directions-32.png')
        shutil.copy2(grid('wreck', 0, 'wreck'), ART/'native-wreck-32.png')
        for layer in ('move', 'idle'):
            frames = [grid(layer, k, f'{layer}-{k:02d}') for k in range(LAYERS[layer])]
            run('magick', '-delay', str(TICKS[layer]//10), '-loop', '0', *frames, str(ART/f'native-{layer}-32.gif'))
        icon(data, ART/'icon.png')
    print('review boards written to', ART.relative_to(MOD))


def pack(data, dotnet, validate_only):
    items = {sheet: (data['paths'][layer], data['pixels'][layer], LAYERS[layer]) for sheet, layer in SHEETS.items()}
    if validate_only:
        for name, (_, pixels, _) in items.items():
            metadata(ART/f'{name}.png', len(pixels))
            cells_match(ART/f'{name}.png', pixels)
        return
    env = dict(os.environ, ENGINE_DIR=str(ROOT))
    with tempfile.TemporaryDirectory(prefix='.pack-', dir=ART) as tmp:
        stage = Path(tmp)
        for name, (paths, pixels, _) in items.items():
            out = stage/f'{name}.png'
            run('magick', 'montage', *paths, '-background', 'none', '-tile', '8x', '-geometry', f'{SIZE}x{SIZE}+0+0',
                'PNG32:'+str(out))
            out.with_suffix('.yaml').write_text(f'FrameSize: {SIZE},{SIZE}\nFrameAmount: {len(paths)}\n')
            run(dotnet, ROOT/'bin/OpenRA.Utility.dll', 'pvphit', '--png-sheet-import', out, env=env, cwd=ROOT,
                stdout=subprocess.DEVNULL)
            metadata(out, len(paths))
            cells_match(out, pixels)
        icon(data, stage/'icon.png')
        for p in stage.iterdir():
            os.replace(p, ART/p.name)

    def seq(name, sheet, length, tick):
        order = [f*length+k for f in DIRECTIONS for k in range(length)]
        return [f'\t{name}:', f'\t\tFilename: pvphit|art/mobile-hq-runtime/{sheet}.png', '\t\tScale: 0.5',
                '\t\tOffset: 0,-7', '\t\tFacings: 32', '\t\tUseClassicFacings: false',
                '\t\tFrames: '+','.join(map(str, order)), f'\t\tLength: {length}', f'\t\tTick: {tick}']
    lines = ['# Generated by tools/pack_mhq.py; full-canvas uniform facings. Owner: idle 80 ms, move 40 ms.',
             'fc-mhq:', *seq('idle', 'idle', 16, TICKS['idle']), *seq('move', 'move', 8, TICKS['move']),
             '\ticon:', '\t\tFilename: pvphit|art/mobile-hq-runtime/icon.png',
             '', 'fc-mhq-wreck:', *seq('idle', 'wreck', 1, 40)]
    (MOD/'sequences/mobile-hq.yaml').write_text('\n'.join(lines)+'\n')
    manifest = {'unit': 'mhq', 'issue': 21, 'source': str(SOURCE.relative_to(MOD)), 'source_sha256': sha(SOURCE),
                'renderer': {k: v for k, v in data['receipt'].items() if k != 'outputs'},
                'animation_receipt': {k: v for k, v in data['status'].items() if k != 'outputs'},
                'packer_sha256': sha(Path(__file__)), 'frames': data['hashes'],
                'sheets': {p.name: sha(p) for p in sorted(ART.glob('*.png')) if p.stem in items or p.name == 'icon.png'},
                'accepted_art_check': data['accepted'], 'reproduction': data['reproduction'],
                'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'ortho_scale': 6.125,
                             'facings': 32, 'engine_source_facings': DIRECTIONS, 'ordering': 'facing-major',
                             'ticks_ms': TICKS, 'icon_source_facing': ICON_FACING,
                             'sequences': {'fc-mhq': {'idle': 16, 'move': 8, 'icon': 1}, 'fc-mhq-wreck': {'idle': 1}}}}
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
        print('Validated committed sheets cell by cell.' if a.validate_only else 'packed sheets and sequences/mobile-hq.yaml')


if __name__ == '__main__':
    main()
