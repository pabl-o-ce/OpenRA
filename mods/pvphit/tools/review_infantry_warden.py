"""Kiln Warden Phase A: validate the Line Trooper look-dev render and compose the review boards.

  python3 tools/review_infantry_warden.py --render-dir RENDER --verification-dir VERIFY --baseline BASELINE_JSON

RENDER and VERIFY come from tools/infantry_warden_visuals.py (render, render --verify). Boards,
the copied frames, export-manifest.json and preservation.json are written to
art/army-expansion-infantry/warden-design/. Standard library + ImageMagick + the accepted review
helpers (imported unchanged). Ownership colours use the offline HSV mask helper, not
PlayerColorShift. Offline review art only.
"""
from pathlib import Path
import argparse
import json
import shutil
import tempfile

import review_emplacement as r
import review_infantry_sizing as sizing

MOD = r.MOD
ART = MOD/'art/army-expansion-infantry/warden-design'
SOURCE = MOD/'art/source/army-expansion-infantry/warden/trooper.blend'
OLD = MOD/'.work/infantry-design-20261203/render-r2/trooper/rest'   # rejected Phase 1 look, for comparison
FRAME, OLD_FRAME, OLD_ANCHOR = 80, 64, 51.94
SPRITES = [f'trooper/rest/{f}.png' for f in range(8)]+['trooper/probe/stride-2.png', 'trooper/probe/stride-0.png',
                                                        'trooper/probe/lying-0.png']
PRESENTATION = {'trooper/hero.png': 640, 'trooper/turn/0.png': 480, 'trooper/turn/2.png': 480,
                'trooper/turn/4.png': 480}


