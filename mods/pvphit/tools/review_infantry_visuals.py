"""Infantry Phase 1: validate the three still design candidates and compose offline review boards.

  python3 tools/review_infantry_visuals.py review --render RENDER_DIR --verification-dir VERIFY_DIR \
      --baseline BASELINE_JSON
(take the baseline beforehand with: python3 tools/review_infantry_sizing.py baseline --out ...)

Uses the standard library, ImageMagick and the accepted review_emplacement and
review_infantry_sizing helpers (imported unchanged). Boards go to
art/army-expansion-infantry/design/; frames stay in the .work render dir. Nothing here packs
runtime art. Ownership colours use the offline HSV mask helper, not PlayerColorShift.
"""
from pathlib import Path
import argparse
import hashlib
import json
import tempfile

import review_emplacement as r
import review_infantry_sizing as sizing

MOD = r.MOD
ART = MOD/'art/army-expansion-infantry/design'
SOURCE = MOD/'art/source/army-expansion-infantry'
NAMES = ('trooper', 'breacher', 'engineer')
TITLES = {'trooper': 'Line Trooper', 'breacher': 'Coil Breacher', 'engineer': 'Foundry Engineer'}
ROLES = {'trooper': 'Basic anti-infantry / short carbine, rebreather, compact cell',
         'breacher': 'Anti-armor and anti-air / shoulder induction tube, cyan coils',
         'engineer': 'Capture and repair / tool rig with crane arm, amber work lamp'}
FACINGS = tuple(range(8))
FRAME, HERO = 64, 320
PROBES = ('stride-2', 'stride-0', 'lying-0')


def expected():
    names = set()
    for n in NAMES:
        names |= {f'{n}/rest/{f}.png' for f in FACINGS}
        names |= {f'{n}/probe/{p}.png' for p in PROBES}
        names.add(f'{n}/hero.png')
    return names


def write(tmp, data, name, size=FRAME, rgb=None):
    if rgb:
        data, _ = r.recolor(data, rgb)
    p = tmp/name
    r.write_png(p, data, size)
    return p


