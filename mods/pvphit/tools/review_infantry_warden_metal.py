"""Kiln Warden metal revision: validate the gunmetal + brass render and compose the review boards.

  python3 tools/review_infantry_warden_metal.py --render-dir RENDER --verification-dir VERIFY --baseline BASELINE_JSON

RENDER and VERIFY come from tools/infantry_warden_metal.py (render, render --verify). Only materials
changed, so every sprite's alpha must equal the accepted ceramic frames (warden-roster/frames). Writes
boards (including ceramic vs metal), copied frames, export-manifest.json and preservation.json to
art/army-expansion-infantry/warden-metal/.
Standard library + ImageMagick + the accepted review helpers (imported unchanged). Ownership colours
use the offline HSV mask helper, not PlayerColorShift. Offline review art only.
"""
from pathlib import Path
import argparse
import json
import shutil
import tempfile

import review_emplacement as r
import review_infantry_sizing as sizing

MOD = r.MOD
ART = MOD/'art/army-expansion-infantry/warden-metal'
ACCEPTED = MOD/'art/army-expansion-infantry/warden-roster/frames'   # accepted ceramic look
SOURCES = MOD/'art/source/army-expansion-infantry/warden-metal'
UNITS = ('trooper', 'breacher', 'engineer')
TITLES = {'trooper': 'Line Trooper', 'breacher': 'Coil Breacher', 'engineer': 'Foundry Engineer'}
FRAME = 80
SPRITES = [f'{u}/rest/{f}.png' for u in UNITS for f in range(8)] + \
          [f'{u}/probe/{p}.png' for u in UNITS for p in ('stride-2', 'stride-0', 'lying-0')]
