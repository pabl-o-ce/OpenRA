"""Muster Hall v2 animation: the accepted tools/muster_animation.py, loaded unchanged and
pointed at the accepted v2 static source (art/source/army-expansion-v2/muster.blend).

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render [--output NEW_DIR] [--samples] [--source DRAFT]

Overrides only module globals: STATIC, SOURCE, OUT, and MAKE_GROUPS extended with the
v2 part names (the host raises on any ground part without a construction group). Door
cycle, effects, lamps, timings and layers are the accepted v1 ones. The host receipt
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
    'base': pipe('plinth pipe') | {'fallen pinnacle spike'},
    'walls': {'flying buttress pier', 'flying buttress pier cap', 'lower wall rivet', 'barrack lancet head',
              'shield chain', 'shield seal wax', 'shield seal parchment'},
    'roof': {'portal arch', 'portal arch iron rib', 'portal tympanum', 'tympanum tracery', 'tympanum lancet',
             'tympanum lancet glow', 'arch springer block', 'lintel rivet', 'lintel cable bundle',
             'roof coping merlon', 'flying buttress strut'} | pinnacle('flying buttress pinnacle'),
    'crown': emblem('portal emblem') | pinnacle('portal apex pinnacle') | pinnacle('corner pinnacle')
             | pinnacle('rear corner pinnacle') | spire('vent tower spire')
             | banner('portal banner', 'portal banner torn tail') | {'portal banner tail'}
             | {'coping drain spout', 'clerestory ridge cresting', 'clerestory roof rib', 'clerestory cap rivet',
                'exhaust crown merlon', 'exhaust soot ring'},
}

a = _load('muster_animation_v2host', HERE / 'muster_animation.py')
a.STATIC = MOD / 'art/source/army-expansion-v2/muster.blend'
a.SOURCE = MOD / 'art/source/army-expansion-v2/muster-animated.blend'
a.OUT = MOD / 'art/army-expansion-v2-animation/muster'
for group, names in V2_GROUPS.items():
    start, end, existing = a.MAKE_GROUPS[group]
    a.MAKE_GROUPS[group] = (start, end, set(existing) | names)
SCRIPTS = (Path(__file__), HERE / 'muster_animation.py', HERE / 'army_gothic_parts.py', HERE / 'army_gothic_parts_b.py',
           HERE / 'muster_v2.py')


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
    bpy.app.driver_namespace['fc_muster_v2_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(a.prepare_source()))
    else:
        a.load_source()
        state = a.start_render(args.output.resolve(), args.samples, asynchronous=False)
        if not args.samples:
            sidecar(args.output)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
