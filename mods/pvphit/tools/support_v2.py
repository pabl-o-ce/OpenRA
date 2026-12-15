"""Refit Gantry + Induction Laboratory v2 (offline design candidates): the accepted v1
models plus a gothic industrial detail pass ("forge cloister" / "coil sanctum").

Blender CLI: --background --factory-startup --python this_file -- build [--source-dir DIR]
             --background --factory-startup --python this_file -- render --output NEW_DIR [--verify] [--source-dir DIR]

The accepted tools/directorate_expansion_visuals.py is loaded unchanged as a module and
pointed at the v2 paths through its module globals (SOURCE, OUT, NAMES and the
refit()/laboratory() builders, which build() looks up by name at call time). Each v2
builder runs the v1 builder first, then adds parts from the frozen
tools/army_gothic_parts.py / army_gothic_parts_b.py and weathers the structural
materials. Animation-rig parts keep their v1 names and pivots: the Refit bridge,
carriage, hoist, gripper and lamps; the Laboratory shield fins, seams, rings and
slit. v2 parts that must move with a rig are parented to it (bridge chains to the
bridge; fin caps to their fin).

The accepted renderer drives its batch with bpy.app.timers, which do not fire in
--background; render() runs the same tick callbacks synchronously instead. Its receipt
lists only its own dependencies, so v2-status.json is written beside it.
Building frames: 256x256 RGBA, one facing, scale 0.5, offset (0,-14), ortho 9.8.
Original Kiln Directorate motifs only.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import sys
import types

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
SOURCE = MOD / 'art/source/directorate-expansion-v2'
OUT = MOD / 'art/directorate-expansion-v2'
NAMES = ('refit', 'laboratory')
V2_SCRIPTS = (Path(__file__), HERE / 'army_gothic_parts.py', HERE / 'army_gothic_parts_b.py')


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d = _load('directorate_expansion_visuals_v2host', HERE / 'directorate_expansion_visuals.py')
gp = _load('army_gothic_parts', HERE / 'army_gothic_parts.py')
gb = _load('army_gothic_parts_b', HERE / 'army_gothic_parts_b.py')
V1_REFIT, V1_LABORATORY = d.refit, d.laboratory


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _parts(prefix):
    return [o for o in d.SCENE.objects if o.get('fc_part', '').startswith(prefix)]


def _finish(kind):
    swaps = gp.weather(d.SCENE)
    d.SCENE['fc_v2'] = 'gothic industrial detail pass: ' + kind
    d.SCENE['fc_v2_scripts'] = json.dumps({p.name: sha(p) for p in V2_SCRIPTS})
    d.SCENE['fc_v2_weathered_slots'] = swaps


def refit_detail():
    """Forge cloister. Blender units, -Y forward. Piers at x=+-1.97, y=-.75/1.55."""
    gp.bind(d)
    gb.bind(gp)
    box = d.box
    bridge = next(o for o in d.SCENE.objects if o.get('fc_root') == 'gantry_bridge')

    for side in (-1, 1):
        x = side * 1.97
        # Pier towers: stepped buttresses on the outer pier faces, pinnacles at the rail ends.
        gp.buttress('pier tower buttress', x, -1.04, 1.24, 2.80, .42, .38, face=-1)
        gp.buttress('pier tower buttress', x, 1.84, 1.24, 2.80, .42, .38, face=1)
        for y in (-1.30, 2.10):
            gp.pinnacle('rail tower pinnacle', x, y, 3.415, .34, .34, .58, 'ceramic')
        # Pointed-arch truss under each rail between the piers (built facing -Y, turned
        # onto the side), plus crenellated rail caps.
        truss = gb.arcade('rail truss', 0, -.09, .09, 1.24, 2.30, 1.72, 2, column=.11, thickness=.08)
        truss += gp.pointed_arch('rail truss outer rib', 0, -.11, -.09, 2.30, .84, 1.02, .06, 'iron')
        gb.rotate_about(truss, (0, 0, 0), (0, 0, math.pi / 2), (x, .40, 0))
        gp.crenellation('rail cap merlon', (x, -1.10), (x, 1.90), 3.415, 7, (.16, .14, .14))
        # Ownership banners hanging from the front rail ends.
        gp.banner('rail banner', x - side * .02, -1.42, 2.98, .36, 1.08,
                  tail_name='rail banner torn tail' if side < 0 else None)
        # Machinery: valve pipe across the pod front, rivets up the front pier face.
        gp.pipe_run('pod pipe', [(side * 2.42, -1.50, .52), (side * 1.97, -1.50, .52), (side * 1.52, -1.50, .52)],
                    .05, valves=(1,))
        gp.rivet_row('pier rivet', (x - .22, -1.06, 2.95), (x + .22, -1.06, 2.95), 5)

    # Rear cabinet: a pointed gable with the kiln emblem and two side pinnacles.
    gp.pointed_panel('rear cabinet gable', 0, 1.62, 1.80, 1.81, .84, 1.02, 1.81, 'ceramic')
    gp.pointed_arch('rear cabinet gable rib', 0, 1.585, 1.62, 1.81, .84, 1.02, .07, 'iron')
    gp.kiln_emblem('rear cabinet emblem', 0, 1.57, 2.42, 1.0)
    for x in (-1.12, 1.12):
        gp.pinnacle('rear cabinet pinnacle', x, 1.75, 1.81, .22, .22, .34, 'ceramic')

    # Bridge (moves with the rig): end chains with seal tags and a rivet row.
    for x in (-1.98, 1.98):
        gp.chain('bridge end chain', (x, -.29, -.20), .46, 6, parent=bridge)
    for x in (-1.30, 1.30):
        gp.seal_tag('bridge seal', x, -.30, -.02, parent=bridge)
    gp.rivet_row('bridge rivet', (-2.10, -.252, .13), (2.10, -.252, .13), 15, parent=bridge)

    # Damage: front-right tower pinnacle broken (on the ground), left banner torn.
    for o in _parts('rail tower pinnacle'):
        if o.location.x > 0 and o.location.y < 0:
            if o['fc_part'].endswith(('spike', 'finial', 'collar')):
                o['fc_damage_hide'] = True
            else:
                o['fc_damage_scorch'] = True
    for o in _parts('rail banner torn tail'):
        o['fc_damage_hide'] = True
    fallen = gp.cone('fallen tower spike', (2.30, -1.95, .55), .26, 0, .56, 'iron')
    fallen.rotation_euler = (1.30, .25, -.60)
    fallen['fc_damage_only'] = True
    fallen.hide_render = True
    _finish('Refit Gantry / forge cloister')


def laboratory_detail():
    """Coil sanctum. Vault x -2.02..-.74, y -1.235..1.535; fins at x 1.73, y -.55/.40/1.35."""
    gp.bind(d)
    gb.bind(gp)
    box = d.box

    # Control vault becomes a chapel front: a pointed gable with the kiln emblem, lancets
    # and a spire; pinnacles at the vault's front corners. The roof enamel stays visible.
    gp.pointed_panel('vault chapel gable', -1.38, -1.30, -1.18, 2.06, .64, .95, 2.04, 'ceramic')
    gp.pointed_arch('vault chapel gable rib', -1.38, -1.33, -1.30, 2.06, .64, .95, .07, 'iron')
    gp.kiln_emblem('vault chapel emblem', -1.38, -1.34, 2.50, .86)
    gp.spire('vault chapel spire', -1.38, -1.24, 2.92, .15, .82)
    for x in (-2.02, -.74):
        gp.pinnacle('vault corner pinnacle', x, -1.20, 2.06, .26, .40, .50, 'ceramic')
    # Rear tower pinnacles give the block a gothic skyline at native size.
    for x in (-2.16, 2.16):
        gp.pinnacle('block rear tower', x, 1.90, 1.28, .32, .90, .62, 'ceramic')
    for z0 in (1.30,):
        for x in (-1.72, -1.04):
            gp.lancet('vault lancet', x, -1.25, z0, z0 + .30, .14)

    # Lower block: front buttresses, crenellated coping, rivets and ownership banners.
    for x in (-2.05, -.25, 1.55):
        gp.buttress('block buttress', x, -1.70, .36, 1.28, .30, .30, face=-1)
    gp.crenellation('deck coping merlon', (-2.20, 2.02), (2.20, 2.02), 1.28, 10, (.16, .12, .13))
    for side in (-1, 1):
        gp.crenellation('deck coping merlon', (side * 2.28, -1.40), (side * 2.28, 1.80), 1.28, 7, (.12, .16, .13))
    gp.rivet_row('block rivet', (-1.85, -1.715, 1.02), (1.35, -1.715, 1.02), 16)
    gp.banner('block banner', -1.15, -1.75, 1.18, .30, .72)
    gp.banner('block banner', .65, -1.75, 1.18, .30, .72)

    # Shield fins: pointed iron caps and finials, parented to their fin so the accepted
    # animation's fin pivots carry them.
    fins = sorted(_parts('upright radiation shield'),
                  key=lambda o: sum(v.co.y for v in o.data.vertices) / len(o.data.vertices))
    for fin in fins:
        ys = [v.co.y for v in fin.data.vertices]
        zs = [v.co.z for v in fin.data.vertices]
        y, top = (min(ys) + max(ys)) / 2, max(zs)
        cap = gp.prism('shield gable cap', [(1.73 - .23, top - .02), (1.73 + .23, top - .02), (1.73, top + .34)],
                       y - .36, y + .36, 'iron')
        finial = gp.pinnacle('shield finial', 1.73, y, top + .30, .10, .06, .22, 'iron')
        for o in [cap] + finial:
            world = o.matrix_world.copy()
            o.parent = fin
            o.matrix_world = world

    # Services: cable bundle from the rear power unit to the coil.
    gp.cable_bundle('rear cable bundle', [(1.15, 1.72, 1.50), (1.60, 1.95, 1.70), (1.95, 1.75, 1.92)])
    gp.pipe_run('rear coolant pipe', [(-.95, 2.05, 1.40), (-.30, 2.05, 1.40), (.35, 2.05, 1.40)], .05, valves=(1,))

    # Damage: the front fin's finial broken off, the left banner scorched.
    front = fins[0]
    for o in _parts('shield finial'):
        if o.parent == front and o['fc_part'].endswith(('spike', 'finial')):
            o['fc_damage_hide'] = True
    for o in _parts('block banner'):
        if o.location.x < 0 or (o.type == 'MESH' and o.location.length == 0
                                and sum(v.co.x for v in o.data.vertices) < 0):
            o['fc_damage_scorch'] = True
    _finish('Induction Laboratory / coil sanctum')


def refit_v2():
    V1_REFIT()
    refit_detail()


def laboratory_v2():
    V1_LABORATORY()
    laboratory_detail()


d.SOURCE, d.OUT, d.NAMES = SOURCE, OUT, NAMES
# The accepted build() pairs NAMES positionally with (cinder, lance, refit, laboratory),
# so with NAMES = ('refit', 'laboratory') the first two slots are the ones it calls.
d.cinder, d.lance = refit_v2, laboratory_v2
d.refit, d.laboratory = refit_v2, laboratory_v2


def render(output, verify):
    """Run the accepted start_render() with its timer callbacks driven synchronously."""
    pending = []
    real_bpy = d.bpy
    timers = types.SimpleNamespace(register=lambda fn, first_interval=0, **kw: pending.append(fn))
    app = types.SimpleNamespace(**{k: getattr(real_bpy.app, k) for k in dir(real_bpy.app) if not k.startswith('_')})
    app.timers = timers
    proxy = types.SimpleNamespace(**{k: getattr(real_bpy, k) for k in dir(real_bpy) if not k.startswith('_')})
    proxy.app = app
    d.bpy = proxy
    try:
        d.start_render(output, verify)
        while pending:
            fn = pending.pop(0)
            while fn() is not None:
                pass
    finally:
        d.bpy = real_bpy
    if d.STATE.get('error'):
        raise RuntimeError(d.STATE['error'])
    return dict(d.STATE)


def sidecar(output):
    """v2 provenance next to the accepted renderer's receipt."""
    output = Path(output).resolve()
    receipt = output / 'render-status.json'
    doc = {'v2_scripts': {p.name: sha(p) for p in V2_SCRIPTS},
           'host_renderer': 'directorate_expansion_visuals.py',
           'host_renderer_sha256': sha(HERE / 'directorate_expansion_visuals.py'),
           'render_status_sha256': sha(receipt),
           'sources': {n: sha(d.SOURCE / (n + '.blend')) for n in d.NAMES}}
    (output / 'v2-status.json').write_text(json.dumps(doc, indent=2) + '\n')
    return doc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source-dir', type=Path, default=SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    d.SOURCE = args.source_dir.resolve()
    bpy.app.driver_namespace['fc_support_v2_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(d.build()))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        d.load_sources(d.NAMES)  # the default argument binds v1 NAMES at definition time
        state = render(args.output.resolve(), args.verify)
        sidecar(args.output)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
