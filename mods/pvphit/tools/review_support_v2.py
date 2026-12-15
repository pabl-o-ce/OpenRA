"""Validate the saved-source v2 (gothic detail) Refit Gantry and Induction Laboratory
renders and compose offline v1-versus-v2 review boards.

The accepted tools/review_directorate_expansion.py is hard-wired to all four v1
expansion models (24 renders, vehicle directions), so this reviewer performs the same
checks for the two v2 buildings with the same unchanged review_emplacement helpers:
- the receipt (complete batch, expected frame set, source and renderer hashes)
- v2-status.json sidecars in the review and reproduction directories (v2 scripts
  through provenance.accepted, receipt hash, sources)
- a byte-identical (decoded RGBA) fresh saved-source reproduction outside the art
- a distinct damaged state, and an ownership mask at least as large as v1's
- the preservation baseline (every baselined file unchanged)
Then it writes design, native-ownership, native-damage and v1-v2 boards plus
export-manifest.json into the v2 art directory. Offline only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import provenance  # noqa: E402
import review_emplacement as r  # noqa: E402

MOD = r.MOD
ART = MOD / 'art/directorate-expansion-v2'
SOURCE = MOD / 'art/source/directorate-expansion-v2'
V1_ART = MOD / 'art/directorate-expansion'
NAMES = ('refit', 'laboratory')
TITLES = {'refit': 'Refit Gantry', 'laboratory': 'Induction Laboratory'}
MOTIFS = {'refit': 'Forge cloister: pier towers, arched rail trusses, banners, kiln gable',
          'laboratory': 'Coil sanctum: chapel gable and spire, tower skyline, capped shield fins'}
V2_SCRIPTS = ('support_v2.py', 'army_gothic_parts.py', 'army_gothic_parts_b.py')
RENDERER = ('directorate_expansion_visuals.py', 'refine_visuals.py')


def check_receipt(directory, expected, total):
    receipt = json.loads((directory / 'render-status.json').read_text())
    if receipt['running'] or receipt['error'] or receipt['done'] != receipt['total'] or receipt['total'] != total:
        raise ValueError('Incomplete render batch: ' + str(directory))
    if set(receipt['outputs']) != expected:
        raise ValueError('Unexpected frame set: ' + str(directory))
    if set(receipt['sources']) != set(NAMES):
        raise ValueError('Unexpected source set: ' + str(directory))
    for name, digest in receipt['sources'].items():
        if r.sha(SOURCE / (name + '.blend')) != digest:
            raise ValueError('Source changed: ' + name)
    if set(receipt['scripts']) != set(RENDERER):
        raise ValueError('Unexpected renderer set')
    for name, digest in receipt['scripts'].items():
        if r.sha(HERE / name) != digest:
            raise ValueError('Renderer dependency changed: ' + name)
    return receipt


def check_sidecar(directory):
    doc = json.loads((directory / 'v2-status.json').read_text())
    if r.sha(directory / 'render-status.json') != doc['render_status_sha256']:
        raise ValueError('Render receipt changed after the v2 sidecar: ' + str(directory))
    if set(doc['v2_scripts']) != set(V2_SCRIPTS):
        raise ValueError('Unexpected v2 script set: ' + repr(sorted(doc['v2_scripts'])))
    for name, digest in doc['v2_scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('v2 script changed: ' + name)
    if doc['host_renderer_sha256'] != r.sha(HERE / doc['host_renderer']):
        raise ValueError('Host renderer changed')
    for name, digest in doc['sources'].items():
        if r.sha(SOURCE / (name + '.blend')) != digest:
            raise ValueError('v2 source changed: ' + name)
    return doc


def check_baseline(path):
    base = json.loads(path.read_text())
    changed = [p for p, digest in base['files'].items()
               if not (MOD / p).exists() or r.sha(MOD / p) != digest]
    if changed:
        raise ValueError('Preserved files changed: ' + ', '.join(changed[:20]))
    return len(base['files'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    verification = r.isolated_verification(args.verification_dir, ART)
    review_set = {f'{n}/{s}/00.png' for n in NAMES for s in ('intact', 'damaged')} | {f'{n}/hero.png' for n in NAMES}
    receipt = check_receipt(ART, review_set, 6)
    verify = check_receipt(verification, {f'{n}/{s}/00.png' for n in NAMES for s in ('intact', 'damaged')}, 4)
    if any(verify[k] != receipt[k] for k in ('sources', 'scripts')):
        raise ValueError('Verification inputs differ')
    review_doc, verify_doc = check_sidecar(ART), check_sidecar(verification)
    if review_doc['v2_scripts'] != verify_doc['v2_scripts'] or review_doc['sources'] != verify_doc['sources']:
        raise ValueError('Verification v2 inputs differ')

    decoded, frames, masks = {}, {}, {}
    for name in sorted(review_set):
        size = 640 if name.endswith('hero.png') else 256
        data, bounds = r.rgba(ART / name, size)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'size': size, 'alpha_bounds': bounds}
        if not name.endswith('hero.png'):
            masks[name] = r.recolor(data, r.COLORS['red'])[1]
    for name in NAMES:
        if decoded[f'{name}/intact/00.png'] == decoded[f'{name}/damaged/00.png']:
            raise ValueError('Missing building damage state: ' + name)
        v1_mask = r.recolor(r.rgba(V1_ART / name / 'intact/00.png', 256)[0], r.COLORS['red'])[1]
        masks[f'{name}/v1-intact'] = v1_mask
        if masks[f'{name}/intact/00.png'] < v1_mask:
            raise ValueError(f'v2 ownership mask smaller than v1: {name}')
    reproduced = []
    for name in verify['outputs']:
        if r.rgba(verification / name, 256)[0] != decoded[name]:
            raise ValueError('Saved-source render differs: ' + name)
        reproduced.append(name)
    preserved = check_baseline(args.baseline)

    with tempfile.TemporaryDirectory(prefix='support-v2-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp / f'ground-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)

        def native(path, color=r.COLORS['red']):
            data, _ = r.recolor(r.rgba(path, 256)[0], color)
            p = tmp / 'native.png'
            r.write_png(p, data, 256)
            r.run('magick', p, '-resize', '50%', p)
            return p

        def cell(sample):
            out = tmp / 'cell.png'
            left, right = tmp / 'left.png', tmp / 'right.png'
            r.run('magick', '-size', '130x142', 'tile:' + str(tiles[0]), left)
            r.run('magick', '-size', '130x142', 'tile:' + str(tiles[1]), right)
            r.run('magick', left, right, '+append', out)
            for x in (0, 130):
                r.paste(out, sample, x + 1, 7)
            return out

        design = ART / 'design-review.png'
        r.label_canvas(design, 1160, 560, 'KILN DIRECTORATE / SUPPORT BUILDINGS V2 GOTHIC DETAIL',
                       'Offline candidates beside accepted v1 - original Kiln Directorate motifs only')
        for col, name in enumerate(NAMES):
            p = tmp / (name + '-hero.png')
            r.run('magick', ART / name / 'hero.png', '-trim', '+repage', '-resize', '510x380',
                  '-gravity', 'center', '-background', 'none', '-extent', '550x400', p)
            r.paste(design, p, 15 + col * 575, 75)
            r.note(design, TITLES[name], 30 + col * 575, 486, 21)
            r.note(design, MOTIFS[name], 30 + col * 575, 511, 13)

        ownership = ART / 'native-ownership.png'
        r.label_canvas(ownership, 1120, 480, 'NATIVE GAMEPLAY SIZE / OWNERSHIP AND GROUND',
                       'Offline composites at scale 0.5 - ash left / concrete right - in-game integration pending')
        for row, name in enumerate(NAMES):
            r.note(ownership, TITLES[name], 20, 87 + row * 196, 17)
            for col, (color, rgb) in enumerate(r.COLORS.items()):
                r.paste(ownership, cell(native(ART / name / 'intact/00.png', rgb)), 20 + col * 275, 99 + row * 196)
                r.note(ownership, color, 24 + col * 275, 259 + row * 196, 13)

        damage = ART / 'native-damage.png'
        r.label_canvas(damage, 840, 280, 'BUILDING DAMAGE / NATIVE GAMEPLAY SIZE',
                       'Intact and damaged v2 - broken pinnacle and torn banner / broken finial and scorched banner')
        for col, (name, state) in enumerate((('refit', 'intact'), ('refit', 'damaged'),
                                             ('laboratory', 'intact'), ('laboratory', 'damaged'))):
            r.paste(damage, native(ART / name / f'{state}/00.png'), 36 + col * 205, 86)
            r.note(damage, ('Refit' if name == 'refit' else 'Laboratory') + ' / ' + state, 24 + col * 205, 252, 13)

        board = ART / 'v1-v2-support.png'
        r.label_canvas(board, 1180, 760, 'SUPPORT BUILDINGS / V1 ACCEPTED vs V2 GOTHIC DETAIL',
                       'Offline composites - native 128px on ash and concrete (red ownership) - 640px heroes below')
        for i, name in enumerate(NAMES):
            for j, (label, art) in enumerate((('v1 accepted', V1_ART), ('v2 detail', ART))):
                sample = native(art / name / 'intact/00.png')
                for k, tile in enumerate(tiles):
                    c = tmp / 'single.png'
                    r.run('magick', '-size', '130x142', 'tile:' + str(tile), c)
                    r.paste(c, sample, 1, 7)
                    r.paste(board, c, 20 + i * 580 + j * 280 + k * 132, 80)
                r.note(board, f'{TITLES[name]} / {label}', 24 + i * 580 + j * 280, 236, 13)
                hero = tmp / 'hero.png'
                r.run('magick', art / name / 'hero.png', '-trim', '+repage', '-resize', '270x270',
                      '-gravity', 'center', '-background', 'none', '-extent', '272x400', hero)
                r.paste(board, hero, 20 + i * 580 + j * 280, 270)

    products = [design, ownership, damage, board]
    manifest = {'status': 'offline v2 gothic-detail candidates beside accepted v1; not wired into the live mod',
                'assets': {name: {'title': TITLES[name], 'motif': MOTIFS[name],
                                  'source': str((SOURCE / (name + '.blend')).relative_to(MOD)),
                                  'source_sha256': receipt['sources'][name], 'frame_size': [256, 256],
                                  'scale': .5, 'offset': [0, -14], 'camera_ortho_scale': 9.8} for name in NAMES},
                'renderer_scripts': receipt['scripts'], 'v2_scripts': review_doc['v2_scripts'],
                'review_scripts': {n: r.sha(HERE / n) for n in ('review_support_v2.py', 'review_emplacement.py',
                                                                 'provenance.py')},
                'v1_reference_frames': {str((V1_ART / n / f).relative_to(MOD)): r.sha(V1_ART / n / f)
                                        for n in NAMES for f in ('intact/00.png', 'hero.png')},
                'frames': frames, 'ownership_mask_pixels': masks,
                'saved_source_samples_reproduced': reproduced, 'preserved_files': preserved,
                'products': {p.name: r.sha(p) for p in products}, 'runtime_changed': False,
                'in_game_verified': False}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'review_renders': len(frames), 'reproduced': len(reproduced), 'preserved_files': preserved,
                      'ownership_mask_pixels': masks, 'products': [p.name for p in products]}))


if __name__ == '__main__':
    main()