PRESENTATION = {f'{u}/{n}': s for u in UNITS for n, s in (('hero.png', 640), ('turn/0.png', 480),
                                                          ('turn/2.png', 480), ('turn/4.png', 480))}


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
    for u in UNITS:
        if receipt['sources'][u] != r.sha(SOURCES/f'{u}.blend'):
            raise ValueError('Reviewed source changed since rendering: '+u)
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
    for u in UNITS:
        if len({data[f'{u}/rest/{f}.png'] for f in range(8)}) != 8:
            raise ValueError(u+': rest directions are not all distinct')
    alpha_same = [n for n in SPRITES if r.rgba(ACCEPTED/n, FRAME)[0][3::4] == data[n][3::4]]
    if len(alpha_same) != len(SPRITES):
        raise ValueError('Silhouettes differ from the accepted ceramic frames: '
                         + ', '.join(sorted(set(SPRITES)-set(alpha_same))))
    rest = {u: {f: data[f'{u}/rest/{f}.png'] for f in range(8)} for u in UNITS}
    for f in range(8):
        if len({rest[u][f] for u in UNITS}) != 3:
            raise ValueError(f'Two units render identically at facing {f}')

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
    anchor = receipt['anchor_px']
    heights = {u: frames[f'{u}/rest/0.png']['alpha_bounds'][3]-frames[f'{u}/rest/0.png']['alpha_bounds'][1]
               for u in UNITS}
    reference_inputs = {'art/environment/ground.png': r.sha(MOD/'art/environment/ground.png')}
    products = []
    with tempfile.TemporaryDirectory(prefix='warden-roster-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp/f'ground-{index}.png'
            r.run('magick', MOD/'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)

        def sprite(name, rgb=r.COLORS['red'], key='s'):
            d, _ = r.recolor(data[name], rgb)
            p = tmp/f'{key}.png'
            r.write_png(p, d, FRAME)
            r.run('magick', p, '-filter', 'Lanczos', '-resize', '50%', p)
            return p

        def big(name, key='b', outline=False):
            d, _ = r.recolor(data[name], r.COLORS['red'])
            p = tmp/f'{key}.png'
            r.write_png(p, d, FRAME)
            extra = ['-fill', 'none', '-stroke', '#8a9396', '-draw', 'rectangle 0,0 79,79'] if outline else []
            r.run('magick', '-size', '80x80', 'xc:#3a4142', p, '-compose', 'over', '-composite', *extra, p)
            return p

        compare = ART/'ceramic-vs-metal.png'
        r.label_canvas(compare, 40+3*300, 560, 'KILN WARDENS / CERAMIC (ACCEPTED SHAPES) VS METAL',
                       'Top: hero renders, ceramic above metal. Bottom: native scale 0.5 on ash, ceramic then metal')
        strip = tmp/'cmp.png'
        r.run('magick', '-size', f'{3*300}x70', 'tile:'+str(tiles[0]), strip)
        for i, u in enumerate(UNITS):
            for row, src in enumerate((ACCEPTED/f'{u}/hero.png', args.render_dir/f'{u}/hero.png')):
                p = tmp/'cmp-hero.png'
                r.run('magick', src, '-resize', '200x200', p)
                r.paste(compare, p, 20+i*300+row*95, 80+row*170)
            r.note(compare, TITLES[u], 60+i*300, 470, 13)
            old = tmp/'old.png'
            d, _ = r.recolor(r.rgba(ACCEPTED/f'{u}/rest/1.png', FRAME)[0], r.COLORS['red'])
            r.write_png(old, d, FRAME)
            r.run('magick', old, '-filter', 'Lanczos', '-resize', '50%', old)
            r.paste(strip, old, 80+i*300, 14)
            r.paste(strip, sprite(f'{u}/rest/1.png'), 150+i*300, 14)
        r.paste(compare, strip, 20, 485)
        products.append(compare)

        for u in UNITS:
            sheet = ART/f'{u}-hero-turnaround.png'
            r.label_canvas(sheet, 40+640+3*330, 760, f'{TITLES[u].upper()} / KILN WARDEN',
                           'Hero and turnaround (front, side, back) - red presentation ownership - offline')
            r.paste(sheet, args.render_dir/f'{u}/hero.png', 20, 80)
            for i, f in enumerate((0, 2, 4)):
                p = tmp/'turn.png'
                r.run('magick', args.render_dir/f'{u}/turn/{f}.png', '-resize', '320x320', p)
                r.paste(sheet, p, 680+i*330, 230)
                r.note(sheet, ('front', 'side', 'back')[i], 690+i*330, 560, 14)
            products.append(sheet)

        line = ART/'roster-lineup.png'
        r.label_canvas(line, 40+3*420, 560, 'KILN WARDENS / ROSTER LINE-UP',
                       'Line Trooper, Coil Breacher, Foundry Engineer - 3/4 front presentation renders')
        for i, u in enumerate(UNITS):
            p = tmp/'line.png'
            r.run('magick', args.render_dir/f'{u}/hero.png', '-resize', '420x420', p)
            r.paste(line, p, 20+i*420, 90)
            r.note(line, TITLES[u], 150+i*420, 520, 16)
        products.append(line)

        silhouettes = ART/'native-silhouettes.png'
        r.label_canvas(silhouettes, 40+8*90, 420, 'KILN WARDENS (METAL) / SILHOUETTE CHECK',
                       'Alpha only, 80 px frame at 1x, all 8 directions - each unit must be told apart by shape alone')
        for row, u in enumerate(UNITS):
            r.note(silhouettes, TITLES[u], 25, 90+row*112, 12)
            for f in range(8):
                p = tmp/'sil.png'
                r.write_png(p, data[f'{u}/rest/{f}.png'], FRAME)
                r.run('magick', p, '-alpha', 'extract', '-negate', '-fill', '#c9cdc8', '-opaque', 'white', p)
                r.paste(silhouettes, p, 25+f*90, 110+row*112)
        products.append(silhouettes)

        roster = ART/'native-roster-comparison.png'
        r.label_canvas(roster, 900, 300, 'KILN WARDENS / BESIDE THE CURRENT ROSTER',
                       'Native scale 0.5, aligned on the ground anchor, on ash - offline composite')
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
        for u in UNITS:
            r.paste(strip, sprite(f'{u}/rest/1.png'), x, round(150-anchor[u][1]/2))
            r.note(roster, TITLES[u].split()[-1], 5+x, 96, 12)
            x += 75
        r.paste(roster, strip, 20, 105)
        products.append(roster)

        directions = ART/'native-directions.png'
        r.label_canvas(directions, 40+8*90, 90+3*160, 'KILN WARDENS / 8 DIRECTIONS',
                       'Each unit: native scale 0.5 on ash, then the 80 px frame at 1x for reading')
        for row, u in enumerate(UNITS):
            y = 80+row*160
            r.note(directions, TITLES[u], 25, y+5, 12)
            top = tmp/'dir.png'
            r.run('magick', '-size', f'{8*90}x50', 'tile:'+str(tiles[0]), top)
            for f in range(8):
                r.paste(top, sprite(f'{u}/rest/{f}.png'), 25+f*90, 2)
                r.paste(directions, big(f'{u}/rest/{f}.png'), 25+f*90, y+72)
            r.paste(directions, top, 20, y+18)
        products.append(directions)

        ownership = ART/'native-ownership.png'
        r.label_canvas(ownership, 700, 100+3*125, 'KILN WARDENS / OWNERSHIP',
                       'Offline HSV recolour (not PlayerColorShift) - two directions per unit, ash and concrete')
        for col, (color, rgb) in enumerate(r.COLORS.items()):
            r.note(ownership, color, 30+col*165, 72, 12)
            for row, u in enumerate(UNITS):
                cell, left, right = tmp/'cell.png', tmp/'left.png', tmp/'right.png'
                r.run('magick', '-size', '70x110', 'tile:'+str(tiles[0]), left)
                r.run('magick', '-size', '70x110', 'tile:'+str(tiles[1]), right)
                r.run('magick', left, right, '+append', cell)
                for x0, f in ((15, 1), (85, 6)):
                    r.paste(cell, sprite(f'{u}/rest/{f}.png', rgb, key='own'), x0, 30)
                r.paste(ownership, cell, 25+col*165, 90+row*125)
        products.append(ownership)

        probes = ART/'fit-probes.png'
        r.label_canvas(probes, 40+4*170, 100+3*195, 'KILN WARDENS / 80 PX FIT PROBES',
                       'Placeholder poses for the widest animation extents, frame outlined - every frame keeps 2 px')
        for row, u in enumerate(UNITS):
            r.note(probes, TITLES[u], 25, 76+row*195, 12)
            for i, name in enumerate((f'{u}/rest/1.png', f'{u}/probe/stride-2.png', f'{u}/probe/stride-0.png',
                                      f'{u}/probe/lying-0.png')):
                p = big(name, 'probe', True)
                r.run('magick', p, '-filter', 'point', '-resize', '200%', p)
                r.paste(probes, p, 20+i*170, 98+row*195)
        products.append(probes)

    changed = sizing.compare(args.baseline)
    (ART/'preservation.json').write_text(json.dumps({'baseline': str(args.baseline),
                                                      'scope': 'git-tracked files under mods/pvphit',
                                                      'preexisting_files_changed': changed}, indent=2)+'\n')
    manifest = {'status': 'Kiln Warden metal (gunmetal + brass) revision of all three Wardens; not wired into the live mod',
                'decisions': 'Kiln Warden style, 80x80 frame at scale 0.5, real rig (owner, 2026-12-03); '
                             'Trooper and roster looks accepted, then gunmetal + brass requested (owner, 2026-12-03)',
                'sources': {u: str((SOURCES/f'{u}.blend').relative_to(MOD)) for u in UNITS},
                'source_sha256': receipt['sources'], 'blender': receipt['blender'],
                'renderer_scripts': receipt['scripts'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_infantry_warden_metal.py',
                                   'review_infantry_sizing.py', 'review_emplacement.py')},
                'render': {k: receipt[k] for k in ('frame', 'supersample', 'samples', 'ortho_scale', 'camera_target_z')},
                'anchor_px': anchor, 'standing_height_px': heights,
                'alpha_identical_to_accepted_ceramic': alpha_same, 'frames': frames,
                'saved_source_samples_reproduced': reproduced, 'reference_inputs': reference_inputs,
                'products': {p.name: r.sha(p) for p in products}, 'preexisting_files_changed': changed,
                'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False}
    (ART/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps({'sprites': len(SPRITES), 'presentation': len(PRESENTATION), 'reproduced': len(reproduced),
                      'alpha_identical': len(alpha_same), 'standing_height_px': heights,
                      'probe_bounds': {n: frames[n]['alpha_bounds'] for n in SPRITES if '/probe/' in n
                                       and not n.startswith('trooper')},
                      'changed_preexisting': changed}))
    if changed:
        raise SystemExit('Pre-existing files changed: '+', '.join(changed))


if __name__ == '__main__':
    main()
