"""Lift Deck v2 animation: the accepted tools/liftdeck_animation.py, loaded unchanged and
pointed at the accepted v2 static source (art/source/army-expansion-v2/liftdeck.blend).

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render [--output NEW_DIR] [--samples] [--source DRAFT]

Overrides only module globals: STATIC, SOURCE, OUT, and MAKE_GROUPS extended with the
v2 part names (the host raises on any ground part without a construction group). Rearm
cycle, landing-light chase, effects, timings and layers are the accepted v1 ones. The host receipt
hashes only itself, so v2-status.json records the v2 script hashes.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import sys

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pinnacle(name):
    return {name + s for s in (' shaft', ' collar', ' spike', ' finial')}


def spire(name):
    return {name + s for s in (' collar', ' spike', ' finial')}


def banner(name, tail):
    return {name + s for s in (' pole', ' pole finial', ' cloth', ' hem')} | {tail}


def pipe(name):
    return {name + s for s in ('', ' elbow', ' flange', ' valve wheel', ' valve stem')}


def emblem(name):
    return {name + s for s in (' kiln frame', ' kiln jamb', ' hearth bar', ' flame')}


V2_GROUPS = {
    'base': {f'{side} under-deck arcade {p}' for side in ('front', 'left') for p in ('arch', 'column', 'capital')}
            | pipe('tank feed pipe'),
    'deck': {'deck rim merlon', 'fascia rivet', 'fallen pinnacle spike'} | pinnacle('deck corner pinnacle')
            | banner('deck banner', 'deck banner torn tail') | {'deck banner tail'},
    'pad': emblem('pad emblem'),
    'mast': spire('mast spire') | pinnacle('cab roof pinnacle') | {'cab lancet', 'cab lancet glow'}
            | banner('mast banner', 'mast banner tail'),
}

a = _load('liftdeck_animation_v2host', HERE / 'liftdeck_animation.py')
a.STATIC = MOD / 'art/source/army-expansion-v2/liftdeck.blend'
a.SOURCE = MOD / 'art/source/army-expansion-v2/liftdeck-animated.blend'
a.OUT = MOD / 'art/army-expansion-v2-animation/liftdeck'
for group, names in V2_GROUPS.items():
    start, end, existing = a.MAKE_GROUPS[group]
    a.MAKE_GROUPS[group] = (start, end, set(existing) | names)
SCRIPTS = (Path(__file__), HERE / 'liftdeck_animation.py', HERE / 'army_gothic_parts.py', HERE / 'army_gothic_parts_b.py',
           HERE / 'liftdeck_v2.py')


def sidecar(output):
    """v2 provenance beside the accepted animation tool's receipt (which hashes only itself)."""
    output = Path(output).resolve()
    doc = {'v2_scripts': {p.name: sha(p) for p in SCRIPTS},
           'render_status_sha256': sha(output / 'render-status.json'),
           'animated_source_sha256': sha(a.SOURCE), 'static_source_sha256': sha(a.STATIC),
           'make_groups_added': {g: sorted(n) for g, n in V2_GROUPS.items()}}
    (output / 'v2-status.json').write_text(json.dumps(doc, indent=2) + '\n')
    return doc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--output', type=Path, default=a.OUT)
    parser.add_argument('--samples', action='store_true')
    parser.add_argument('--source', type=Path, default=a.SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_liftdeck_v2_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(a.prepare_source()))
    else:
        a.load_source()
        state = a.start_render(args.output.resolve(), args.samples, asynchronous=False)
        if not args.samples:
            sidecar(args.output)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
