"""Pack the A-accepted Crucible Spire frames (GitHub #22, step P) into engine sheets and sequences.

  python3 tools/pack_spire.py pack [--validate-only]

Inputs (owner-accepted at gate A on 2026-12-24, read only):
  art/crucible-spire-animation/frames/<layer>/00/<step>.png   idle 8, damaged-idle 8, active 9,
                                                              damaged-active 9, make 5 (256 px)
  art/spire-fx/animation/frames/{spire-arc,spire-impact}/NNN.png   8 x 32 px, 6 x 64 px
Every frame must match the sha256 in its A manifest, both sources must be the accepted ones, and
every renderer script must be accepted by the provenance ledger.

Outputs:
  art/crucible-spire-runtime/{idle,damaged-idle,active,damaged-active,make}.png   256 px cells, 8 columns
  art/crucible-spire-runtime/icon.png        64x48 from idle frame 0 (owner decision, P)
  art/crucible-spire-runtime/{arc,impact}.png   effect sheets, 8 columns
  art/crucible-spire-runtime/export-manifest.json, native-icon.png, native-sheets.png
  sequences/crucible-spire.yaml              fc-spire, fc-spire-arc (bright/dim), fc-spire-impact
  mod.yaml                                   one Sequences entry after sequences/flue-death.yaml
Owner decision (P, 2026-12-24): make cell 4 is the exact idle frame 0 so construction ends without a
glow pop (the Flak Stack precedent); the A frames are not modified and the manifest records it.

Unchanged imports: pack_army_buildings (write_sheet, metadata, cells_match, icon, pixels) for the
tower; pack_kiln_weapon_fx (metadata, cells_match, COLUMNS) for the effects; review_kiln_weapon_fx
mask_pixels; review_emplacement rgba/sha; provenance. --validate-only re-checks the written sheets
cell by cell, the icon, the sequence text and the mod.yaml entry without writing.
"""
from pathlib import Path
import argparse
import json
import os
import subprocess
import tempfile

import numpy as np

import pack_army_buildings as pb
import pack_kiln_weapon_fx as kp
import provenance
import review_kiln_weapon_fx as kfx
from review_emplacement import rgba, sha

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
TOWER = MOD / 'art/crucible-spire-animation'
FX = MOD / 'art/spire-fx'
TOWER_SOURCE = MOD / 'art/source/crucible-spire/spire-animated.blend'
FX_SOURCE = MOD / 'art/source/effects/spire-fx.blend'
ART = MOD / 'art/crucible-spire-runtime'
SEQUENCES = MOD / 'sequences/crucible-spire.yaml'
MOD_YAML = MOD / 'mod.yaml'
SEQ_ENTRY = '\tpvphit|sequences/crucible-spire.yaml'
SEQ_AFTER = '\tpvphit|sequences/flue-death.yaml'
LAYERS = {'idle': 8, 'damaged-idle': 8, 'active': 9, 'damaged-active': 9, 'make': 5}
TICK_MS = {'idle': 120, 'damaged-idle': 120, 'active': 100, 'damaged-active': 100, 'make': 400}
EFFECTS = {'arc': ('spire-arc', 8, 32), 'impact': ('spire-impact', 6, 64)}
IMPACT_TICK = 40
# TeslaZapRenderable draws its sprites at a fixed scale of 1 (it ignores sequence Scale), so the arc is
# packed at native size: each accepted 32 px frame becomes 16 px (2x2 premultiplied box average), the
# size the accepted 0.5-scale preview showed. Found in the G lab, 2026-12-24.
NATIVE_PX = {'arc': 16}


