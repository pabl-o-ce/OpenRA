"""Induction Laboratory v2 animation: the accepted tools/laboratory_animation.py, loaded
unchanged and pointed at the accepted v2 static source
(art/source/directorate-expansion-v2/laboratory.blend).

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render [--output NEW_DIR] [--samples] [--source DRAFT]

Overrides only module globals: STATIC, SOURCE, OUT, and MAKE_GROUPS extended with the
v2 part names. Fin lean, seam and slit glow, field bands, timings and layers are the
accepted v1 ones; the v2 fin caps and finials are children of their fin, so the host's
fin pivots carry them. The host does not raise on a ground part without a
construction group, so append_source() is wrapped: right after the static scene is
appended (before anything is written) every ground-parented mesh/curve part must be in
a group. The host receipt hashes only itself, so v2-status.json records the v2 scripts.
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


def banner(name, tail):
    return {name + s for s in (' pole', ' pole finial', ' cloth', ' hem')} | {tail}


def pipe(name):
    return {name + s for s in ('', ' elbow', ' flange', ' valve wheel', ' valve stem')}


def emblem(name):
    return {name + s for s in (' kiln frame', ' kiln jamb', ' hearth bar', ' flame')}


def spire(name):
    return {name + s for s in (' collar', ' spike', ' finial')}


V2_GROUPS = {
    'block': {'block buttress', 'block buttress cap', 'deck coping merlon', 'block rivet'}
             | banner('block banner', 'block banner tail'),
    'vault': {'vault chapel gable', 'vault chapel gable rib', 'vault lancet', 'vault lancet glow'}
             | emblem('vault chapel emblem') | spire('vault chapel spire') | pinnacle('vault corner pinnacle'),
    # The tall rear towers finish last so the skyline does not stand before the vault.
    'services': {'rear cable bundle'} | pipe('rear coolant pipe') | pinnacle('block rear tower'),
}

a = _load('laboratory_animation_v2host', HERE / 'laboratory_animation.py')
a.STATIC = MOD / 'art/source/directorate-expansion-v2/laboratory.blend'
a.SOURCE = MOD / 'art/source/directorate-expansion-v2/laboratory-animated.blend'
a.OUT = MOD / 'art/directorate-expansion-v2-animation/laboratory'
for group, names in V2_GROUPS.items():
    start, end, existing = a.MAKE_GROUPS[group]
    a.MAKE_GROUPS[group] = (start, end, set(existing) | names)
SCRIPTS = (Path(__file__), HERE / 'laboratory_animation.py', HERE / 'support_v2.py',
           HERE / 'army_gothic_parts.py', HERE / 'army_gothic_parts_b.py')


def kind(o):
    return getattr(a, 'kind', lambda x: x.get('fc_part'))(o)


def check_construction(scene):
    """Every ground-anchored mesh/curve part needs a construction group (fin parts and their
    v2 caps are re-parented to the fin pivots, which grow during construction)."""
    ground = next(o for o in scene.objects if o.get('fc_root') == 'ground')
    grouped = set().union(*(names for _, _, names in a.MAKE_GROUPS.values()))
    missing = sorted({str(kind(o)) for o in scene.objects
                      if o.parent == ground and o.type in ('MESH', 'CURVE') and kind(o) not in grouped
                      and kind(o) not in a.SHIELD_PARTS})
    if missing:
        raise ValueError('Ground parts without a construction group: ' + ', '.join(missing))
    return scene


_append = a.append_source


def append_source(path):
    scene = _append(path)
    if Path(path).resolve() == Path(a.STATIC).resolve():
        check_construction(scene)
    return scene


a.append_source = append_source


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
    bpy.app.driver_namespace['fc_laboratory_v2_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(a.prepare_source()))
    else:
        a.load_source()
        state = a.start_render(args.output.resolve(), args.samples, asynchronous=False)
        if not args.samples:
            sidecar(args.output)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
