"""Validate the saved-source v2 (gothic detail) building animations.

Runs the accepted, unchanged animation reviewers - review_muster_animation.py,
review_liftdeck_animation.py and review_flak_animation.py - with their module globals
pointed at the v2 animated sources, the accepted v2 static sources and static art, and
(for the Flak) the v2 renderer set. Those check receipts, source/static/script hashes,
byte-identical saved-source reproductions outside the art directories, alpha margins,
ownership masks, effect/door/arm steps, damage and construction, and the preservation
baseline, and write their boards and native GIFs into the v2 animation folders.

The Muster and Lift Deck host tools hash only themselves, so this script also checks
the v2-status.json sidecars (review and reproduction). Then it composes one native-size
v1-versus-v2 GIF per building (Muster active, Lift Deck active, Flak turret sweep).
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
V1 = MOD / 'art/army-expansion-animation'
V2 = MOD / 'art/army-expansion-v2-animation'
SRC = MOD / 'art/source/army-expansion-v2'
STATIC_ART = MOD / 'art/army-expansion-v2'
FLAK_V2 = ('flak_v2.py', 'flak_v2_animation.py', 'army_gothic_parts.py', 'army_gothic_parts_b.py')
SIDE_BY_SIDE = {'muster': ('active', 0, 16), 'liftdeck': ('active', 0, 16), 'flak': ('turret', None, 32)}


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
    for script, digest in doc['v2_scripts'].items():
        if not provenance.accepted(script, digest):
            raise ValueError('v2 script changed: ' + script)
    return doc


def run(name, reviewer, verification, baseline):
    module = load(reviewer)
    module.ART = V2 / name
    module.SOURCE = SRC / f'{name}-animated.blend'
    module.STATIC = SRC / f'{name}.blend'
    if hasattr(module, 'STATIC_ART'):
        module.STATIC_ART = STATIC_ART / name
    if name == 'flak':
        module.RENDERERS = tuple(module.RENDERERS) + FLAK_V2
    sys.argv = [sys.argv[0], '--art', str(V2 / name), '--verification-dir', str(verification),
                '--baseline', str(baseline)]
    module.main()


def frames(root, name, count):
    layer, facing, n = SIDE_BY_SIDE[name]
    if facing is None:
        return [root / name / f'frames/{layer}/{f:02d}/00.png' for f in range(n)]
    return [root / name / f'frames/{layer}/{facing:02d}/{k:02d}.png' for k in range(n)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in SIDE_BY_SIDE:
        parser.add_argument(f'--{name}-verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    sidecars = {}
    for name in ('muster', 'liftdeck'):
        verification = r.isolated_verification(getattr(args, f'{name}_verification_dir'), V2 / name)
        review, repro = check_sidecar(V2 / name, name), check_sidecar(verification, name)
        if review['v2_scripts'] != repro['v2_scripts']:
            raise ValueError('Reproduction v2 scripts differ: ' + name)
        sidecars[name] = review['v2_scripts']
    run('muster', 'review_muster_animation', args.muster_verification_dir, args.baseline)
    run('liftdeck', 'review_liftdeck_animation', args.liftdeck_verification_dir, args.baseline)
    run('flak', 'review_flak_animation', args.flak_verification_dir, args.baseline)

    products, inputs = {}, {}
    with tempfile.TemporaryDirectory(prefix='army-v2-anim-') as temporary:
        tmp = Path(temporary)
        tile = tmp / 'ground.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)
        cell = tmp / 'cell.png'
        r.run('magick', '-size', '264x150', 'tile:' + str(tile), cell)
        for name in SIDE_BY_SIDE:
            pairs = list(zip(frames(V1, name, 0), frames(V2, name, 0)))
            stills = []
            for i, (old, new) in enumerate(pairs):
                inputs[str(old.relative_to(MOD))] = r.sha(old)
                frame = tmp / f'{name}-{i:02d}.png'
                r.run('cp', cell, frame)
                for x, path in ((4, old), (136, new)):
                    data, _ = r.rgba(path, 256)
                    sample = tmp / 'sample.png'
                    r.write_png(sample, r.recolor(data, r.COLORS['red'])[0], 256)
                    r.run('magick', sample, '-resize', '50%', sample)
                    r.paste(frame, sample, x - 4, 11)
                r.note(frame, 'v1', 8, 144, 11)
                r.note(frame, 'v2', 140, 144, 11)
                stills.append(frame)
            gif = V2 / f'native-v1-v2-{name}.gif'
            r.run('magick', '-delay', '8', '-loop', '0', *stills, gif)
            products[gif.name] = r.sha(gif)

    summary = {'status': 'offline v2 gothic-detail animation candidates beside accepted v1; v1 unchanged',
               'muster_liftdeck_v2_sidecar_scripts': sidecars, 'flak_v2_scripts_in_receipt': list(FLAK_V2),
               'v1_frames_compared': inputs, 'products': products,
               'review_scripts': {n: r.sha(HERE / n) for n in (
                   'review_army_v2_animation.py', 'review_muster_animation.py', 'review_liftdeck_animation.py',
                   'review_flak_animation.py', 'review_emplacement.py', 'provenance.py')}}
    (V2 / 'phase-c-review.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({'sidecars': list(sidecars), 'products': list(products)}))


if __name__ == '__main__':
    main()
