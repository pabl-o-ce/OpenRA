"""Validate the saved-source v2 (gothic detail) Flak Stack and Lift Deck renders.

Runs the accepted, unchanged tools/review_flak.py and tools/review_liftdeck.py with
their module globals pointed at the v2 art/source paths and the v2 renderer set (the
v1 receipts list RENDERERS, which flak_v2.py / liftdeck_v2.py extend with the v2
scripts). Those check receipts, source and renderer hashes, byte-identical saved-source
reproductions outside the art directories, alpha margins, ownership masks, damage
states and the preservation baseline, and write their boards into the v2 folders.
Then this script requires each v2 ownership mask to exceed v1's and composes a
three-building v1-versus-v2 board (Muster from Phase A included). Offline only.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import review_emplacement as r  # noqa: E402

MOD = r.MOD
V2 = MOD / 'art/army-expansion-v2'
V2_SOURCE = MOD / 'art/source/army-expansion-v2'
V1 = MOD / 'art/army-expansion'
V2_SCRIPTS = ('army_gothic_parts.py', 'army_gothic_parts_b.py')
ASSETS = {
    'flak': {'reviewer': 'review_flak.py', 'wrapper': 'flak_v2.py',
             'frame': 'frames/intact/04.png', 'hero': 'heroes/intact/28.png'},
    'liftdeck': {'reviewer': 'review_liftdeck.py', 'wrapper': 'liftdeck_v2.py',
                 'frame': 'intact/00.png', 'hero': 'hero.png'},
}
MUSTER = {'frame': 'muster/intact/00.png', 'hero': 'muster/hero.png'}


def run_reviewer(name, verification, baseline):
    spec = ASSETS[name]
    loaded = importlib.util.spec_from_file_location(f'{spec["reviewer"][:-3]}_v2', HERE / spec['reviewer'])
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    module.ART = V2 / name
    module.SOURCE = V2_SOURCE / f'{name}.blend'
    module.RENDERERS = tuple(module.RENDERERS) + (spec['wrapper'],) + V2_SCRIPTS
    sys.argv = [sys.argv[0], '--verification-dir', str(verification), '--baseline', str(baseline)]
    module.main()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--flak-verification-dir', type=Path, required=True)
    parser.add_argument('--liftdeck-verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    run_reviewer('flak', args.flak_verification_dir, args.baseline)
    run_reviewer('liftdeck', args.liftdeck_verification_dir, args.baseline)

    rows = [('muster', V1 / MUSTER['frame'], V2 / MUSTER['frame'], V1 / MUSTER['hero'], V2 / MUSTER['hero'])]
    rows += [(n, V1 / n / s['frame'], V2 / n / s['frame'], V1 / n / s['hero'], V2 / n / s['hero'])
             for n, s in ASSETS.items()]
    masks, inputs = {}, {}
    with tempfile.TemporaryDirectory(prefix='army-v2-b-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp / f'ground-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)
        board = V2 / 'v1-v2-buildings.png'
        r.label_canvas(board, 1180, 90 + 3 * 330, 'ARMY EXPANSION BUILDINGS / V1 ACCEPTED vs V2 GOTHIC DETAIL',
                       'Offline composites - native 128px on ash and concrete (red ownership) - heroes at right')
        for row, (name, v1_frame, v2_frame, v1_hero, v2_hero) in enumerate(rows):
            y = 80 + row * 330
            for col, (label, frame, hero) in enumerate((('v1 accepted', v1_frame, v1_hero),
                                                         ('v2 detail', v2_frame, v2_hero))):
                inputs[str(frame.relative_to(MOD))] = r.sha(frame)
                inputs[str(hero.relative_to(MOD))] = r.sha(hero)
                data, _ = r.rgba(frame, 256)
                recolored, mask = r.recolor(data, r.COLORS['red'])
                masks[f'{name}/{label}'] = mask
                sample = tmp / 'sample.png'
                r.write_png(sample, recolored, 256)
                r.run('magick', sample, '-resize', '50%', sample)
                for k, tile in enumerate(tiles):
                    cell = tmp / 'cell.png'
                    r.run('magick', '-size', '130x142', 'tile:' + str(tile), cell)
                    r.paste(cell, sample, 1, 7)
                    r.paste(board, cell, 20 + col * 280 + k * 132, y)
                r.note(board, f'{name} / {label}', 24 + col * 280, y + 158, 13)
                h = tmp / 'hero.png'
                r.run('magick', hero, '-trim', '+repage', '-resize', '290x290', '-gravity', 'center',
                      '-background', 'none', '-extent', '295x300', h)
                r.paste(board, h, 580 + col * 300, y - 10)
            if masks[f'{name}/v2 detail'] <= masks[f'{name}/v1 accepted']:
                raise ValueError('v2 ownership mask is not larger than v1: ' + name)

    summary = {'status': 'offline v2 gothic-detail candidates beside accepted v1; v1 unchanged',
               'ownership_mask_pixels': masks, 'board_inputs': inputs,
               'review_scripts': {n: r.sha(HERE / n) for n in ('review_army_v2_b.py', 'review_flak.py',
                                                               'review_liftdeck.py', 'review_emplacement.py',
                                                               'provenance.py')},
               'products': {board.name: r.sha(board)}}
    (V2 / 'phase-b-review.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({'ownership_mask_pixels': masks, 'products': [board.name]}))


if __name__ == '__main__':
    main()
