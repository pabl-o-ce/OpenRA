"""Flak Stack v2 animation: the accepted tools/flak_animation.py, loaded unchanged, driving
the v2-patched flak_visuals module from tools/flak_v2.py and the accepted v2 static
source (art/source/army-expansion-v2/flak.blend).

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|sprites|verify [--output DIR] [--source DRAFT]

Overrides only module globals: m (the v2-patched flak_visuals, whose RENDERERS list the
v2 scripts and this wrapper, so the host receipt hashes them), STATIC, SOURCE, OUT, and
STAGES extended with the v2 base part names (the host raises on any unstaged base part;
turret parts are staged automatically). Poses, recoil, muzzle flashes, lamps, layers
and timings are the accepted v1 ones.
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


V2_STAGES = {
    1: {'corner fin finial', 'fallen pinnacle spike'},
    2: {'stack corner rib', 'stack corner rib cap', 'shield chain', 'shield seal wax', 'shield seal parchment',
        'stack band rivet'} | emblem('shield emblem') | pipe('stack riser pipe'),
    3: {'crown pinnacle bracket', 'stack lancet', 'stack lancet glow'} | pinnacle('crown pinnacle')
       | banner('crown banner', 'crown banner torn tail'),
}

fv = _load('flak_v2', HERE / 'flak_v2.py')
a = _load('flak_animation_v2host', HERE / 'flak_animation.py')
fv.f.RENDERERS = fv.f.RENDERERS + (Path(__file__),)
a.m = fv.f
a.STATIC = MOD / 'art/source/army-expansion-v2/flak.blend'
a.SOURCE = MOD / 'art/source/army-expansion-v2/flak-animated.blend'
a.OUT = MOD / 'art/army-expansion-v2-animation/flak'
for stage, names in V2_STAGES.items():
    a.STAGES[stage] = set(a.STAGES[stage]) | names


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--mode', choices=('samples', 'sprites', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=a.SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_flak_v2_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(a.prepare_source()))
    else:
        a.load_source()
        state = a.start_render(args.mode, args.output, asynchronous=False)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