def half(raw, size):
    a = np.frombuffer(raw, np.uint8).reshape(size, size, 4).astype(np.float64)
    pre = np.dstack([a[..., :3] * a[..., 3:] / 255, a[..., 3]])
    box = pre.reshape(size // 2, 2, size // 2, 2, 4).mean(axis=(1, 3))
    alpha = box[..., 3]
    rgb = np.where(alpha[..., None] > 0, box[..., :3] * 255 / np.maximum(alpha, 1e-9)[..., None], 0)
    out = np.dstack([np.clip(np.rint(rgb), 0, 255), np.rint(alpha)]).astype(np.uint8)
    out[out[..., 3] == 0] = 0
    return out.tobytes()


def out_px(sheet):
    return NATIVE_PX.get(sheet, EFFECTS[sheet][2])


def run(*args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def accepted_scripts(manifest):
    for name, digest in manifest['renderer_scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer changed since acceptance: ' + name)


def validate():
    tm = json.loads((TOWER / 'export-manifest.json').read_text())
    ts = json.loads((TOWER / 'sprites-status.json').read_text())
    if ts.get('running') or ts.get('error') or ts['done'] != ts['total']:
        raise ValueError('Incomplete tower render')
    if tm['source_sha256'] != sha(TOWER_SOURCE) or ts['source_sha256'] != tm['source_sha256']:
        raise ValueError('Tower source differs from the A-accepted animation')
    accepted_scripts(tm)
    c = tm['contract']
    if (c['layers'], c['tick_ms'], c['scale'], c['offset'], c['facings']) != (LAYERS, TICK_MS, .5, [0, -14], 1):
        raise ValueError('Tower contract differs from the accepted animation')
    tower, hashes = {}, {}
    for layer, n in LAYERS.items():
        tower[layer] = []
        for k in range(n):
            rel = f'frames/{layer}/00/{k:02d}.png'
            if sha(TOWER / rel) != tm['frames'][rel]['sha256']:
                raise ValueError('Frame differs from the A-accepted animation: ' + rel)
            tower[layer].append(pb.pixels(TOWER / rel))
            hashes['crucible-spire-animation/' + rel] = tm['frames'][rel]['sha256']
    if len(tm['frames']) != sum(LAYERS.values()):
        raise ValueError('Tower manifest frame count differs')

    fm = json.loads((FX / 'export-manifest.json').read_text())
    fs = json.loads((FX / 'animation/frames-status.json').read_text())
    if fs.get('running') or fs.get('error') or fs['done'] != fs['total']:
        raise ValueError('Incomplete effects render')
    if fm['source_sha256'] != sha(FX_SOURCE) or fs['source_sha256'] != fm['source_sha256']:
        raise ValueError('Effects source differs from the A-accepted animation')
    accepted_scripts(fm)
    fc = fm['contract']
    if (fc['spire-arc']['frames'], fc['spire-arc']['frame_px'], fc['spire-impact']['frames'],
            fc['spire-impact']['frame_px'], fc['spire-impact']['tick_ms']) != (8, 32, 6, 64, IMPACT_TICK):
        raise ValueError('Effects contract differs from the accepted animation')
    effects = {}
    for sheet, (asset, count, size) in EFFECTS.items():
        effects[sheet] = {'paths': [], 'pixels': []}
        for i in range(count):
            rel = f'frames/{asset}/{i:03d}.png'
            path = FX / 'animation' / rel
            if sha(path) != fm['frames'][rel]['sha256']:
                raise ValueError('Effect frame differs from the A-accepted animation: ' + rel)
            effects[sheet]['paths'].append(path)
            effects[sheet]['pixels'].append(rgba(path, size)[0])
            hashes['spire-fx/animation/' + rel] = fm['frames'][rel]['sha256']
        if sheet in NATIVE_PX:
            effects[sheet]['pixels'] = [half(raw, size) for raw in effects[sheet]['pixels']]
    return {'tower': tower, 'effects': effects, 'hashes': hashes,
            'manifests': {'tower': sha(TOWER / 'export-manifest.json'), 'effects': sha(FX / 'export-manifest.json')},
            'renderers': {'tower': tm['renderer_scripts'], 'effects': fm['renderer_scripts']}}


def sheets(data):
    """Sequence name -> list of 256 px frames as packed (make cell 4 = idle 0)."""
    out = {layer: list(frames) for layer, frames in data['tower'].items()}
    out['make'][-1] = data['tower']['idle'][0]
    return out


def sequence_text():
    def tower(seq, length, tick):
        return [f'\t{seq}:', f'\t\tFilename: pvphit|art/crucible-spire-runtime/{seq}.png', '\t\tScale: 0.5',
                '\t\tOffset: 0,-14', f'\t\tLength: {length}', f'\t\tTick: {tick}']
    lines = ['# Generated by tools/pack_spire.py (GitHub #22 step P). Owner-accepted art 2026-12-24.',
             '# active / damaged-active: WithTeslaChargeAnimation, played once per AttackTesla charge.',
             '# fc-spire-arc: TeslaZap projectile image; frame index = TeslaZapRenderable step orientation.',
             '# TeslaZapRenderable ignores Scale, so the arc sheet is packed at native 16 px (no Scale here).', '',
             'fc-spire:']
    for layer, n in LAYERS.items():
        lines += tower(layer, n, TICK_MS[layer])
    lines += ['\ticon:', '\t\tFilename: pvphit|art/crucible-spire-runtime/icon.png', '', 'fc-spire-arc:']
    for seq, start in (('bright', 0), ('dim', 4)):
        lines += [f'\t{seq}:', '\t\tFilename: pvphit|art/crucible-spire-runtime/arc.png', '\t\tOffset: 0,0', f'\t\tStart: {start}', '\t\tLength: 4', '\t\tZOffset: 1023']
    lines += ['', 'fc-spire-impact:', '\tidle:', '\t\tFilename: pvphit|art/crucible-spire-runtime/impact.png',
              '\t\tScale: 0.5', '\t\tOffset: 0,0', '\t\tLength: 6', f'\t\tTick: {IMPACT_TICK}']
    return '\n'.join(lines) + '\n'


def register(validate_only):
    lines = MOD_YAML.read_text().split('\n')
    if SEQ_ENTRY in lines:
        return 'already registered'
    if validate_only:
        raise ValueError('mod.yaml does not register sequences/crucible-spire.yaml')
    if lines.count(SEQ_AFTER) != 1:
        raise ValueError('Cannot find the sequences/flue-death.yaml entry in mod.yaml')
    lines.insert(lines.index(SEQ_AFTER) + 1, SEQ_ENTRY)
    MOD_YAML.write_text('\n'.join(lines))
    return 'registered'


def check_tower(packed):
    for seq, frames in packed.items():
        pb.metadata(ART / f'{seq}.png', len(frames))
        pb.cells_match(ART / f'{seq}.png', frames, min(8, len(frames)))


def check_effects(data):
    for sheet, (_, count, _) in EFFECTS.items():
        kp.metadata(ART / f'{sheet}.png', out_px(sheet), count)
        kp.cells_match(ART / f'{sheet}.png', out_px(sheet), data['effects'][sheet]['pixels'])


def icon_matches(frame):
    """Re-derive the icon from idle 0 with the same unchanged helper and compare decoded pixels."""
    with tempfile.TemporaryDirectory(prefix='.spire-icon-', dir=ART) as tmp:
        pb.icon(Path(tmp), frame)
        a = subprocess.check_output(['magick', str(Path(tmp) / 'icon.png'), '-depth', '8', 'RGBA:-'])
    b = subprocess.check_output(['magick', str(ART / 'icon.png'), '-depth', '8', 'RGBA:-'])
    if a != b:
        raise ValueError('icon.png is not the idle-0 icon')
    size = subprocess.check_output(['magick', 'identify', '-format', '%wx%h', str(ART / 'icon.png')]).decode()
    if size != '64x48':
        raise ValueError('Unexpected icon size ' + size)


def previews():
    run('magick', ART / 'icon.png', '(', ART / 'icon.png', '-filter', 'point', '-resize', '400%', ')',
        '-background', '#252c2d', '-gravity', 'center', '+append', ART / 'native-icon.png')
    rows = []
    with tempfile.TemporaryDirectory(prefix='.spire-preview-', dir=ART) as tmp:
        for seq in LAYERS:
            p = Path(tmp) / f'{seq}.png'
            run('magick', ART / f'{seq}.png', '-resize', '25%', '-background', '#5a5348', '-flatten', p)
            rows.append(p)
        for sheet in EFFECTS:
            p = Path(tmp) / f'{sheet}.png'
            run('magick', ART / f'{sheet}.png', '-background', '#5a5348', '-flatten', p)
            rows.append(p)
        run('magick', *rows, '-background', '#252c2d', '-gravity', 'west', '-splice', '0x6', '-append',
            ART / 'native-sheets.png')


def pack(data, dotnet, validate_only):
    packed = sheets(data)
    if validate_only:
        check_tower(packed)
        check_effects(data)
        icon_matches(data['tower']['idle'][0])
        if SEQUENCES.read_text() != sequence_text():
            raise ValueError('sequences/crucible-spire.yaml differs from the generated text')
        register(True)
        return None
    env = dict(os.environ, ENGINE_DIR=str(ROOT))
    ART.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.pack-spire-', dir=ART) as tmp:
        stage = Path(tmp)
        for seq, frames in packed.items():
            pb.write_sheet(stage, seq, frames, dotnet, env)
            (stage / f'{seq}.yaml').unlink(missing_ok=True)
        for sheet, (_, count, _) in EFFECTS.items():
            out, size, paths = stage / f'{sheet}.png', out_px(sheet), data['effects'][sheet]['paths']
            if sheet in NATIVE_PX:
                paths = []
                for i, raw in enumerate(data['effects'][sheet]['pixels']):
                    paths.append(stage / f'.{sheet}-{i:03d}.png')
                    run('magick', '-size', f'{size}x{size}', '-depth', '8', 'RGBA:-', 'PNG32:' + str(paths[-1]),
                        input=raw)
            run('magick', 'montage', *paths, '-background', 'none', '-tile',
                f'{kp.COLUMNS}x', '-geometry', f'{size}x{size}+0+0', 'PNG32:' + str(out))
            out.with_suffix('.yaml').write_text(f'FrameSize: {size},{size}\nFrameAmount: {count}\n')
            run(dotnet, ROOT / 'bin/OpenRA.Utility.dll', 'pvphit', '--png-sheet-import', out, env=env, cwd=ROOT,
                stdout=subprocess.DEVNULL)
            out.with_suffix('.yaml').unlink(missing_ok=True)
            for q in stage.glob(f'.{sheet}-*.png'):
                q.unlink()
        pb.icon(stage, data['tower']['idle'][0])
        for p in stage.glob('*.png'):
            os.replace(p, ART / p.name)
    check_tower(packed)
    check_effects(data)
    icon_matches(data['tower']['idle'][0])
    SEQUENCES.write_text(sequence_text())
    registered = register(False)
    previews()
    mask = {seq: [kfx.mask_pixels(f.tobytes()) for f in frames] for seq, frames in packed.items()}
    mask_fx = {sheet: [kfx.mask_pixels(p) for p in d['pixels']] for sheet, d in data['effects'].items()}
    if any(any(v) for v in mask_fx.values()):
        raise ValueError('Ownership-mask pixels in an effect sheet')
    names = [*packed, *EFFECTS, 'icon']
    (ART / 'export-manifest.json').write_text(json.dumps({
        'asset': 'Crucible Spire runtime (FC.SPIRE, fc-spire, fc-spire-arc, fc-spire-impact)', 'issue': 22,
        'tower_source': str(TOWER_SOURCE.relative_to(MOD)), 'tower_source_sha256': sha(TOWER_SOURCE),
        'effects_source': str(FX_SOURCE.relative_to(MOD)), 'effects_source_sha256': sha(FX_SOURCE),
        'renderer_scripts': data['renderers'], 'animation_manifest_sha256': data['manifests'],
        'packer_sha256': sha(Path(__file__)), 'frames': data['hashes'],
        'sheets': {f'{n}.png': sha(ART / f'{n}.png') for n in names}, 'sequences_sha256': sha(SEQUENCES),
        'mod_yaml': registered,
        'substitutions': {'make.png cell 4': 'idle frame 0 (owner decision P 2026-12-24: no glow pop at the '
                                             'end of construction)'},
        'mask_pixels_per_cell': mask,
        'contract': {'tower': {'scale': .5, 'offset': [0, -14], 'frame_px': 256, 'columns': 8, 'layers': LAYERS,
                               'tick_ms': TICK_MS, 'icon': 'idle 0, 60x44 on #20272c, 64x48'},
                     'arc': {'frame_px': 16, 'source_frame_px': 32, 'scale': 1,
                             'native': 'TeslaZapRenderable draws at scale 1; 2x2 premultiplied box downsample', 'bright': [0, 4], 'dim': [4, 4], 'zoffset': 1023,
                             'used_by': 'FCSpireArc (TeslaZap Image)'},
                     'impact': {'frame_px': 64, 'scale': .5, 'frames': 6, 'tick_ms': IMPACT_TICK,
                                'used_by': 'FCSpireArc Warhead@effect'}}},
        indent=2) + '\n')
    return {'registered': registered, 'mask_pixels_per_cell': mask}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('pack',))
    p.add_argument('--dotnet', default=str(MOD / '.work/dotnet/dotnet'))
    p.add_argument('--validate-only', action='store_true')
    a = p.parse_args()
    data = validate()
    print(f'validated {len(data["hashes"])} frames against the A-accepted manifests', flush=True)
    result = pack(data, a.dotnet, a.validate_only)
    print('Validated written sheets, icon, sequences and mod.yaml cell by cell.' if a.validate_only else
          json.dumps(result))


if __name__ == '__main__':
    main()
