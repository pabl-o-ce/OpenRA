"""Crucible Spire animation (GitHub #22, step A): idle hum, charge, build-up. Offline frames only.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|sprites|verify
                 [--output DIR] [--source DRAFT]

The accepted tools/flak_animation.py is loaded unchanged and driven through its module globals,
like tools/flak_v2_animation.py: m (the Spire-patched flak_visuals from tools/spire_visuals.py,
whose RENDERERS also list this wrapper so the host receipt hashes it), STATIC, SOURCE, OUT, LAYERS,
TICK_MS, STAGES, and the three functions that are Flak-specific in the host: prepare_source (muzzle
flashes, turret staging), pose (turret/recoil/muzzle) and jobs_for (32 turret facings). The host's
load_source, start_render, receipts and isolated-output guards are used as they are.

Owner decisions 2026-12-24 (#22 step A):
  idle / damaged-idle      8 frames, 120 ms: core + lancets breathe (+-20%), amber lamps pulse;
                           damaged: irregular flicker, left lamp mostly dead.
  active / damaged-active  9 frames, 100 ms, played once per AttackTesla charge: frames 0-5 glow ramp
                           with crackle beads creeping on the arc prongs, 6-7 white-cyan emitter flash
                           and prong-to-emitter arcs, 8 drop back. Damaged: dimmer, flickering, fewer arcs.
  make                     5 frames, 400 ms, by construction stage; glow and lamps light in the last.
256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8, one view (no turret).
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


sv = _load('spire_visuals_animhost', HERE / 'spire_visuals.py')
a = _load('flak_animation_spirehost', HERE / 'flak_animation.py')
m = sv.f
m.RENDERERS = m.RENDERERS + (Path(__file__),)

LAYERS = {'idle': (1, 8), 'damaged-idle': (1, 8), 'active': (1, 9), 'damaged-active': (1, 9), 'make': (1, 5)}
TICK_MS = {'idle': 120, 'damaged-idle': 120, 'active': 100, 'damaged-active': 100, 'make': 400}

# Glow level as a multiple of the S static emission (S frames = 1.0).
IDLE_LEVEL = .40
IDLE_BREATH = tuple(1 + .2 * math.sin(math.tau * k / 8) for k in range(8))
DAMAGED_FLICKER = (1, .55, 1.05, .30, .9, 1, .45, .95)
ACTIVE_GLOW = (.45, .6, .8, 1.05, 1.35, 1.7, 2.6, 2.1, .6)
DAMAGED_ACTIVE = (1, .8, 1, .65, 1, .9, 1, .8, .55)     # times .75 of ACTIVE_GLOW
LANCET_SHARE = .8                                        # lancets follow the core's swing at 80%
LAMP_PULSE = (1, 1.3, 1.7, 2.0, 1.7, 1.3, 1, .8)
DAMAGED_LAMP = (1, .10, .70, .05, .05, .90, .10, .05)
BEADS = (0, 0, .45, .7, 1.0, 1.2, 0, 0, 0)               # prong crackle bead scale per active step
FLASH = {6: (1.0, 4.0), 7: (.6, 2.4)}                   # emitter bloom (scale, emission) per active step
ARCS = {6: (0, 1, 2, 3), 7: (1, 3)}                      # visible prong arcs per active step
DAMAGED_ARCS = {6: (0, 2), 7: (2,)}


def _names(prefix, suffixes):
    return {prefix + s for s in suffixes}


STAGES = {
    0: {'square footing', 'refractory pad', 'fallen cage rib'},
    1: {'corner anchor fin', 'fin anchor bolt', 'corner fin finial', 'spire iron skirt', 'spire buttress',
        'spire buttress cap'},
    2: {'spire ceramic lower', 'spire iron band', 'spire band rivet', 'oxide heat shield', 'heat shield strap',
        'power feeder cabinet', 'feeder ceramic cap', 'feeder service hatch',
        'feeder cable'} | _names('feeder emblem', (' kiln frame', ' kiln jamb', ' hearth bar', ' flame')),
    3: {'ladder rail', 'ladder rung', 'spire ceramic upper', 'spire crown ring', 'spire ownership band', 'side ownership band',
        'induction lancet', 'induction lancet glass', 'hooded work lamp', 'amber lens'}
       | _names('coolant riser', ('', ' elbow', ' flange', ' valve wheel', ' valve stem'))
       | _names('spire banner', (' pole', ' pole finial', ' cloth', ' hem', ' torn tail')),
    4: {'crown cage rib', 'crown cage knuckle', 'arc prong', 'induction core', 'induction coil ring',
        'core base collar', 'crown cap ring', 'emitter glow bead'}
       | _names('arc emitter', (' collar', ' spike', ' finial')),
}


def _emission(o):
    return o.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength']


HOT = (.72, 1, 1)                                        # glow tint at full charge


def _glow(o, level):
    """Emission at `level` x the static strength; above 1 the colour moves toward HOT."""
    mat = o.data.materials[0]
    p = mat.node_tree.nodes['Principled BSDF']
    p.inputs['Emission Strength'].default_value = mat['fc_base_emission'] * level
    t = min(1., max(0., (level - 1) / 1.4))
    p.inputs['Emission Color'].default_value = (*(c + (h - c) * t for c, h in zip(mat['fc_base_color'], HOT)), 1)


def _own_material(o, name):
    mat = o.data.materials[0].copy()
    mat.name = name
    mat.cycles.emission_sampling = 'NONE'
    p = mat.node_tree.nodes['Principled BSDF']
    mat['fc_base_emission'] = p.inputs['Emission Strength'].default_value
    mat['fc_base_color'] = list(p.inputs['Emission Color'].default_value)[:3]
    o.data.materials[0] = mat
    return mat


def _effect(o, kind, index=0):
    o['fc_effect'] = kind
    o['fc_effect_index'] = index
    o['fc_layer_part'] = 'base'
    o['fc_stage'] = 4
    o.hide_render = True
    return o


def prepare_source():
    """Load the S-accepted static Spire, add per-part glow/lamp materials and hidden charge effects,
    tag construction stages, and save a NEW library (never the static source)."""
    if a.SOURCE.exists():
        raise FileExistsError('Animated source already exists; load_source() preserves edits')
    m.SOURCE = a.STATIC
    m.load_source()
    previous = bpy.context.window.scene
    try:
        s = m.SCENE
        bpy.context.window.scene = s
        s.name = 'FC Crucible Spire animated offline source'
        s['fc_animation_version'] = 1
        s['fc_static_source_sha256'] = sha(a.STATIC)
        bpy.context.view_layer.update()
        lenses = sorted((o for o in s.objects if o.get('fc_part') == 'amber lens'), key=lambda o: o.location.x)
        for side, o in zip(('left', 'right'), lenses):
            _own_material(o, 'Spire lamp lens ' + side)
            o['fc_lamp'] = side
        for i, o in enumerate(sorted((o for o in s.objects if o.get('fc_glow')), key=lambda o: o.name)):
            _own_material(o, f'Spire glow {i:02d}')
        ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
        sv.d.SCENE, sv.d.ROOT = s, ground      # the geometry helpers link into d.SCENE (set only by build())
        arc = m.b.material('Spire charge arc', (.30, .85, 1), 0, .4, False, 2.2)
        arc['fc_material'] = 'charge-arc'
        bead = next(o for o in s.objects if o.get('fc_part') == 'emitter glow bead')
        top = bead.matrix_world.translation.copy()
        # Emitter bloom.
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.11, location=top)
        o = bpy.context.object
        o.name, o.parent = 'Spire emitter flash', ground
        o.data.materials.append(arc.copy())
        _effect(o, 'flash')
        # Prong crackle beads and prong-to-emitter arcs (jagged 4-point polylines).
        prongs = sorted((o for o in s.objects if o.get('fc_part') == 'arc prong'),
                        key=lambda o: (round(o.location.x, 2), round(o.location.y, 2)))
        for i, prong in enumerate(prongs):
            tip = prong.matrix_world @ Vector((0, 0, .15))
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.04, location=tip)
            o = bpy.context.object
            o.name, o.parent = f'Spire prong crackle {i}', ground
            o.data.materials.append(arc)
            _effect(o, 'bead', i)
            side = Vector((-(tip - top).y, (tip - top).x, 0)).normalized()
            points = [tip, tip.lerp(top, .33) + side * .07 + Vector((0, 0, .06)),
                      tip.lerp(top, .66) - side * .06, top + Vector((0, 0, -.04))]
            m.b.MATS['black'] = arc        # d.hose() always finishes with the 'black' palette key
            o = sv.d.hose(f'charge arc {i}', [tuple(p) for p in points], .010, ground)
            del m.b.MATS['black']
            o['fc_part'] = 'charge arc'
            _effect(o, 'arc', i)
        missing = []
        for o in s.objects:
            if o.type not in ('MESH', 'CURVE') or o.get('fc_effect'):
                continue
            stage = next((k for k, names in STAGES.items() if o.get('fc_part') in names), None)
            if stage is None:
                missing.append(o.get('fc_part') or o.name)
            o['fc_stage'] = stage if stage is not None else 0
        if missing:
            raise ValueError('Parts without a construction stage: ' + repr(sorted(set(missing))))
        s['fc_animation_notes'] = ('Poses are applied at render time (spire_animation.pose). Layers: '
                                   + json.dumps(LAYERS) + '. Offline presentation only.')
        m.capture()
        a.SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(a.SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(a.SOURCE), 'objects': len(s.objects), 'sha256': sha(a.SOURCE)}
    finally:
        bpy.context.window.scene = previous


def pose(layer, facing, step):
    damaged = layer.startswith('damaged-')
    kind = layer.replace('damaged-', '')
    m.pose(0, damaged)
    if kind == 'idle':
        level = IDLE_LEVEL * IDLE_BREATH[step] * (DAMAGED_FLICKER[step] if damaged else 1)
    elif kind == 'active':
        level = ACTIVE_GLOW[step] * ((.75 * DAMAGED_ACTIVE[step]) if damaged else 1)
    else:
        level = IDLE_LEVEL if step == LAYERS['make'][1] - 1 else 0
    for o in m.SCENE.objects:
        if o.type not in ('MESH', 'CURVE'):
            continue
        if kind == 'make' and o.get('fc_stage', 0) > step:
            o.hide_render = True
        if o.get('fc_glow'):
            share = LANCET_SHARE if o.get('fc_part') == 'induction lancet glass' else 1
            _glow(o, level if kind == 'make' else 1 + (level - 1) * share)
        if o.get('fc_lamp'):
            pulse = LAMP_PULSE[step] if kind == 'idle' else 1
            if damaged and o['fc_lamp'] == 'left':
                pulse = DAMAGED_LAMP[step] if kind == 'idle' else DAMAGED_LAMP[step % 8]
            if kind == 'make':
                pulse = 1 if step == LAYERS['make'][1] - 1 else 0
            _emission(o).default_value = o.data.materials[0]['fc_base_emission'] * pulse
        effect = o.get('fc_effect')
        if not effect:
            continue
        o.hide_render = True
        if kind != 'active':
            continue
        i = o.get('fc_effect_index', 0)
        if effect == 'bead' and BEADS[step] and not (damaged and i % 2):
            o.hide_render = False
            o.scale = tuple(v * BEADS[step] for v in o.scale)
        elif effect == 'arc' and i in (DAMAGED_ARCS if damaged else ARCS).get(step, ()):
            o.hide_render = False
        elif effect == 'flash' and step in FLASH:
            scale, emission = FLASH[step]
            o.hide_render = False
            o.scale = tuple(v * scale * (.8 if damaged else 1) for v in o.scale)
            _emission(o).default_value = emission * (.7 if damaged else 1)


def jobs_for(mode):
    """One view: samples, sprites and verify all render every frame of every layer."""
    return [(layer, 0, step) for layer, (_, length) in LAYERS.items() for step in range(length)]


a.m = m
a.STATIC = MOD / 'art/source/crucible-spire/spire.blend'
a.SOURCE = MOD / 'art/source/crucible-spire/spire-animated.blend'
a.OUT = MOD / 'art/crucible-spire-animation'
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
    bpy.app.driver_namespace['fc_spire_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(a.prepare_source()))
    else:
        a.load_source()
        state = a.start_render(args.mode, args.output, asynchronous=False)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
