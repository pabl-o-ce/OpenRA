"""Slag Silo animation (GitHub #28, step A): gauge levels and build-up. Offline frames only.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|sprites|verify
                 [--output DIR] [--source DRAFT]

The accepted tools/flak_animation.py is loaded unchanged and driven through its module globals,
like tools/spire_animation.py: m (the Silo-patched flak_visuals from tools/silo_visuals.py, whose
RENDERERS also list this wrapper so the host receipt hashes it), STATIC, SOURCE, OUT, LAYERS,
TICK_MS, STAGES, prepare_source, pose and jobs_for. The host's load_source, start_render, receipts
and isolated-output guards are used as they are.

Owner decisions 2026-12-29 (#28 step A):
  stages / damaged-stages  9 stills each, fill levels 0-8, as accepted in step S. The engine picks
                           the frame from the player's storage; there is no idle loop.
  make                     12 frames, 100 ms: pad, buttresses, the drum rises band by band (2-5),
                           gauge window (6), the dome comes down (7-9), pipe, ladder and lamps (10),
                           ember (11, identical to stages 0).
256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8, one view (no turret).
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


sv = _load('silo_visuals_animhost', HERE / 'silo_visuals.py')
a = _load('flak_animation_silohost', HERE / 'flak_animation.py')
m = sv.f
m.RENDERERS = m.RENDERERS + (Path(__file__),)

LAYERS = {'stages': (1, 9), 'damaged-stages': (1, 9), 'make': (1, 12)}
TICK_MS = {'make': 100}
BASE = .60                                               # bottom of the drum shell
DRUM_TOP = {2: 1.09, 3: 1.58, 4: 2.07, 5: sv.EAVE}       # height of the drum per make frame
DOME_LIFT = {7: .95, 8: .36}                             # dome group above its seat per make frame
EMBER = LAYERS['make'][1] - 1
RISING = ('brass band', 'shell rivet', 'oxide heat shield')     # appear when the drum reaches their top edge
STAGES = {
    0: ('square footing', 'refractory pad', 'drum skirt'),
    1: ('buttress ',),
    2: ('drum shell',),
    6: ('eave ring', 'gauge ', 'drum enamel surround', 'drum ownership enamel', 'sill emblem'),
    7: ('ceramic dome', 'hatch ', 'dome enamel surround', 'dome ownership enamel'),
    10: ('ladder ', 'filler pipe', 'foot lamp'),
}


def top_of(o):
    return max((o.matrix_world @ v.co).z for v in o.data.vertices)


def stage_of(o):
    part = o.get('fc_part', '')
    if o.get('fc_damage_only'):
        return 0                                         # hidden in every intact frame anyway
    if part.startswith(RISING):
        return next((k for k, z in DRUM_TOP.items() if top_of(o) <= z + .001), None)
    return next((k for k, names in STAGES.items() if part.startswith(names)), None)


def prepare_source():
    """Load the S-accepted static Silo, tag the make frame of every part, add the open-drum rim
    and the half dome (construction only), and save a NEW library (never the static source)."""
    if a.SOURCE.exists():
        raise FileExistsError('Animated source already exists; load_source() preserves edits')
    m.SOURCE = a.STATIC
    m.load_source()
    previous = bpy.context.window.scene
    try:
        s = m.SCENE
        bpy.context.window.scene = s
        s.name = 'FC Slag Silo animated offline source'
        s['fc_animation_version'] = 1
        s['fc_static_source_sha256'] = sha(a.STATIC)
        bpy.context.view_layer.update()
        missing = []
        for o in s.objects:
            if o.type not in ('MESH', 'CURVE'):
                continue
            stage = stage_of(o)
            if stage is None:
                missing.append(o.get('fc_part') or o.name)
            o['fc_stage'] = stage if stage is not None else 0
        if missing:
            raise ValueError('Parts without a make frame: ' + repr(sorted(set(missing))))
        # Open top of the drum while it rises: a rim and a dark inside, hidden in every other layer.
        sv.d.SCENE = s
        sv.d.ROOT = next(o for o in s.objects if o.get('fc_root') == 'ground')
        sv.gp.bind(sv.d)
        material = lambda part: next(o for o in s.objects if o.get('fc_part') == part).data.materials[0]
        for name, radius, depth, z, mat in (('open drum rim', .70, .07, -.035, material('eave ring')),
                                            ('open drum inside', .60, .01, .004, material('gauge opening'))):
            o = sv.gp.cone(name, (0, 0, z), radius, radius, depth, mat, None, 40, (0, 0, 0))
            o['fc_effect'] = name
            o['fc_layer_part'] = 'base'
            o.hide_render = True
        # The modelled dome is a full ellipsoid sunk into the drum, so a half dome stands in while it is in the air.
        for o in (sv.dome_patch('lowered dome', 0, 360, 0, 89, 0, material('ceramic dome')),
                  sv.gp.cone('lowered dome rim', (0, 0, sv.EAVE + .03), .69, .69, .07, material('eave ring'), None, 40,
                             (0, 0, 0))):
            o['fc_effect'] = 'lowered dome'
            o['fc_layer_part'] = 'base'
            o.hide_render = True
        s['fc_animation_notes'] = ('Poses are applied at render time (silo_animation.pose). Layers: '
                                   + json.dumps(LAYERS) + '. Offline presentation only.')
        m.capture()
        a.SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(a.SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(a.SOURCE), 'objects': len(s.objects), 'sha256': sha(a.SOURCE)}
    finally:
        bpy.context.window.scene = previous


def pose(layer, facing, step):
    if layer != 'make':
        m.pose(step, layer.startswith('damaged-'))       # silo_visuals: view number = fill level
        return
    m.pose(0, False)
    top = DRUM_TOP.get(step, sv.EAVE)
    for o in m.SCENE.objects:
        part = o.get('fc_part', '')
        effect = o.get('fc_effect')
        if effect == 'lowered dome':
            o.hide_render = step not in DOME_LIFT
            o.location.z += DOME_LIFT.get(step, 0)
            continue
        if effect:
            # The rim rides on the rising drum; the inside stays visible until the dome is seated.
            o.hide_render = not (min(DRUM_TOP) <= step <= (max(DRUM_TOP) if effect == 'open drum rim' else 8))
            o.location.z += top + (.057 if step > max(DRUM_TOP) else 0)
            continue
        if o.get('fc_stage', 0) > step or (o.get('fc_ember') and step < EMBER):
            o.hide_render = True
        if part == 'drum shell':
            o.scale.z *= (top - BASE) / (sv.EAVE - BASE)
            o.location.z = (BASE + top) / 2
        elif part == 'ceramic dome':
            o.hide_render = step <= max(DOME_LIFT)
        elif o.get('fc_stage') == 7:
            o.location.z += DOME_LIFT.get(step, 0)


def jobs_for(mode):
    """One view: samples, sprites and verify all render every frame of every layer."""
    return [(layer, 0, step) for layer, (_, length) in LAYERS.items() for step in range(length)]


a.m = m
a.STATIC = MOD / 'art/source/slag-silo/silo.blend'
a.SOURCE = MOD / 'art/source/slag-silo/silo-animated.blend'
a.OUT = MOD / 'art/slag-silo-animation'
a.LAYERS, a.TICK_MS, a.STAGES = LAYERS, TICK_MS, STAGES
a.prepare_source, a.pose, a.jobs_for = prepare_source, pose, jobs_for


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--mode', choices=('samples', 'sprites', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=a.SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_silo_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(a.prepare_source()))
    else:
        a.load_source()
        state = a.start_render(args.mode, args.output, asynchronous=False)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
