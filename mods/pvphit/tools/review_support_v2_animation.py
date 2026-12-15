"""Validate the saved-source v2 (gothic detail) Refit Gantry and Induction Laboratory
animations.

Runs the accepted, unchanged reviewers review_refit_animation.py and
review_laboratory_animation.py with their module globals pointed at the v2 animated
sources, the accepted v2 static sources and the accepted v2 static art. They check
receipts and source/static/script hashes, 77 frames byte-identical to a fresh
saved-source reproduction outside the art, alpha margins and ownership masks, rest
endpoints, the weld (steps 7-10) and field (steps 1-10) effect steps, damage,
construction and the preservation baseline, and write their boards and native GIFs
into the v2 animation folders.

The host animation tools hash only themselves, so this script also checks the
v2-status.json sidecars (review and reproduction) through provenance.accepted. Then it
composes native-size v1-versus-v2 GIFs per building: the 16-step active cycle and the
12-step construction. Offline only.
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
V1 = MOD / 'art/directorate-expansion-animation'
V2 = MOD / 'art/directorate-expansion-v2-animation'
SRC = MOD / 'art/source/directorate-expansion-v2'
STATIC_ART = MOD / 'art/directorate-expansion-v2'
NAMES = ('refit', 'laboratory')
CYCLES = {'active': (16, 8), 'make': (12, 16)}  # layer: (steps, GIF delay in 1/100 s)
# Owner 2026-12-15: the Lab v2 motion was too weak; it is rendered through the stronger
# wrapper (which loads laboratory_v2_animation.py unchanged), so its sidecar lists it too.
STRONGER = {'laboratory': {'laboratory_v2_strong_animation.py'}}


def load(name):
    spec = importlib.util.spec_from_file_location(name + '_v2', HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_sidecar(directory, name):
    doc = json.loads((directory / 'v2-status.json').read_text())
    if r.sha(directory / 'render-status.json') != doc['render_status_sha256']:
        raise ValueError('Receipt changed after the v2 sidecar: ' + str(directory))
    if doc['animated_source_sha256'] != r.sha(SRC / f'{name}-animated.blend') \
            or doc['static_source_sha256'] != r.sha(SRC / f'{name}.blend'):
        raise ValueError('v2 source changed: ' + name)
    expected = {f'{name}_v2_animation.py', f'{name}_animation.py', 'support_v2.py',
                'army_gothic_parts.py', 'army_gothic_parts_b.py'} | STRONGER.get(name, set())
    if set(doc['v2_scripts']) != expected:
        raise ValueError('Unexpected v2 script set: ' + name)
    for script, digest in doc['v2_scripts'].items():
        if not provenance.accepted(script, digest):
            raise ValueError('v2 script changed: ' + script)
    return doc


def run(name, verification, baseline):
    module = load(f'review_{name}_animation')
    module.ART = V2 / name
    module.SOURCE = SRC / f'{name}-animated.blend'
    module.STATIC = SRC / f'{name}.blend'
    module.STATIC_ART = STATIC_ART / name
    sys.argv = [sys.argv[0], '--art', str(V2 / name), '--verification-dir', str(verification),
                '--baseline', str(baseline)]
    module.main()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in NAMES:
        parser.add_argument(f'--{name}-verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    sidecars = {}
    for name in NAMES:
        verification = r.isolated_verification(getattr(args, f'{name}_verification_dir'), V2 / name)
        review, repro = check_sidecar(V2 / name, name), check_sidecar(verification, name)
        if review['v2_scripts'] != repro['v2_scripts']:
            raise ValueError('Reproduction v2 scripts differ: ' + name)
        sidecars[name] = {'v2_scripts': review['v2_scripts'], 'make_groups_added': review['make_groups_added']}
        run(name, verification, args.baseline)

    products, inputs = {}, {}
    with tempfile.TemporaryDirectory(prefix='support-v2-anim-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp / f'ground-{index}.png'
            r.run('magick', MOD / 'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)
        cells = []
        for k, tile in enumerate(tiles):
            cell = tmp / f'cell-{k}.png'
            r.run('magick', '-size', '264x150', 'tile:' + str(tile), cell)
            cells.append(cell)
        for name in NAMES:
            for layer, (steps, delay) in CYCLES.items():
                stills = []
                for k in range(steps):
                    rows = []
                    for c, cell in enumerate(cells):
                        frame = tmp / f'{name}-{layer}-{k:02d}-{c}.png'
                        r.run('cp', cell, frame)
                        for x, root in ((4, V1), (136, V2)):
                            path = root / name / f'frames/{layer}/00/{k:02d}.png'
                            inputs.setdefault(str(path.relative_to(MOD)), r.sha(path))
                            data, _ = r.rgba(path, 256)
                            try:
                                recolored = r.recolor(data, r.COLORS['red'])[0]
                            except ValueError:  # early construction precedes the ownership panels
                                recolored = data
                            sample = tmp / 'sample.png'
                            r.write_png(sample, recolored, 256)
                            r.run('magick', sample, '-resize', '50%', sample)
                            r.paste(frame, sample, x - 4, 11)
                        r.note(frame, 'v1', 8, 144, 11)
                        r.note(frame, 'v2', 140, 144, 11)
                        rows.append(frame)
                    still = tmp / f'{name}-{layer}-{k:02d}.png'
                    r.run('magick', *rows, '+append', still)
                    stills.append(still)
                gif = V2 / f'native-v1-v2-{name}-{layer}.gif'
                r.run('magick', '-delay', str(delay), '-loop', '0', *stills, gif)
                products[gif.name] = r.sha(gif)

    summary = {'status': 'offline v2 gothic-detail animation candidates beside accepted v1; v1 unchanged',
               'motion': ('Refit: accepted v1 motion; v2 parts join construction only (owner decision 2026-12-03). '
                          'Laboratory: stronger motion via laboratory_v2_strong_animation.py (owner 2026-12-15).'),
               'sidecars': sidecars, 'v1_frames_compared': inputs, 'products': products,
               'review_scripts': {n: r.sha(HERE / n) for n in (
                   'review_support_v2_animation.py', 'review_refit_animation.py',
                   'review_laboratory_animation.py', 'review_emplacement.py', 'provenance.py')}}
    (V2 / 'phase-b-review.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({'sidecars': list(sidecars), 'products': list(products)}))


if __name__ == '__main__':
    main()
