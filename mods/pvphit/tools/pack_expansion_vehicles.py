"""Validate, review and pack 32-facing Cinder/Lance runtime frames.

Needs the gitignored renders from expansion_runtime_render.py under
art/directorate-expansion-runtime/<unit>/render/. Modes:
  review    validate, then write native-size boards and the icon preview for owner review
  pack      validate, then write sheets, export-manifest.json and sequences/expansion-vehicles.yaml
  --validate-only (with pack)  decode the committed sheets and compare every cell, write nothing
--reproduction DIR (per unit: DIR/<unit>) additionally requires decoded-RGBA identity with a
second, isolated render.

Accepted-art check: source facings 0,4,...,28 are compared with the accepted 8-direction export in
art/directorate-expansion-animation/<unit>/frames. The accepted export was rendered with Blender
5.2.2; only 5.3.0 is installed, and the owner accepted (2026-12-03) a measured tolerance instead
of exact identity: at most MAX_ALPHA_PIXELS differing alpha pixels per layer and RGB within
MAX_RGB levels. Full difference statistics are recorded in the manifest. Re-rendering with the
same Blender must still be decoded-RGBA identical (--reproduction).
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
RUNTIME = MOD/'art/directorate-expansion-runtime'
ACCEPTED = MOD/'art/directorate-expansion-animation'
SIZE = 128
DIRECTIONS = [*range(16, 32), *range(16)]
# layer: (frames per facing, accepted layer in the 8-direction export or None)
LAYERS = {
    'cinder': {'rest': (1, 'rest'), 'move': (8, 'move'), 'fire': (12, 'fire'), 'wreck': (1, None)},
    'lance': {'rest': (1, 'rest'), 'move': (8, 'move'), 'charge': (8, 'charge'), 'fire': (12, 'fire'),
              'wreck': (1, None)},
}
IMPACT = 8  # Lance only, one facing
ICON_FACING = 4  # The K-6 icon recipe (pack_refined_assets.py) uses source facing 4.
MAX_ALPHA_PIXELS = 1  # per layer, over all eight reviewed directions
MAX_RGB = 9  # 8-bit levels
BACKGROUND = '#3b3631'  # muted ash for review boards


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
    for i, want in enumerate(expected):
        got = subprocess.check_output(['magick', str(sheet), '-crop', f'{SIZE}x{SIZE}+{i % columns*SIZE}+{i//columns*SIZE}',
                                       '+repage', '-depth', '8', 'RGBA:-'])
        if len(got) != len(want) or got[3::4] != want[3::4] or any(
                got[p:p+3] != want[p:p+3] for p in range(0, len(want), 4) if want[p+3]):
            raise ValueError(f'Packed pixels changed: {sheet.name} cell {i}')


def frame_paths(unit, base):
    out = {}
    for layer, (length, _) in LAYERS[unit].items():
        out[layer] = [base/'frames'/layer/f'{f:02d}'/f'{k:02d}.png' for f in range(32) for k in range(length)]
    if unit == 'lance':
        out['impact'] = [base/'frames/impact'/f'{k:02d}.png' for k in range(IMPACT)]
    return out


def validate(unit, reproduction=None):
    base = RUNTIME/unit/'render'
    status = json.loads((base/'render-status.json').read_text())
    receipt = json.loads((base/'runtime-status.json').read_text())
    if status.get('running') or status.get('error') or status['done'] != status['total']:
        raise ValueError('Incomplete animation batch: '+unit)
    if receipt['facings'] != list(range(32)) or sorted(receipt['layers']) != sorted(LAYERS[unit]):
        raise ValueError('Runtime receipt does not cover every layer and facing: '+unit)
    source = MOD/f'art/source/directorate-expansion/{unit}-animated.blend'
    if receipt['source_sha256'] != sha(source) or status['source_sha256'] != sha(source):
        raise ValueError('Source changed after rendering: '+unit)
    for name, digest in {**status['scripts'], **receipt['scripts']}.items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer dependency changed: '+name)
    paths = frame_paths(unit, base)
    pixels, hashes = {}, {}
    for layer, files in paths.items():
        found = set((base/'frames'/layer).rglob('*.png'))
        if set(files) != found:
            raise ValueError(f'Incomplete or unexpected frames: {unit}/{layer}')
        pixels[layer] = []
        for path in files:
            data, bounds = rgba(path, SIZE)
            pixels[layer].append(data)
            hashes[str(path.relative_to(base))] = {'sha256': sha(path), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                                                   'bounds': bounds}
    layers = LAYERS[unit]
    rest = pixels['rest']
    seams = []
    if len(set(rest)) != 32:
        raise ValueError('Duplicate rest facings: '+unit)
    if len(set(pixels['wreck'])) != 32 or any(a == b for a, b in zip(rest, pixels['wreck'])):
        raise ValueError('Wreck facings missing or identical to rest: '+unit)
    for f in range(32):
        n = layers['move'][0]
        if len(set(pixels['move'][f*n:(f+1)*n])) != n:
            raise ValueError(f'Frozen movement: {unit}/{f}')
        n = layers['fire'][0]
        fire = pixels['fire'][f*n:(f+1)*n]
        if len(set(fire)) < 3:
            raise ValueError(f'Frozen firing: {unit}/{f}')
        if unit == 'cinder' and (fire[0] != rest[f] or fire[-1] != rest[f]):
            raise ValueError(f'Fire endpoints differ from rest: {unit}/{f}')
        if unit == 'lance':
            # Accepted Lance art: the casemate returns to its rest silhouette while the coils still
            # cool, so only the alpha (shape) must close; the colour seam is measured and recorded.
            if fire[-1][3::4] != rest[f][3::4]:
                raise ValueError(f'Lance fire does not return to the rest silhouette: {f}')
            seam = sum(1 for i, (a, b) in enumerate(zip(fire[-1], rest[f])) if i % 4 != 3 and a != b)
            worst = max((abs(a-b) for i, (a, b) in enumerate(zip(fire[-1], rest[f])) if i % 4 != 3), default=0)
            seams.append({'facing': f, 'rgb_channels_differing': seam, 'max_rgb_difference': worst})
        if unit == 'lance' and len(set(pixels['charge'][f*8:(f+1)*8])) < 2:
            raise ValueError(f'Frozen charge: {f}')
    # Accepted-art closeness at the eight reviewed directions (owner-approved tolerance,
    # 2026-12-03: Blender 5.3.0 runtime render versus the 5.2.2 accepted export).
    accepted = {}
    checks = [(layer, old, length, [(f, k) for f in range(0, 32, 4) for k in range(length)])
              for layer, (length, old) in layers.items() if old is not None]
    if unit == 'lance':
        checks.append(('impact', 'impact', 1, [(None, k) for k in range(IMPACT)]))
    for layer, old, length, cells in checks:
        stats = {'frames': 0, 'alpha_pixels_differing': 0, 'rgb_channels_differing': 0, 'max_rgb_difference': 0,
                 'rgb_difference_histogram': {}}
        for f, k in cells:
            if f is None:
                new, ref = pixels[layer][k], rgba(ACCEPTED/unit/'frames'/old/f'{k:02d}.png', SIZE)[0]
            else:
                new, ref = pixels[layer][f*length+k], rgba(ACCEPTED/unit/'frames'/old/f'{f:02d}'/f'{k:02d}.png', SIZE)[0]
            stats['frames'] += 1
            stats['alpha_pixels_differing'] += sum(1 for a, b in zip(new[3::4], ref[3::4]) if a != b)
            for i, (a, b) in enumerate(zip(new, ref)):
                if i % 4 != 3 and a != b:
                    d = abs(a-b)
                    stats['rgb_channels_differing'] += 1
                    stats['max_rgb_difference'] = max(stats['max_rgb_difference'], d)
                    stats['rgb_difference_histogram'][d] = stats['rgb_difference_histogram'].get(d, 0)+1
        if stats['alpha_pixels_differing'] > MAX_ALPHA_PIXELS or stats['max_rgb_difference'] > MAX_RGB:
            raise ValueError(f'Runtime render departs from accepted art beyond tolerance: {unit}/{layer}: {stats}')
        stats['rgb_difference_histogram'] = {str(d): n for d, n in sorted(stats['rgb_difference_histogram'].items())}
        accepted[layer] = stats
    repro = None
    if reproduction:
        other = reproduction/unit
        if not provenance.isolated(other, MOD/'art'):
            raise ValueError('Reproduction must be outside the art directory')
        for layer, files in frame_paths(unit, other).items():
            for i, path in enumerate(files):
                if rgba(path, SIZE)[0] != pixels[layer][i]:
                    raise ValueError(f'Reproduction differs: {unit}/{path.relative_to(other)}')
        repro = {'directory': str(other), 'frames': len(hashes), 'decoded_rgba_identical': True}
    return {'status': status, 'receipt': receipt, 'paths': paths, 'pixels': pixels, 'hashes': hashes,
            'accepted': accepted, 'reproduction': repro, 'source': source,
            'fire_to_rest_colour_seam': seams or None}


def icon(unit, data, destination):
    run('magick', data['paths']['rest'][ICON_FACING], '-trim', '+repage', '-resize', '60x44', '-gravity', 'center',
        '-background', '#20272c', '-extent', '64x48', 'PNG32:'+str(destination))


def native(path, directory, name):
    out = directory/name
    run('magick', path, '-background', BACKGROUND, '-flatten', '-resize', '50%', 'PNG32:'+str(out))
    return out


def review(unit, data):
    out = RUNTIME/unit
    with tempfile.TemporaryDirectory(prefix='expansion-review-') as tmp:
        tmp = Path(tmp)
        def grid(layer, step, name):
            length = LAYERS[unit][layer][0]
            tiles = [native(data['paths'][layer][f*length+step], tmp, f'{name}-{f:02d}.png') for f in range(32)]
            sheet = tmp/f'{name}.png'
            run('magick', 'montage', *tiles, '-tile', '8x4', '-geometry', '64x64+2+2', '-background', '#1c1a18',
                'PNG32:'+str(sheet))
            return sheet
        shutil.copy2(grid('rest', 0, 'rest'), out/'native-directions-32.png')
        shutil.copy2(grid('wreck', 0, 'wreck'), out/'native-wreck-32.png')
        for layer in [l for l in LAYERS[unit] if l not in ('rest', 'wreck')]:
            frames = [grid(layer, k, f'{layer}-{k:02d}') for k in range(LAYERS[unit][layer][0])]
            run('magick', '-delay', '4', '-loop', '0', *frames, str(out/f'native-{layer}-32.gif'))
        icon(unit, data, out/'icon.png')
    print(f'{unit}: review boards written to {out.relative_to(MOD)}')


def pack(unit, data, dotnet, lines, validate_only):
    art = RUNTIME/unit
    layers = dict(LAYERS[unit])
    sheets = {'idle': ('rest', 1), 'move': ('move', 8), 'wreck': ('wreck', 1)}
    if unit == 'cinder':
        sheets['fire'] = ('fire', 12)
    else:
        sheets['attack'] = (('charge', 'fire'), 20)

    def frames(spec, length):
        layer = spec
        if isinstance(layer, tuple):  # concatenate per facing: charge then fire
            a, b = layer
            na, nb = layers[a][0], layers[b][0]
            return [p for f in range(32) for p in data['paths'][a][f*na:(f+1)*na]+data['paths'][b][f*nb:(f+1)*nb]], \
                   [p for f in range(32) for p in data['pixels'][a][f*na:(f+1)*na]+data['pixels'][b][f*nb:(f+1)*nb]]
        return data['paths'][layer], data['pixels'][layer]
    items = {name: (*frames(spec, length), length) for name, (spec, length) in sheets.items()}
    if unit == 'lance':
        items['impact'] = (data['paths']['impact'], data['pixels']['impact'], IMPACT)
    if validate_only:
        for name, (_, pixels, _) in items.items():
            cells_match(art/f'{name}.png', pixels)
        return
    env = dict(os.environ, ENGINE_DIR=str(ROOT))
    with tempfile.TemporaryDirectory(prefix='.pack-', dir=art) as tmp:
        stage = Path(tmp)
        for name, (paths, pixels, length) in items.items():
            out = stage/f'{name}.png'
            run('magick', 'montage', *paths, '-background', 'none', '-tile', '8x', '-geometry', f'{SIZE}x{SIZE}+0+0',
                'PNG32:'+str(out))
            out.with_suffix('.yaml').write_text(f'FrameSize: {SIZE},{SIZE}\nFrameAmount: {len(paths)}\n')
            run(dotnet, ROOT/'bin/OpenRA.Utility.dll', 'pvphit', '--png-sheet-import', out, env=env, cwd=ROOT,
                stdout=subprocess.DEVNULL)
            metadata(out, len(paths))
            cells_match(out, pixels)
        icon(unit, data, stage/'icon.png')
        for p in stage.iterdir():
            os.replace(p, art/p.name)

    def seq(name, sheet, length, facings=32):
        order = [f*length+k for f in DIRECTIONS for k in range(length)] if facings == 32 else list(range(length))
        return [f'\t{name}:', f'\t\tFilename: pvphit|art/directorate-expansion-runtime/{unit}/{sheet}.png',
                '\t\tScale: 0.5', '\t\tOffset: 0,-7', f'\t\tFacings: {facings}', '\t\tUseClassicFacings: false',
                '\t\tFrames: '+','.join(map(str, order)), f'\t\tLength: {length}', '\t\tTick: 40']
    lines += ['', f'fc-{unit}:', *seq('idle', 'idle', 1), *seq('move', 'move', 8)]
    lines += seq('fire', 'fire', 12) if unit == 'cinder' else seq('attack', 'attack', 20)
    lines += ['\ticon:', f'\t\tFilename: pvphit|art/directorate-expansion-runtime/{unit}/icon.png']
    lines += ['', f'fc-{unit}-wreck:', *seq('idle', 'wreck', 1)]
    if unit == 'lance':
        lines += ['', 'fc-lance-impact:', *seq('idle', 'impact', IMPACT, facings=1)]
    manifest = {'unit': unit, 'source': str(data['source'].relative_to(MOD)), 'source_sha256': sha(data['source']),
                'renderer': {k: v for k, v in data['receipt'].items() if k != 'outputs'},
                'animation_receipt': {k: v for k, v in data['status'].items() if k != 'outputs'},
                'packer_sha256': sha(Path(__file__)), 'frames': data['hashes'],
                'sheets': {p.name: sha(p) for p in sorted(art.glob('*.png')) if p.stem in items or p.name == 'icon.png'},
                'accepted_art_check': data['accepted'], 'reproduction': data['reproduction'],
                'fire_to_rest_colour_seam': data['fire_to_rest_colour_seam'],
                'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'ortho_scale': 4.9,
                             'facings': 32, 'engine_source_facings': DIRECTIONS, 'ordering': 'facing-major',
                             'frame_ms': 40, 'tick_ms': 40, 'icon_source_facing': ICON_FACING,
                             'sequences': {n: {'source_layers': list(s) if isinstance(s, tuple) else [s], 'length': l}
                                           for n, (s, l) in sheets.items()}}}
    (art/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('review', 'pack'))
    p.add_argument('--units', nargs='+', choices=tuple(LAYERS), default=list(LAYERS))
    p.add_argument('--reproduction', type=Path)
    p.add_argument('--dotnet', default=str(MOD/'.work/dotnet/dotnet'))
    p.add_argument('--validate-only', action='store_true')
    a = p.parse_args()
    if a.mode == 'pack' and not a.validate_only and a.units != list(LAYERS):
        raise SystemExit('Pack both units together so the generated sequences file stays complete')
    lines = ['# Generated by tools/pack_expansion_vehicles.py; full-canvas uniform facings, 40 ms frames.']
    for unit in a.units:
        data = validate(unit, a.reproduction.resolve() if a.reproduction else None)
        print(f'{unit}: validated {len(data["hashes"])} frames; accepted-art check {json.dumps(data["accepted"])}',
              flush=True)
        if a.mode == 'review':
            review(unit, data)
        else:
            pack(unit, data, a.dotnet, lines, a.validate_only)
    if a.mode == 'pack' and not a.validate_only:
        (MOD/'sequences/expansion-vehicles.yaml').write_text('\n'.join(lines)+'\n')
    if a.validate_only:
        print('Validated committed sheets cell by cell.')


if __name__ == '__main__':
    main()
