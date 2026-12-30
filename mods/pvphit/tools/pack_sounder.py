"""Pack the A-accepted Sounding Tower frames (GitHub #29, step P) into engine sheets and sequences.

  python3 tools/pack_sounder.py pack [--validate-only]

Input (owner-accepted 2026-12-29, read only): art/sounding-tower-animation/frames/<layer>/00/<step>.png,
256 px: idle 8, head 68, waves 41 (each also damaged-), make 14. Every frame must match the sha256 in its
A manifest, the animated source must be the accepted one, and every renderer script must be accepted by
the provenance ledger.

Outputs:
  art/sounding-tower-runtime/<layer>.png     256 px cells, 8 columns; waves cell 0 is empty on purpose
  art/sounding-tower-runtime/icon.png        64x48 close-up of head and crown (owner decision, P)
  art/sounding-tower-runtime/export-manifest.json, native-icon.png, native-sheets.png
  sequences/sounding-tower.yaml              fc-sounder
  mod.yaml                                   one Sequences entry after sequences/slag-silo.yaml
head and waves are played through Frames:, copied from head_order / waves_order of the A manifest
(100 steps of 80 ms each); both must be paused together to stay in step.

Unchanged imports: pack_army_buildings (pixels, write_sheet, metadata, cells_match),
review_kiln_weapon_fx mask_pixels, review_emplacement sha, provenance.
--validate-only re-checks the written sheets cell by cell, plays them back in the order written in the
sequence file against the accepted frames, and re-checks icon, sequence text and mod.yaml without writing.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import os
import subprocess
import tempfile

import numpy as np

import pack_army_buildings as pb
import provenance
import review_kiln_weapon_fx as kfx
from review_emplacement import sha

MOD = Path(__file__).resolve().parents[1]
ANIMATION = MOD / 'art/sounding-tower-animation'
SOURCE = MOD / 'art/source/sounding-tower/sounder-animated.blend'
ART = MOD / 'art/sounding-tower-runtime'
SEQUENCES = MOD / 'sequences/sounding-tower.yaml'
MOD_YAML = MOD / 'mod.yaml'
SEQ_ENTRY = '\tpvphit|sequences/sounding-tower.yaml'
SEQ_AFTER = '\tpvphit|sequences/slag-silo.yaml'
LAYERS = {'idle': 8, 'damaged-idle': 8, 'head': 68, 'damaged-head': 68, 'waves': 41, 'damaged-waves': 41, 'make': 14}
TICK_MS = {'idle': 100, 'damaged-idle': 100, 'head': 80, 'damaged-head': 80, 'waves': 80, 'damaged-waves': 80, 'make': 100}
STEPS = 100
ICON_CROP = (116, 85, 70, 46)           # width, height, x, y in the 256 px frame


def is_waves(layer):
    return layer.endswith('waves')


def order_of(contract, layer):
    """Playing order of a layer as sheet cells."""
    kind = layer.replace('damaged-', '')
    return contract[kind + '_order'] if kind in ('head', 'waves') else list(range(LAYERS[layer]))


def load(layer, k, path):
    if not (is_waves(layer) and k == 0):
        return pb.pixels(path)
    data = np.frombuffer(decoded(path), dtype=np.uint8)
    if data.size != 256 * 256 * 4 or data.reshape(256, 256, 4)[..., 3].any():
        raise ValueError(f'{layer} cell 0 must be an empty 256 px picture')
    return data.reshape(256, 256, 4)


def decoded(path):
    return subprocess.check_output(['magick', str(path), '-depth', '8', 'RGBA:-'])


def validate():
    manifest = json.loads((ANIMATION / 'export-manifest.json').read_text())
    status = json.loads((ANIMATION / 'sprites-status.json').read_text())
    if status['running'] or status['error'] or status['done'] != status['total']:
        raise ValueError('Incomplete animation render')
    if not manifest['source_sha256'] == status['source_sha256'] == sha(SOURCE):
        raise ValueError('Source differs from the A-accepted animation')
    for name, digest in manifest['renderer_scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer changed since acceptance: ' + name)
    c = manifest['contract']
    if (c['layers'], c['tick_ms'], c['scale'], c['offset'], c['frame_size']) != (LAYERS, TICK_MS, .5, [0, -14], [256, 256]):
        raise ValueError('Contract differs from the accepted animation')
    rests = set(c['head_rest_pictures'].values())
    if len(c['head_order']) != STEPS or len(c['waves_order']) != STEPS:
        raise ValueError('Head and waves must both have 100 steps')
    for layer in ('head', 'waves'):
        if set(order_of(c, layer)) != set(range(LAYERS[layer])):
            raise ValueError('Playing order does not use every picture: ' + layer)
    if any(w and h not in rests and h % 17 < 14 for w, h in zip(c['waves_order'], c['head_order'])):
        raise ValueError('Rings while the head turns')
    hashes = {f'frames/{layer}/00/{k:02d}.png': manifest['frames'][f'frames/{layer}/00/{k:02d}.png']['sha256']
              for layer, n in LAYERS.items() for k in range(n)}
    if set(manifest['frames']) != set(hashes):
        raise ValueError('Manifest frame set differs')
    for rel, digest in hashes.items():
        if sha(ANIMATION / rel) != digest:
            raise ValueError('Frame differs from the A-accepted animation: ' + rel)
    with ThreadPoolExecutor(8) as pool:
        frames = {layer: list(pool.map(lambda k: load(layer, k, ANIMATION / f'frames/{layer}/00/{k:02d}.png'), range(n)))
                  for layer, n in LAYERS.items()}
    return manifest, frames, hashes


def sequence_text(contract):
    lines = ['# Generated by tools/pack_sounder.py (GitHub #29 step P). Owner-accepted art 2026-12-29.',
             '# head / waves: two WithIdleOverlay layers over the tower, 100 steps of 80 ms each. Give both the same',
             '# PauseOnCondition so the sound rings stay in step with the head. waves cell 0 is empty.', '', 'fc-sounder:']
    for layer, n in LAYERS.items():
        order = order_of(contract, layer)
        lines += [f'\t{layer}:', f'\t\tFilename: pvphit|art/sounding-tower-runtime/{layer}.png', '\t\tScale: 0.5',
                  '\t\tOffset: 0,-14']
        if order != list(range(n)):
            lines.append('\t\tFrames: ' + ','.join(map(str, order)))
        lines += [f'\t\tLength: {len(order)}', f'\t\tTick: {TICK_MS[layer]}']
        if is_waves(layer):
            lines.append('\t\tZOffset: 1')
    return '\n'.join(lines + ['\ticon:', '\t\tFilename: pvphit|art/sounding-tower-runtime/icon.png']) + '\n'


def register():
    lines = MOD_YAML.read_text().split('\n')
    if SEQ_ENTRY in lines:
        return 'already registered'
    if lines.count(SEQ_AFTER) != 1:
        raise ValueError('Cannot find the sequences/slag-silo.yaml entry in mod.yaml')
    lines.insert(lines.index(SEQ_AFTER) + 1, SEQ_ENTRY)
    MOD_YAML.write_text('\n'.join(lines))
    return 'registered'


def icon(path):
    w, h, x, y = ICON_CROP
    pb.run('magick', ANIMATION / 'frames/idle/00/00.png', ANIMATION / 'frames/head/00/00.png', '-composite',
           '-crop', f'{w}x{h}+{x}+{y}', '+repage', '-resize', '60x44', '-gravity', 'center', '-background', '#20272c',
           '-extent', '64x48', 'PNG32:' + str(path))


def written_sequences():
    """{sequence: {field: value}} read back from the sequence file."""
    result, name = {}, None
    for line in SEQUENCES.read_text().split('\n'):
        if line.startswith('\t\t'):
            key, value = line.strip().split(': ', 1)
            result[name][key] = value
        elif line.startswith('\t'):
            name = line.strip().rstrip(':')
            result[name] = {}
    return result


def check_playback(contract, frames):
    """Play every sheet in the order the sequence file says; compare each step with the accepted animation."""
    steps = {}
    for name, fields in written_sequences().items():
        if name == 'icon':
            continue
        sheet = np.frombuffer(decoded(ART / Path(fields['Filename'].split('|')[1]).name), dtype=np.uint8).reshape(-1, 2048, 4)
        length = int(fields['Length'])
        play = [int(v) for v in fields['Frames'].split(',')] if 'Frames' in fields else list(range(length))
        accepted = order_of(contract, name)
        if not length == len(play) == len(accepted) or int(fields['Tick']) != contract['tick_ms'][name]:
            raise ValueError('Length or tick differs: ' + name)
        for step, (cell, picture) in enumerate(zip(play, accepted)):
            y, x = cell // 8 * 256, cell % 8 * 256
            got, want = sheet[y:y+256, x:x+256], frames[name][picture]
            seen = want[..., 3] > 0
            if not np.array_equal(got[..., 3], want[..., 3]) or not np.array_equal(got[seen], want[seen]):
                raise ValueError(f'Playback differs from the accepted animation: {name} step {step}')
        steps[name] = length
    if set(steps) != set(LAYERS):
        raise ValueError('Sequence set differs')
    return steps


def check_written(contract, frames):
    def sheet(item):
        pb.metadata(ART / f'{item[0]}.png', len(item[1]))
        pb.cells_match(ART / f'{item[0]}.png', item[1], 8)
    with ThreadPoolExecutor(7) as pool:
        list(pool.map(sheet, frames.items()))
    steps = check_playback(contract, frames)
    with tempfile.TemporaryDirectory(prefix='sounder-check-') as tmp:
        icon(Path(tmp) / 'icon.png')
        if decoded(Path(tmp) / 'icon.png') != decoded(ART / 'icon.png') or len(decoded(ART / 'icon.png')) != 64 * 48 * 4:
            raise ValueError('icon.png is not the chosen 64x48 close-up')
    if SEQUENCES.read_text() != sequence_text(contract):
        raise ValueError('sequences/sounding-tower.yaml differs from the generated text')
    if MOD_YAML.read_text().split('\n').count(SEQ_ENTRY) != 1:
        raise ValueError('mod.yaml does not register sequences/sounding-tower.yaml exactly once')
    return steps


def masks(frames):
    mask = {layer: [kfx.mask_pixels(f.tobytes()) for f in cells] for layer, cells in frames.items()}
    for layer, counts in mask.items():
        if is_waves(layer) and any(counts):
            raise ValueError(f'Ownership colour in the rings: {layer} {counts}')
        if layer.endswith('idle') and not min(counts) or layer.endswith('head') and not max(counts):
            raise ValueError(f'Ownership colour missing: {layer} {counts}')
    return mask


def previews():
    pb.run('magick', ART / 'icon.png', '(', ART / 'icon.png', '-filter', 'point', '-resize', '400%', ')',
           '-background', '#252c2d', '-gravity', 'center', '+append', ART / 'native-icon.png')
    rows = []
    for layer in LAYERS:
        rows += ['(', ART / f'{layer}.png', '-resize', '50%', '-background', '#5a5348', '-flatten', ')']
    pb.run('magick', *rows, '-background', '#252c2d', '-splice', '0x6', '-append', ART / 'native-sheets.png')


def pack(manifest, frames, hashes, mask, dotnet):
    contract, env = manifest['contract'], dict(os.environ, ENGINE_DIR=str(pb.ROOT))
    ART.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.pack-sounder-', dir=ART) as tmp:
        stage = Path(tmp)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda item: pb.write_sheet(stage, *item, dotnet, env), frames.items()))
        icon(stage / 'icon.png')
        for p in stage.glob('*.png'):
            os.replace(p, ART / p.name)
    SEQUENCES.write_text(sequence_text(contract))
    registered = register()
    steps = check_written(contract, frames)
    previews()
    (ART / 'export-manifest.json').write_text(json.dumps({
        'asset': 'Sounding Tower runtime (FC.SOUNDER, fc-sounder)', 'issue': 29,
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': sha(SOURCE),
        'renderer_scripts': manifest['renderer_scripts'],
        'animation_manifest_sha256': sha(ANIMATION / 'export-manifest.json'),
        'packer_sha256': sha(Path(__file__)), 'frames': hashes,
        'sheets': {f'{n}.png': sha(ART / f'{n}.png') for n in (*LAYERS, 'icon')},
        'sequences_sha256': sha(SEQUENCES), 'mod_yaml': 'sequences/sounding-tower.yaml registered',
        'substitutions': {}, 'mask_pixels_per_cell': mask,
        'contract': {'scale': .5, 'offset': [0, -14], 'frame_px': 256, 'columns': 8, 'layers': LAYERS,
                     'tick_ms': TICK_MS, 'playback_steps': steps,
                     'icon': f'tower with head at rest, crop {ICON_CROP}, 60x44 on #20272c, 64x48'}}, indent=2) + '\n')
    return {'mod_yaml': registered, 'playback_steps': steps}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('pack',))
    p.add_argument('--dotnet', default=str(MOD / '.work/dotnet/dotnet'))
    p.add_argument('--validate-only', action='store_true')
    args = p.parse_args()
    manifest, frames, hashes = validate()
    mask = masks(frames)
    print(f'validated {len(hashes)} frames against the A-accepted manifest', flush=True)
    if args.validate_only:
        print(json.dumps(check_written(manifest['contract'], frames)))
        print('Validated written sheets, playback, icon, sequences and mod.yaml.')
    else:
        print(json.dumps(pack(manifest, frames, hashes, mask, args.dotnet)))


if __name__ == '__main__':
    main()
