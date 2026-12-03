"""Validate the saved-source v2 (gothic detail) army-expansion building renders.

Runs the accepted, unchanged tools/review_army_buildings.py with its module globals
pointed at the v2 art and source directories. That checks the receipt, source and
renderer hashes, a byte-identical fresh saved-source reproduction outside the art
directory, alpha margins, ownership masks, a distinct damaged state and the
preservation baseline, and writes its boards into the v2 art directory. Then this
script:
- checks v2-status.json in the review and reproduction directories (the v2 detail
  scripts are not in the accepted renderer's receipt, so they are hashed here)
- requires the v2 ownership mask to be larger than v1's
- composes a v1-versus-v2 board (native size on ash and concrete, plus heroes)
Offline only.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import provenance  # noqa: E402
import review_emplacement as r  # noqa: E402

MOD = r.MOD
ART = MOD / 'art/army-expansion-v2'
SOURCE = MOD / 'art/source/army-expansion-v2'
V1_ART = MOD / 'art/army-expansion'
NAMES = ('muster',)
V2_SCRIPTS = {'muster': ('muster_v2.py', 'army_gothic_parts.py')}


def load_reviewer():
    spec = importlib.util.spec_from_file_location('review_army_buildings_v2', HERE / 'review_army_buildings.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ART, module.SOURCE, module.NAMES = ART, SOURCE, NAMES
    return module


def check_sidecar(directory, receipt_required=True):
    doc = json.loads((directory / 'v2-status.json').read_text())
    if r.sha(directory / 'render-status.json') != doc['render_status_sha256']:
        raise ValueError('Render receipt changed after the v2 sidecar: ' + str(directory))
    expected = {n for name in NAMES for n in V2_SCRIPTS[name]}
    if set(doc['v2_scripts']) != expected:
        raise ValueError('Unexpected v2 script set: ' + repr(sorted(doc['v2_scripts'])))
    for name, digest in doc['v2_scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('v2 script changed: ' + name)
    for name, digest in doc['sources'].items():
        if r.sha(SOURCE / (name + '.blend')) != digest:
            raise ValueError('v2 source changed: ' + name)
    return doc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    verification = r.isolated_verification(args.verification_dir, ART)
    review_doc = check_sidecar(ART)
    verify_doc = check_sidecar(verification)
    if review_doc['v2_scripts'] != verify_doc['v2_scripts'] or review_doc['sources'] != verify_doc['sources']:
        raise ValueError('Verification v2 inputs differ')

    reviewer = load_reviewer()
    sys.argv = [sys.argv[0], '--verification-dir', str(verification), '--baseline', str(args.baseline)]
    reviewer.main()

    masks = {}
    with tempfile.TemporaryDirectory(prefix='army-v2-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp / f'ground-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)
        board = ART / 'v1-v2-comparison.png'
        width = 40 + 560 * len(NAMES)
        r.label_canvas(board, max(width, 1180), 760, 'ARMY EXPANSION / V1 ACCEPTED vs V2 GOTHIC DETAIL',
                       'Offline composites - native 128px on ash and concrete (red ownership) - 640px heroes below')
        for i, name in enumerate(NAMES):
            for j, (label, art) in enumerate((('v1 accepted', V1_ART), ('v2 detail', ART))):
                data, _ = r.rgba(art / name / 'intact/00.png', 256)
                recolored, mask = r.recolor(data, r.COLORS['red'])
                masks[f'{name}/{label}'] = mask
                sample = tmp / 'sample.png'
                r.write_png(sample, recolored, 256)
                r.run('magick', sample, '-resize', '50%', sample)
                for k, tile in enumerate(tiles):
                    cell = tmp / 'cell.png'
                    r.run('magick', '-size', '130x142', 'tile:' + str(tile), cell)
                    r.paste(cell, sample, 1, 7)
                    r.paste(board, cell, 20 + i * 560 + j * 280 + k * 132, 80)
                r.note(board, f'{name} / {label}', 24 + i * 560 + j * 280, 236, 13)
                hero = tmp / 'hero.png'
                r.run('magick', art / name / 'hero.png', '-trim', '+repage', '-resize', '270x270',
                      '-gravity', 'center', '-background', 'none', '-extent', '272x400', hero)
                r.paste(board, hero, 20 + i * 560 + j * 280, 270)
            if masks[f'{name}/v2 detail'] <= masks[f'{name}/v1 accepted']:
                raise ValueError('v2 ownership mask is not larger than v1: ' + name)

    manifest_path = ART / 'export-manifest.json'
    manifest = json.loads(manifest_path.read_text())
    manifest['v2'] = {'status': 'offline v2 gothic-detail candidate beside accepted v1; v1 unchanged',
                      'v2_scripts': review_doc['v2_scripts'], 'host_renderer': review_doc['host_renderer'],
                      'v1_vs_v2_ownership_mask_pixels': masks,
                      'review_scripts': {n: r.sha(HERE / n) for n in ('review_army_v2.py', 'review_army_buildings.py',
                                                                       'review_emplacement.py', 'provenance.py')},
                      'v1_reference_frames': {str((V1_ART / n / f).relative_to(MOD)): r.sha(V1_ART / n / f)
                                              for n in NAMES for f in ('intact/00.png', 'hero.png')},
                      'products': {board.name: r.sha(board)}}
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'v2_sidecars': 2, 'ownership_mask_pixels': masks, 'products': [board.name]}))


if __name__ == '__main__':
    main()