def silhouette(data):
    """Flat black shape for the distinctness check (alpha kept, colour discarded)."""
    out = bytearray(data)
    for i in range(0, len(out), 4):
        if out[i+3]:
            out[i:i+3] = b'\x10\x12\x12'
            out[i+3] = 255
    return bytes(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('review',))
    parser.add_argument('--render', type=Path, required=True)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    # Checked before anything is read or written: the boards below write into ART.
    r.isolated_verification(args.verification_dir, ART)
    r.isolated_verification(args.render, ART)

    receipt = json.loads((args.render/'render-status.json').read_text())
    if not sizing.receipt_ok(receipt, len(expected())) or set(receipt['outputs']) != expected():
        raise ValueError('Incomplete or unexpected render batch')
    for n in NAMES:
        if receipt['sources'][n] != r.sha(SOURCE/(n+'.blend')):
            raise ValueError('Saved source changed since rendering: '+n)
    for name, digest in receipt['scripts'].items():
        if r.sha(MOD/'tools'/name) != digest:
            raise ValueError('Renderer dependency changed: '+name)
    anchors = receipt['anchor_px']

    decoded, frames, masks = {}, {}, {}
    for name in sorted(expected()):
        size = HERO if name.endswith('hero.png') else FRAME
        data, bounds = r.rgba(args.render/name, size)   # raises if any frame breaks the 2 px margin
        decoded[name] = data
        frames[name] = {'sha256': r.sha(args.render/name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'size': size, 'alpha_bounds': bounds}
        if '/rest/' in name:
            masks[name] = r.recolor(data, r.COLORS['red'])[1]
    for n in NAMES:
        if len({decoded[f'{n}/rest/{f}.png'] for f in FACINGS}) != len(FACINGS):
            raise ValueError('Duplicate directions: '+n)
    if len({decoded[f'{n}/rest/1.png'] for n in NAMES}) != len(NAMES):
        raise ValueError('Two designs render identically')

    verify = json.loads((args.verification_dir/'render-status.json').read_text())
    if not sizing.receipt_ok(verify, 3*len(NAMES)) or not verify['verify']:
        raise ValueError('Incomplete saved-source reproduction')
    if any(verify[k] != receipt[k] for k in ('sources', 'scripts', 'anchor_px', 'frame', 'ortho_scale')):
        raise ValueError('Verification inputs differ')
    reproduced = []
    for name in verify['outputs']:
        if r.rgba(args.verification_dir/name, FRAME)[0] != decoded[name]:
            raise ValueError('Saved-source render differs: '+name)
        reproduced.append(name)

    fit = {}
    for n in NAMES:
        rows = {k: frames[f'{n}/probe/{k}.png']['alpha_bounds'] for k in PROBES}
        rows['rest'] = [min(frames[f'{n}/rest/{f}.png']['alpha_bounds'][i] for f in FACINGS) if i < 2 else
                        max(frames[f'{n}/rest/{f}.png']['alpha_bounds'][i] for f in FACINGS) for i in range(4)]
        fit[n] = {k: {'bounds': v, 'margin_px': min(v[0], v[1], FRAME-1-v[2], FRAME-1-v[3])} for k, v in rows.items()}
        fit[n]['stand_px_tall_native'] = round((frames[f'{n}/rest/1.png']['alpha_bounds'][3] -
                                                frames[f'{n}/rest/1.png']['alpha_bounds'][1]+1)/2, 1)

    ART.mkdir(parents=True, exist_ok=True)
    reference_inputs = {'art/environment/ground.png': r.sha(MOD/'art/environment/ground.png')}
    with tempfile.TemporaryDirectory(prefix='infantry-design-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp/f'ground-{index}.png'
            r.run('magick', MOD/'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)

        # 1. Presentation views (red stands in for the ownership colour).
        design = ART/'design-review.png'
        r.label_canvas(design, 1040, 470, 'KILN DIRECTORATE / FIRST INFANTRY',
                       'Three still design candidates on one shared skeleton - offline, proposed roles, '
                       'no gameplay values')
        for col, n in enumerate(NAMES):
            r.paste(design, args.render/n/'hero.png', 15+col*340, 70)
            r.note(design, TITLES[n], 30+col*340, 410, 19)
            r.note(design, ROLES[n], 30+col*340, 432, 11)

        # 2. Beside the current roster on a shared ground line, ash row then concrete row.
        comparison = ART/'native-roster-comparison.png'
        width, row_h, baseline_y = 860, 170, 125
        r.label_canvas(comparison, width, 80+2*row_h+30, 'INFANTRY + CURRENT ROSTER / NATIVE SCALE',
                       'Scale 0.5, aligned on the ground anchor - ash row, concrete row - red ownership - '
                       'offline composite')
        items = []
        for label, name in (('Relay Scout', 'scout'), ('K-6 Tank', 'tank'), ('Cinder', 'cinder'),
                            ('Headquarters', 'hq')):
            p, size, anchor_y, inputs = sizing.reference(tmp, name)
            reference_inputs.update(inputs)
            items.append((label, p, size, anchor_y))
        for n in NAMES:
            items.append((TITLES[n], write(tmp, decoded[f'{n}/rest/1.png'], f'cmp-{n}.png', rgb=r.COLORS['red']),
                          FRAME, anchors[n][1]))
        for row, tile in enumerate(tiles):
            strip = tmp/'strip.png'
            r.run('magick', '-size', f'{width-40}x{row_h}', 'tile:'+str(tile), strip)
            x = 10
            for label, p, size, anchor_y in items:
                q = tmp/'item.png'
                r.run('magick', p, '-resize', '50%', q)
                shown = size//2
                slot = max(shown, 7*len(label))+20
                r.paste(strip, q, x+(slot-20-shown)//2, round(baseline_y - anchor_y/2))
                if row == 0:
                    r.note(comparison, label, 20+x, 98, 12)
                x += slot
            r.paste(comparison, strip, 20, 105+row*(row_h+5))

        # 3. Silhouettes: shape alone must tell the three apart.
        shapes = ART/'native-silhouettes.png'
        r.label_canvas(shapes, 620, 90+len(NAMES)*80, 'INFANTRY / SILHOUETTES AT NATIVE SIZE',
                       'Flat shapes only, eight directions - each unit should read without colour')
        for row, n in enumerate(NAMES):
            r.note(shapes, TITLES[n], 20, 115+row*80, 13)
            for col in FACINGS:
                p = write(tmp, silhouette(decoded[f'{n}/rest/{col}.png']), 'shape.png')
                r.run('magick', '-size', '64x64', 'xc:#9aa39f', p, '-compose', 'over', '-composite',
                      '-resize', '50%', p)
                r.paste(shapes, p, 140+col*58, 80+row*80)

        # 4. Ownership colours on ash and concrete.
        ownership = ART/'native-ownership.png'
        r.label_canvas(ownership, 780, 90+len(NAMES)*110, 'INFANTRY / OWNERSHIP AND GROUND',
                       'Offline HSV recolour of the green mask (not PlayerColorShift) - ash left, concrete right')
        for row, n in enumerate(NAMES):
            r.note(ownership, TITLES[n], 20, 130+row*110, 13)
            for col, (color, rgb) in enumerate(r.COLORS.items()):
                cell, left, right = tmp/'cell.png', tmp/'left.png', tmp/'right.png'
                r.run('magick', '-size', '62x72', 'tile:'+str(tiles[0]), left)
                r.run('magick', '-size', '62x72', 'tile:'+str(tiles[1]), right)
                r.run('magick', left, right, '+append', cell)
                p = write(tmp, decoded[f'{n}/rest/1.png'], 'own.png', rgb=rgb)
                r.run('magick', p, '-resize', '50%', p)
                for x in (15, 77):
                    r.paste(cell, p, x, 20)
                r.paste(ownership, cell, 150+col*150, 80+row*110)
                if row == 0:
                    r.note(ownership, color, 155+col*150, 76, 12)

        # 5. Eight directions in colour.
        directions = ART/'native-directions.png'
        r.label_canvas(directions, 620, 90+len(NAMES)*80, 'INFANTRY / EIGHT DIRECTIONS',
                       'Still rest pose at native size, 45-degree steps, red ownership')
        for row, n in enumerate(NAMES):
            r.note(directions, TITLES[n], 20, 115+row*80, 13)
            for col in FACINGS:
                p = write(tmp, decoded[f'{n}/rest/{col}.png'], 'dir.png', rgb=r.COLORS['red'])
                r.run('magick', p, '-resize', '50%', p)
                r.paste(directions, p, 140+col*58, 80+row*80)

        # 6. Fit probes at render size (2x native) inside the 64 px frame outline.
        probes = ART/'fit-probes.png'
        r.label_canvas(probes, 560, 90+len(NAMES)*100, 'INFANTRY / 64 PX FRAME FIT PROBES',
                       'Widest run stride (side, front) and sideways collapse at 2x native, frame outlined')
        for row, n in enumerate(NAMES):
            r.note(probes, TITLES[n], 20, 120+row*100, 13)
            for col, k in enumerate(PROBES):
                p = write(tmp, decoded[f'{n}/probe/{k}.png'], 'probe.png')
                r.run('magick', '-size', '64x64', 'xc:#3a4142', p, '-compose', 'over', '-composite',
                      '-fill', 'none', '-stroke', '#e8c84a', '-draw', 'rectangle 0,0 63,63', p)
                r.paste(probes, p, 160+col*120, 75+row*100)
                if row == 0:
                    r.note(probes, k, 160+col*120, 72, 11)

    products = [design, comparison, shapes, ownership, directions, probes]
    changed = sizing.compare(args.baseline)
    manifest = {'status': 'offline infantry still design candidates (Phase 1); not wired into the live mod',
                'decisions': '2.2 BU soldier, 64x64 frame, scale 0.5 (owner, 2026-12-03)',
                'assets': {n: {'title': TITLES[n], 'proposed_role': ROLES[n],
                               'source': str((SOURCE/(n+'.blend')).relative_to(MOD)),
                               'source_sha256': receipt['sources'][n], 'anchor_px': anchors[n],
                               'fit': fit[n]} for n in NAMES},
                'frame_size': [FRAME, FRAME], 'scale': .5, 'ortho_scale': receipt['ortho_scale'],
                'camera_target_z': receipt['camera_target_z'], 'renderer_scripts': receipt['scripts'],
                'blender': receipt['blender'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_infantry_visuals.py',
                                   'review_infantry_sizing.py', 'review_emplacement.py')},
                'reference_inputs': reference_inputs, 'frames': frames, 'ownership_mask_pixels': masks,
                'saved_source_samples_reproduced': reproduced,
                'products': {p.name: r.sha(p) for p in products},
                'preexisting_files_changed': changed, 'runtime_changed': False,
                'in_game_verified': False, 'balance_values_defined': False}
    (ART/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps({'frames': len(frames), 'reproduced': len(reproduced), 'changed_preexisting': changed,
                      'fit_margins_px': {n: {k: fit[n][k]['margin_px'] for k in ('rest', *PROBES)} for n in NAMES},
                      'stand_px_tall_native': {n: fit[n]['stand_px_tall_native'] for n in NAMES}}, indent=1))
    if changed:
        raise SystemExit('Pre-existing files changed: '+', '.join(changed))


if __name__ == '__main__':
    main()
