"""Validate the Crucible Spire tower animation (GitHub #22, gate A) and write native boards and GIFs.

Run after tools/spire_animation.py render --mode sprites (into art/crucible-spire-animation) and
--mode verify (into an isolated directory). Uses the unchanged tools/review_emplacement.py helpers
(RGBA decode with untrimmed-margin check, recolour, boards) and tools/provenance.py. Checks:
  - receipt complete; animated source hash; static source = the S-accepted source; every renderer
    accepted by provenance and the scripts shared with S byte-identical to the S manifest
  - exact inventory (idle 8, damaged-idle 8, active 9, damaged-active 9, make 5); untrimmed margins
  - no held frames inside any layer; damaged layers differ from intact ones
  - charge: bright-glow pixel count (cyan or white, opaque) rises over active 0-5, peaks at 6-7 and
    drops at 8 (intact and damaged); damaged peak below intact peak
  - make: opaque area grows every step; last make frame shows the glow
  - mask-only ownership recolouring; every frame byte-identical (decoded RGBA) in the isolated
    reproduction; preservation baseline (files named with --intentional may differ)
GIFs: idle, damaged idle, charge (3 charges back to back, as AttackTesla plays them), damaged charge,
and build-up, each at native 1x and 2x nearest, on ash. Nothing is packed or wired.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/crucible-spire-animation'
S_ART = MOD / 'art/crucible-spire'
SOURCE = MOD / 'art/source/crucible-spire/spire-animated.blend'
STATIC = MOD / 'art/source/crucible-spire/spire.blend'
LAYERS = {'idle': 8, 'damaged-idle': 8, 'active': 9, 'damaged-active': 9, 'make': 5}
TICK_MS = {'idle': 120, 'damaged-idle': 120, 'active': 100, 'damaged-active': 100, 'make': 400}
RENDERERS = {'flak_animation.py', 'flak_visuals.py', 'directorate_expansion_visuals.py', 'refine_visuals.py',
             'emplacement_visuals.py', 'spire_visuals.py', 'army_gothic_parts.py', 'army_gothic_parts_b.py',
             'spire_animation.py'}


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


def glow(data):
    """Opaque pixels lit by the induction glow (cyan through white)."""
    return sum(1 for i in range(0, len(data), 4)
               if data[i+3] > 200 and data[i+1] > 150 and data[i+2] > 150 and data[i] < data[i+2] + 5)


def validate(verification):
    s_manifest = json.loads((S_ART / 'export-manifest.json').read_text())
    status = json.loads((ART / 'sprites-status.json').read_text())
    check_receipt(status, s_manifest)
    expected = {rel(layer, k) for layer, n in LAYERS.items() for k in range(n)}
    if set(status['outputs']) != expected:
        raise ValueError('Unexpected render receipt')
    found = {str(p.relative_to(ART)) for p in (ART / 'frames').rglob('*.png')}
    if found != expected:
        raise ValueError('Unexpected frame files: ' + repr(found ^ expected))
    decoded, frames = {}, {}
    for name in sorted(expected):
        data, bounds = r.rgba(ART / name, 256)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds, 'glow_px': glow(data), 'opaque_px': sum(1 for a in data[3::4] if a > 128)}
    for layer, n in LAYERS.items():
        seq = [rel(layer, k) for k in range(n)]
        for a, b in zip(seq, seq[1:]):
            if decoded[a] == decoded[b]:
                raise ValueError(f'Held frame: {a} == {b}')
    for layer in ('idle', 'active'):
        if decoded[rel(layer, 0)] == decoded[rel('damaged-' + layer, 0)]:
            raise ValueError('Damaged layer equals intact: ' + layer)
    charge = {}
    for layer in ('active', 'damaged-active'):
        g = [frames[rel(layer, k)]['glow_px'] for k in range(9)]
        charge[layer] = g
        if not (g[5] > g[0] and max(g[6], g[7]) == max(g) and g[8] < max(g[6], g[7])):
            raise ValueError(f'{layer} glow does not ramp, peak at the flash and drop: {g}')
        rising = sum(1 for a, b in zip(g[:6], g[1:6]) if b >= a)
        if rising < 4:
            raise ValueError(f'{layer} ramp is not mostly rising: {g}')
    if max(charge['damaged-active']) >= max(charge['active']):
        raise ValueError('Damaged charge not dimmer than intact')
    area = [frames[rel('make', k)]['opaque_px'] for k in range(5)]
    if any(b <= a for a, b in zip(area, area[1:])):
        raise ValueError(f'Make does not grow every step: {area}')
    if not frames[rel('make', 4)]['glow_px']:
        raise ValueError('Finished make frame shows no glow')
    receipt = json.loads((r.isolated_verification(verification, ART) / 'verify-status.json').read_text())
    check_receipt(receipt, s_manifest)
    if receipt['source_sha256'] != status['source_sha256'] or receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction source/scripts differ')
    for name in sorted(expected):
        if r.rgba(verification / name, 256)[0] != decoded[name]:
            raise ValueError('Reproduction RGBA mismatch: ' + name)
    return status, frames, decoded, charge, area


def boards(decoded):
    products, references = [], {'art/environment/ground.png': r.sha(MOD / 'art/environment/ground.png')}
    with tempfile.TemporaryDirectory(prefix='spire-anim-review-') as tmp:
        tmp = Path(tmp)
        tile = tmp / 'ash.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)

        def native(name, zoom):
            p = tmp / f'{zoom}-{name.replace("/", "-")}'
            if not p.exists():
                r.run('magick', '-size', '128x128', 'tile:' + str(tile), '(', ART / name, '-resize', '50%', ')',
                      '-compose', 'over', '-composite', '-filter', 'point', '-resize', f'{zoom*100}%', p)
            return p

        strip = ART / 'native-layers.png'
        r.label_canvas(strip, 20 + 9*100, 70 + 5*130, 'CRUCIBLE SPIRE / ANIMATION LAYERS AT NATIVE SIZE',
                       'Rows: idle, damaged idle (120 ms) / charge, damaged charge (100 ms) / make (400 ms) - cropped')
        for row, layer in enumerate(LAYERS):
            for k in range(LAYERS[layer]):
                p = tmp / f'crop-{layer}-{k}.png'
                r.run('magick', native(rel(layer, k), 1), '-crop', '96x112+16+6', '+repage', p)
                r.paste(strip, p, 20 + 100*k, 66 + 130*row)
            r.note(strip, layer, 22, 190 + 130*row, 12)
        products.append(strip)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 840, 270, 'OWNERSHIP / CHARGE PEAK',
                       'Offline HSV colour previews of active frame 6 - native 0.5 scale - not PlayerColorShift')
        for col, (color, rgb) in enumerate(r.COLORS.items()):
            raw, _ = r.recolor(decoded[rel('active', 6)], rgb)
            p = tmp / f'own-{color}.png'
            r.write_png(p, raw, 256)
            cell = tmp / f'own-cell-{color}.png'
            r.run('magick', '-size', '192x170', 'tile:' + str(tile), '(', p, '-resize', '50%', ')',
                  '-gravity', 'center', '-compose', 'over', '-composite', cell)
            r.paste(ownership, cell, 20 + 202*col, 70)
            r.note(ownership, color, 25 + 202*col, 260)
        products.append(ownership)

        def gif(name, plan, zoom):
            out = ART / (name if zoom == 1 else name.replace('.gif', '-2x.gif'))
            args = ['magick', '-loop', '0']
            for frame, ms in plan:
                args += ['-delay', str(max(2, ms // 10)), native(frame, zoom)]
            r.run(*args, out)
            return out

        idle = [(rel('idle', k), 120) for k in range(8)]
        didle = [(rel('damaged-idle', k), 120) for k in range(8)]
        charge = [(rel('active', k), 100) for k in range(9)]
        dcharge = [(rel('damaged-active', k), 100) for k in range(9)]
        plans = {'native-idle.gif': idle * 2,
                 'native-damaged-idle.gif': didle * 2,
                 'native-charge.gif': idle[:4] + charge * 3 + idle,
                 'native-damaged-charge.gif': didle[:4] + dcharge * 3 + didle,
                 'native-make.gif': [(rel('make', k), 400) for k in range(5)] + idle}
        for name, plan in plans.items():
            for zoom in (1, 2):
                products.append(gif(name, plan, zoom))
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--intentional', nargs='*', default=[])
    args = parser.parse_args()
    status, frames, decoded, charge, area = validate(args.verification_dir)
    mask = {layer: r.recolor(decoded[rel(layer, 0)], r.COLORS['red'])[1] for layer in LAYERS}
    doc = json.loads(args.baseline.read_text())
    altered = [n for n, h in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    unexpected = [n for n in altered if n not in args.intentional]
    if unexpected:
        raise ValueError('Preexisting files changed: ' + repr(unexpected))
    products, references = boards(decoded)
    manifest = {
        'asset': 'Crucible Spire animation', 'actor': 'FC.SPIRE', 'image': 'fc-spire', 'issue': 22,
        'status': 'offline animation review only (gate A)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'static_source': str(STATIC.relative_to(MOD)), 'static_source_sha256': status['static_source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_spire_animation.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14], 'facings': 1,
                     'layers': LAYERS, 'tick_ms': TICK_MS,
                     'engine': {'active': 'WithTeslaChargeAnimation ChargeSequence, once per AttackTesla charge',
                                'idle': 'WithSpriteBody', 'make': 'WithMakeAnimation'},
                     'runtime_sequence': None},
        'frames': frames, 'products': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'static_source_is_s_accepted': True, 'no_held_frames': True, 'charge_glow_px': charge,
                   'make_opaque_px': area, 'mask_pixel_counts': mask, 'mask_only_recoloring': True,
                   'reproduction_rgba_identical': True},
        'runtime_changed': False, 'in_game_verified': False}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline), 'baseline_commit': doc.get('base_commit'),
        'preexisting_files_checked': len(doc['files']), 'changed_intentional': altered, 'runtime_changed': False},
        indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'charge_glow_px': charge, 'make_opaque_px': area,
                      'mask_pixels': mask, 'intentional_changes': altered, 'products': [p.name for p in products]}))


if __name__ == '__main__':
    main()
