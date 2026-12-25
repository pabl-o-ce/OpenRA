"""Validate, review and pack the 32-facing Sagger Troop Carrier (FC.SAGGER) runtime art (GitHub #25, step P).

Needs the renders from tools/sagger_runtime_render.py under art/sagger-runtime/render/. Modes:
  review    validate, then write native-size boards and the icon preview
  pack      validate, then write sheets, icon, export-manifest.json, sequences/sagger.yaml and register
            that file in mod.yaml Sequences
  pack --validate-only  decode the committed sheets and compare every cell, check the icon, the generated
            sequences text and the mod.yaml entry; write nothing
--reproduction DIR additionally requires decoded-RGBA identity with a second, isolated render.

Accepted-art check (no tolerance): facings 0,4,...,28 of rest/body/ramp/turret/wreck are decoded-RGBA
identical to the A-accepted art/sagger-animation frames (ramp steps 0-3 are A's body steps 1-4). Runtime
move is body-only: its opaque pixels must lie inside the accepted full move frame and its 8 steps differ.
Owner decisions (#25): move 8 x 40 ms, ramp swings open 4 x 80 ms and snaps shut, 1-frame idle, separate
turret, own wreck, Scout muzzle reused, icon = facing 4 with the ramp closed.
tools/pack_flue.py is imported unchanged; metadata(), cells_match(), frame_paths(), icon(),
engine_composite() and register() are driven through its module globals (LAYERS, SEQ_ENTRY, SEQ_AFTER).
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import tempfile

import pack_flue as h
import provenance
from review_emplacement import recolor, rgba, sha, write_png, COLORS

MOD, ROOT, SIZE = h.MOD, h.ROOT, h.SIZE
ART = MOD/'art/sagger-runtime'
RENDER = ART/'render'
ACCEPTED = MOD/'art/sagger-animation'
SOURCE = MOD/'art/source/sagger/sagger-animated.blend'
SEQUENCES = MOD/'sequences/sagger.yaml'
# layer: (render pass, steps)
LAYERS = {'move': ('body', 8), 'body': ('body', 1), 'ramp': ('body', 4), 'rest': ('full', 1), 'turret': ('full', 1),
          'wreck': ('full', 1)}
SHEETS = {'idle': 'body', 'move': 'move', 'ramp': 'ramp', 'turret': 'turret', 'wreck': 'wreck'}
MOVE_MS, RAMP_MS = 40, 80
REAR_FACINGS = range(10, 23)          # the ramp faces the camera: every step must be visible
run = h.run

h.LAYERS = LAYERS
h.SEQ_ENTRY, h.SEQ_AFTER = '\tpvphit|sequences/sagger.yaml', '\tpvphit|sequences/crucible-spire.yaml'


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
    if not {'sagger_runtime_render.py', 'flue_runtime_render.py', 'sagger_animation.py'} <= set(receipt['scripts']):
        raise ValueError('Unexpected renderer dependency set')
    for name, digest in receipt['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer dependency changed: '+name)
    paths = h.frame_paths(RENDER)
    pixels, hashes = {}, {}
    for layer, files in paths.items():
        if set(files) != set((RENDER/LAYERS[layer][0]/'frames'/layer).rglob('*.png')):
            raise ValueError('Incomplete or unexpected frames: '+layer)
        pixels[layer] = []
        for path in files:
            data, bounds = rgba(path, SIZE)
            pixels[layer].append(data)
            hashes[str(path.relative_to(RENDER))] = {'sha256': sha(path), 'bounds': bounds,
                                                     'rgba_sha256': hashlib.sha256(data).hexdigest()}
    for layer in ('rest', 'body', 'turret', 'wreck'):
        if len(set(pixels[layer])) != 32:
            raise ValueError('Duplicate facings: '+layer)
    accepted = {}
    for layer, source, first in (('rest', 'rest', 0), ('body', 'body', 0), ('ramp', 'body', 1),
                                 ('turret', 'turret', 0), ('wreck', 'wreck', 0)):
        steps = LAYERS[layer][1]
        for f in range(0, 32, 4):
            for k in range(steps):
                want = accepted_manifest['frames'][f'frames/{source}/{f:02d}/{first + k:02d}.png']['rgba_sha256']
                if hashlib.sha256(pixels[layer][f*steps + k]).hexdigest() != want:
                    raise ValueError(f'Runtime render departs from the accepted animation: {layer} {f} {k}')
        accepted[layer] = {'frames_compared': 8*steps, 'decoded_rgba_identical': True}
    outside = 0
    for f in range(32):
        cells = pixels['move'][f*8:(f+1)*8]
        if len(set(cells)) != 8:
            raise ValueError(f'Frozen move: {f}')
        if f in REAR_FACINGS and len({pixels['body'][f], *pixels['ramp'][f*4:(f+1)*4]}) != 5:
            raise ValueError(f'Frozen ramp: {f}')
        if f % 4 == 0:
            for k, cell in enumerate(cells):
                ref = rgba(ACCEPTED/'frames/move'/f'{f:02d}'/f'{k:02d}.png', SIZE)[0]
                outside += sum(1 for a, b in zip(cell[3::4], ref[3::4]) if a and not b)
    if outside:
        raise ValueError(f'Body-only move has {outside} opaque pixels outside the accepted move frames')
    accepted['move'] = {'frames_compared': 64, 'opaque_subset_of_accepted_full_move': True, 'distinct_steps': True}
    repro = None
    if reproduction:
        if not provenance.isolated(reproduction, MOD/'art'):
            raise ValueError('Reproduction must be outside the art directory')
        for layer, files in h.frame_paths(reproduction).items():
            for i, path in enumerate(files):
                if rgba(path, SIZE)[0] != pixels[layer][i]:
                    raise ValueError(f'Reproduction differs: {path.relative_to(reproduction)}')
        repro = {'directory': str(reproduction.relative_to(MOD)), 'frames': sum(len(v) for v in pixels.values()),
                 'decoded_rgba_identical': True}
    return {'receipt': receipt, 'statuses': statuses, 'paths': paths, 'pixels': pixels, 'hashes': hashes,
            'accepted': accepted, 'reproduction': repro, 'accepted_manifest_sha256': sha(ACCEPTED/'export-manifest.json')}


def review(data):
    with tempfile.TemporaryDirectory(prefix='sagger-runtime-review-') as tmp:
        tmp = Path(tmp)
        n = [0]

        def tile(pixels, red=True):
            n[0] += 1
            out = tmp/f't{n[0]:05d}.png'
            write_png(out, recolor(pixels, COLORS['red'])[0] if red else pixels, SIZE)
            run('magick', out, '-background', h.BACKGROUND, '-flatten', '-resize', '50%', 'PNG32:'+str(out))
            return out

        def grid(tiles, out):
            run('magick', 'montage', *tiles, '-tile', '8x4', '-geometry', '80x80+2+2', '-background', '#1c1a18', 'PNG32:'+str(out))
            return out

        composite = lambda layer, k=0: [tile(h.engine_composite(data, layer, f, k)) for f in range(32)]
        closed = grid(composite('body'), ART/'native-directions-32.png')
        for layer in ('turret', 'wreck'):
            grid([tile(p, False) for p in data['pixels'][layer]], ART/f'native-{layer}-32.png')
        move = [grid(composite('move', k), tmp/f'move-{k}.png') for k in range(8)]
        run('magick', '-delay', str(MOVE_MS//10), '-loop', '0', *move, ART/'native-move-32.gif')
        ramp = [grid(composite('ramp', k), tmp/f'ramp-{k}.png') for k in range(4)]
        run('magick', '-loop', '0', '-delay', '100', closed, '-delay', str(RAMP_MS//10), *ramp[:3], '-delay', '150', ramp[3],
            ART/'native-ramp-32.gif')
        h.icon(data, ART/'icon-preview.png')
    print('review boards written to', ART.relative_to(MOD))


def sequence_text():
    def seq(name, sheet, steps, tick, only=None):
        picked = range(steps) if only is None else (only,)
        order = [f*steps+k for f in h.DIRECTIONS for k in picked]
        return [f'\t{name}:', f'\t\tFilename: pvphit|art/sagger-runtime/{sheet}.png', '\t\tScale: 0.5',
                '\t\tOffset: 0,-7', '\t\tFacings: 32', '\t\tUseClassicFacings: false',
                '\t\tFrames: '+','.join(map(str, order)), f'\t\tLength: {len(picked)}', f'\t\tTick: {tick}']
    lines = ['# Generated by tools/pack_sagger.py (GitHub #25); full-canvas uniform facings. Owner: move 40 ms, ramp',
             '# swings open 4 x 80 ms and snaps shut, 1-frame idle, separate turret, Scout muzzle reused, own wreck.',
             'fc-sagger:', *seq('idle', 'idle', 1, MOVE_MS), *seq('move', 'move', 8, MOVE_MS),
             *seq('ramp-opening', 'ramp', 4, RAMP_MS), *seq('ramp-open', 'ramp', 4, RAMP_MS, 3),
             *seq('turret', 'turret', 1, MOVE_MS),
             '\tmuzzle:', '\t\tFilename: pvphit|art/motion-effects/scout-muzzle.png', '\t\tScale: 0.5',
             '\t\tOffset: 0,0', '\t\tLength: 6', '\t\tTick: 40',
             '\ticon:', '\t\tFilename: pvphit|art/sagger-runtime/icon.png',
             '', 'fc-sagger-wreck:', *seq('idle', 'wreck', 1, MOVE_MS)]
    return '\n'.join(lines)+'\n'


def raw(path):
    return subprocess.check_output(['magick', str(path), '-depth', '8', 'RGBA:-'])


def pack(data, dotnet, validate_only):
    items = {sheet: (data['paths'][layer], data['pixels'][layer]) for sheet, layer in SHEETS.items()}
    if validate_only:
        for name, (_, pixels) in items.items():
            h.metadata(ART/f'{name}.png', SIZE, len(pixels))
            h.cells_match(ART/f'{name}.png', SIZE, pixels)
        with tempfile.TemporaryDirectory(prefix='sagger-icon-') as tmp:
            h.icon(data, Path(tmp)/'icon.png')
            if raw(Path(tmp)/'icon.png') != raw(ART/'icon.png'):
                raise ValueError('icon.png differs from the accepted frame')
        if SEQUENCES.read_text() != sequence_text():
            raise ValueError('sequences/sagger.yaml differs from the generated text')
        if h.SEQ_ENTRY not in h.MOD_YAML.read_text().split('\n'):
            raise ValueError('mod.yaml does not register sequences/sagger.yaml')
        return
    env = dict(os.environ, ENGINE_DIR=str(ROOT))
    with tempfile.TemporaryDirectory(prefix='.pack-', dir=ART) as tmp:
        stage = Path(tmp)
        for name, (paths, pixels) in items.items():
            out = stage/f'{name}.png'
            run('magick', 'montage', *paths, '-background', 'none', '-tile', f'{h.COLUMNS}x',
                '-geometry', f'{SIZE}x{SIZE}+0+0', 'PNG32:'+str(out))
            out.with_suffix('.yaml').write_text(f'FrameSize: {SIZE},{SIZE}\nFrameAmount: {len(paths)}\n')
            run(dotnet, ROOT/'bin/OpenRA.Utility.dll', 'pvphit', '--png-sheet-import', out, env=env, cwd=ROOT,
                stdout=subprocess.DEVNULL)
            out.with_suffix('.yaml').unlink(missing_ok=True)
            h.metadata(out, SIZE, len(paths))
            h.cells_match(out, SIZE, pixels)
        h.icon(data, stage/'icon.png')
        for p in stage.iterdir():
            os.replace(p, ART/p.name)
    SEQUENCES.write_text(sequence_text())
    registered = h.register(False)
    manifest = {'unit': 'sagger', 'issue': 25, 'source': str(SOURCE.relative_to(MOD)), 'source_sha256': sha(SOURCE),
                'renderer': data['receipt'],
                'render_passes': {k: {x: y for x, y in v.items() if x != 'outputs'} for k, v in data['statuses'].items()},
                'accepted_animation_manifest_sha256': data['accepted_manifest_sha256'],
                'packer_sha256': {n: sha(MOD/'tools'/n) for n in ('pack_sagger.py', 'pack_flue.py')},
                'frames': data['hashes'], 'sheets': {f'{name}.png': sha(ART/f'{name}.png') for name in [*items, 'icon']},
                'sequences_sha256': sha(SEQUENCES), 'mod_yaml': registered,
                'accepted_art_check': data['accepted'], 'reproduction': data['reproduction'],
                'geometry_for_step_g': data['receipt']['geometry'],
                'contract': {'frame_size': [SIZE, SIZE], 'scale': .5, 'offset': [0, -7], 'ortho_scale': 4.9,
                             'facings': 32, 'engine_source_facings': h.DIRECTIONS, 'ordering': 'facing-major',
                             'columns': h.COLUMNS, 'move_tick_ms': MOVE_MS, 'ramp_tick_ms': RAMP_MS,
                             'icon_source_facing': h.ICON_FACING,
                             'sequences': {'fc-sagger': {'idle': 1, 'move': 8, 'ramp-opening': 4, 'ramp-open': 1,
                                                         'turret': 1, 'muzzle': 6, 'icon': 1},
                                           'fc-sagger-wreck': {'idle': 1}}}}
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
              'packed sheets, sequences/sagger.yaml and mod.yaml entry')


if __name__ == '__main__':
    main()