def raw(path, size):
    d = r.run('magick', path, '-depth', '8', 'RGBA:-')
    if len(d) != size*size*4 or not any(d[3::4]):
        raise ValueError('Unexpected render: '+str(path))
    return d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render-dir', type=Path, required=True)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    r.isolated_verification(args.verification_dir, ART)
    if ART.exists():
        raise FileExistsError('Review directory already exists; boards are single-use evidence')

    receipt = json.loads((args.render_dir/'render-status.json').read_text())
    expected = set(SPRITES) | set(PRESENTATION)
    if not sizing.receipt_ok(receipt, len(expected)) or set(receipt['outputs']) != expected:
        raise ValueError('Incomplete or unexpected render batch')
    if receipt['sources']['trooper'] != r.sha(SOURCE):
        raise ValueError('Reviewed source changed since rendering')
    for name, digest in receipt['scripts'].items():
        if r.sha(MOD/'tools'/name) != digest:
            raise ValueError('Renderer dependency changed: '+name)

    data, frames = {}, {}
    for name in SPRITES:
        d, bounds = r.rgba(args.render_dir/name, FRAME)   # raises on a broken 2 px margin
        _, mask = r.recolor(d, r.COLORS['red'])            # raises if the ownership mask is missing
        data[name] = d
        frames[name] = {'sha256': r.sha(args.render_dir/name), 'alpha_bounds': bounds, 'ownership_mask_pixels': mask}
    for name, size in PRESENTATION.items():
        raw(args.render_dir/name, size)
        frames[name] = {'sha256': r.sha(args.render_dir/name)}
    if len({data[f'trooper/rest/{f}.png'] for f in range(8)}) != 8:
        raise ValueError('Rest directions are not all distinct')

    verify = json.loads((args.verification_dir/'render-status.json').read_text())
    if not verify['verify'] or verify['running'] or verify['error'] or verify['done'] != verify['total']:
        raise ValueError('Incomplete saved-source reproduction')
    if any(verify[k] != receipt[k] for k in ('sources', 'scripts', 'anchor_px', 'ortho_scale', 'samples')):
        raise ValueError('Verification inputs differ')
    reproduced = []
    for name in verify['outputs']:
        if r.rgba(args.verification_dir/name, FRAME)[0] != data[name]:
            raise ValueError('Saved-source render differs: '+name)
        reproduced.append(name)

    ART.mkdir(parents=True)
    for name in SPRITES+list(PRESENTATION):
        dest = ART/'frames'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(args.render_dir/name, dest)
    anchor = receipt['anchor_px']['trooper']
    stand_h = frames['trooper/rest/0.png']['alpha_bounds']
    reference_inputs = {'art/environment/ground.png': r.sha(MOD/'art/environment/ground.png')}
    products = []
    with tempfile.TemporaryDirectory(prefix='warden-review-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp/f'ground-{index}.png'
            r.run('magick', MOD/'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)

        def sprite(name, rgb=r.COLORS['red'], scale='50%', key='s', source=None, size=FRAME):
            d = r.rgba(source, size)[0] if source else data[name]
            d, _ = r.recolor(d, rgb)
            p = tmp/f'{key}.png'
            r.write_png(p, d, size)
            r.run('magick', p, '-filter', 'point' if scale == '200%' else 'Lanczos', '-resize', scale, p)
            return p

        sheet = ART/'hero-turnaround.png'
        r.label_canvas(sheet, 40+640+3*330, 760, 'LINE TROOPER / KILN WARDEN LOOK-DEV',
                       'Hero and turnaround (front, side, back) - red presentation ownership - offline')
        r.paste(sheet, args.render_dir/'trooper/hero.png', 20, 80)
        for i, f in enumerate((0, 2, 4)):
            p = tmp/'turn.png'
            r.run('magick', args.render_dir/f'trooper/turn/{f}.png', '-resize', '320x320', p)
            r.paste(sheet, p, 680+i*330, 230)
            r.note(sheet, ('front', 'side', 'back')[i], 690+i*330, 560, 14)
        products.append(sheet)

        roster = ART/'native-roster-comparison.png'
        r.label_canvas(roster, 900, 300, 'KILN WARDEN / BESIDE THE CURRENT ROSTER',
                       'Native scale 0.5, aligned on the ground anchor, on ash - rejected Phase 1 trooper at the end')
        strip = tmp/'roster.png'
        r.run('magick', '-size', '860x190', 'tile:'+str(tiles[0]), strip)
        x = 20
        for label, name in (('Relay Scout', 'scout'), ('K-6 Tank', 'tank'), ('Cinder', 'cinder'), ('HQ', 'hq')):
            p, size, anchor_y, inputs = sizing.reference(tmp, name)
            reference_inputs.update(inputs)
            q = tmp/'ref.png'
            r.run('magick', p, '-resize', '50%', q)
            r.paste(strip, q, x, round(150-anchor_y/2))
            r.note(roster, label, 20+x, 96, 12)
            x += size//2+40
        for label, (rel, src, size, anc) in (('Warden', ('trooper/rest/1.png', None, FRAME, anchor[1])),
                                             ('Warden firing side', ('trooper/rest/2.png', None, FRAME, anchor[1])),
                                             ('Old trooper', (None, OLD/'1.png', OLD_FRAME, OLD_ANCHOR))):
            r.paste(strip, sprite(rel, source=src, size=size), x, round(150-anc/2))
            r.note(roster, label, 10+x, 96, 12)
            x += 110
        reference_inputs[str((OLD/'1.png').relative_to(MOD))] = r.sha(OLD/'1.png')
        r.paste(roster, strip, 20, 105)
        products.append(roster)

        directions = ART/'native-directions.png'
        r.label_canvas(directions, 40+8*90, 300, 'KILN WARDEN / 8 DIRECTIONS',
                       'Top: native scale 0.5 on ash. Bottom: the 80 px frame at 1x for reading')
        top = tmp/'dir.png'
        r.run('magick', '-size', f'{8*90}x60', 'tile:'+str(tiles[0]), top)
        for f in range(8):
            r.paste(top, sprite(f'trooper/rest/{f}.png'), 25+f*90, 6)
            p = tmp/'big.png'
            d, _ = r.recolor(data[f'trooper/rest/{f}.png'], r.COLORS['red'])
            r.write_png(p, d, FRAME)
            r.run('magick', '-size', '80x80', 'xc:#3a4142', p, '-compose', 'over', '-composite', p)
            r.paste(directions, p, 25+f*90, 170)
            r.note(directions, str(f), 60+f*90, 255, 12)
        r.paste(directions, top, 20, 90)
        products.append(directions)

        ownership = ART/'native-ownership.png'
        r.label_canvas(ownership, 700, 230, 'KILN WARDEN / OWNERSHIP',
                       'Offline HSV recolour (not PlayerColorShift) - two directions, ash and concrete')
        for col, (color, rgb) in enumerate(r.COLORS.items()):
            r.note(ownership, color, 30+col*165, 82, 12)
            cell, left, right = tmp/'cell.png', tmp/'left.png', tmp/'right.png'
            r.run('magick', '-size', '70x110', 'tile:'+str(tiles[0]), left)
            r.run('magick', '-size', '70x110', 'tile:'+str(tiles[1]), right)
            r.run('magick', left, right, '+append', cell)
            for x0, f in ((15, 1), (85, 6)):
                r.paste(cell, sprite(f'trooper/rest/{f}.png', rgb, key='own'), x0, 30)
            r.paste(ownership, cell, 25+col*165, 95)
        products.append(ownership)

        probes = ART/'fit-probes.png'
        r.label_canvas(probes, 40+4*170, 300, 'KILN WARDEN / 80 PX FIT PROBES',
                       'Placeholder poses for the widest animation extents, frame outlined - every frame keeps 2 px')
        for i, name in enumerate(('trooper/rest/1.png', 'trooper/probe/stride-2.png', 'trooper/probe/stride-0.png',
                                  'trooper/probe/lying-0.png')):
            p = tmp/'probe.png'
            d, _ = r.recolor(data[name], r.COLORS['red'])
            r.write_png(p, d, FRAME)
            r.run('magick', '-size', '80x80', 'xc:#3a4142', p, '-compose', 'over', '-composite',
                  '-fill', 'none', '-stroke', '#8a9396', '-draw', 'rectangle 0,0 79,79', '-filter', 'point',
                  '-resize', '200%', p)
            r.paste(probes, p, 20+i*170, 90)
            r.note(probes, ('rest', 'stride side', 'stride front', 'lying')[i], 25+i*170, 260, 12)
        products.append(probes)

    changed = sizing.compare(args.baseline)
    (ART/'preservation.json').write_text(json.dumps({'baseline': str(args.baseline),
                                                      'scope': 'git-tracked files under mods/pvphit',
                                                      'preexisting_files_changed': changed}, indent=2)+'\n')
    manifest = {'status': 'Kiln Warden Line Trooper look-dev candidate (Phase A); not wired into the live mod',
                'decisions': 'Kiln Warden style, 80x80 frame at scale 0.5, full rebuild (owner, 2026-12-03)',
                'source': str(SOURCE.relative_to(MOD)), 'source_sha256': receipt['sources']['trooper'],
                'blender': receipt['blender'], 'renderer_scripts': receipt['scripts'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_infantry_warden.py',
                                   'review_infantry_sizing.py', 'review_emplacement.py')},
                'render': {k: receipt[k] for k in ('frame', 'supersample', 'samples', 'ortho_scale', 'camera_target_z')},
                'anchor_px': anchor, 'standing_height_px': stand_h[3]-stand_h[1], 'frames': frames,
                'saved_source_samples_reproduced': reproduced, 'reference_inputs': reference_inputs,
                'products': {p.name: r.sha(p) for p in products}, 'preexisting_files_changed': changed,
                'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False}
    (ART/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps({'sprites': len(SPRITES), 'presentation': len(PRESENTATION), 'reproduced': len(reproduced),
                      'standing_height_px': stand_h[3]-stand_h[1], 'bounds_rest0': stand_h,
                      'lying_bounds': frames['trooper/probe/lying-0.png']['alpha_bounds'],
                      'changed_preexisting': changed}))
    if changed:
        raise SystemExit('Pre-existing files changed: '+', '.join(changed))


if __name__ == '__main__':
    main()
