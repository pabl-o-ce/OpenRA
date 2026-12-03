"""Offline Lift Deck animation: prepare once, then render only the saved source.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render --output NEW_DIR [--samples] [--source DRAFT]
MCP: import into a fresh retained module; load_source(); start_render(NEW_DIR).
No runtime art, static sources, or existing output directories are overwritten.
Building frames: 256x256 RGBA, one facing, scale 0.5, offset (0,-14), ortho 9.8.
Loading, keying and rendering are carried over verbatim from tools/muster_animation.py
(accepted, unchanged). Layer names are not a runtime contract.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import sys
import traceback

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
STATIC = MOD / 'art/source/army-expansion/liftdeck.blend'
SOURCE = MOD / 'art/source/army-expansion/liftdeck-animated.blend'
OUT = MOD / 'art/army-expansion-animation/liftdeck'
LAYERS = {'rest': (0,), 'idle': tuple(range(1, 9)),
          'active-mechanics': tuple(range(21, 37)), 'active': tuple(range(21, 37)),
          'make': tuple(range(41, 53)),
          'damaged-idle': tuple(range(61, 69)), 'damaged-active': tuple(range(71, 87))}
TICK_MS = {'rest': None, 'idle': 80, 'active-mechanics': 80, 'active': 80, 'make': 160,
           'damaged-idle': 80, 'damaged-active': 80}
EFFECT_LAYERS = ('active', 'damaged-active')
STATE = {}
SCENE = None

# Landing lights chase around the pad; the rest pose is chase position 0.
CHASE = {0: 1, 1: .45, 2: .15}
CHASE_GAIN = 2.6
DAMAGED_FLICKER = (1, .2, .9, .1, .1, .7, .3, .95)   # light 6; light 3 is out (static damage)
# Rearm cycle, one row per 80 ms step: swing over the pad, lower, hold, raise, swing back.
SWING = (0, -10, -22, -34, -40, -40, -40, -40, -40, -40, -40, -40, -30, -18, -7, 0)
DROP = (0, 0, 0, 0, .08, .18, .25, .25, .25, .25, .25, .15, .05, 0, 0, 0)
TRANSFER = (0, 0, 0, 0, 0, 0, 0, 1, .6, .9, .5, 0, 0, 0, 0, 0)   # effect steps 7-10
MAKE_LAMPS = (0,) * 9 + (.35, .75, 1)
MAKE_GROUPS = {
    'foundation': (-1, 2, {'iron footing', 'refractory ground slab'}),
    'base': (1, 3, {'deck support pylon', 'pylon anchor bolt', 'under-deck girder', 'under-deck feed tank',
                    'tank collar'}),
    'deck': (3, 5, {'deck iron frame', 'ceramic deck plate', 'front deck fascia', 'hooded work lamp',
                    'amber lens', 'deck stair tread', 'stair handrail', 'fallen deck panel'}),
    'pad': (5, 7, {'pad dark surface', 'pad marking ring', 'pad inner surface', 'pad centre mark',
                   'pad approach chevron', 'landing light housing', 'landing light lens',
                   'deck corner surround', 'deck corner ownership enamel'}),
    'mast': (6, 8, {'mast base housing', 'control mast', 'control cab', 'cab window', 'cab ownership band',
                    'cab roof', 'mast beacon hood', 'mast beacon lens', 'Directorate badge',
                    'three upright bars', 'badge crossbeam'}),
}
ARM_MAKE = (8, 9)


def chase(i, k):
    return 1 + CHASE_GAIN * CHASE.get((k - i) % 8, 0)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    if bpy.app.is_job_running('RENDER') or any(
            getattr(m, 'STATE', {}).get('running') for m in bpy.app.driver_namespace.values()):
        raise RuntimeError('Another render batch is active')
    if bpy.context.mode != 'OBJECT':
        raise RuntimeError('Leave edit/sculpt mode before loading owned scenes')


def append_source(path):
    global SCENE
    ready()
    if SCENE is not None:
        raise RuntimeError('Load in a fresh module')
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected exactly one owned scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'liftdeck':
        raise ValueError('Wrong source asset')
    return SCENE


def load_source():
    s = append_source(SOURCE)
    if s.get('fc_animation_version') != 1:
        raise ValueError('Not a Lift Deck animation source')
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(SOURCE)}


def studio():
    spec = importlib.util.spec_from_file_location('liftdeck_studio', HERE / 'refine_visuals.py')
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    return b


def keys(o, frame, location=None, rotation=None, scale=None):
    for prop, value in [('location', location), ('rotation_euler', rotation), ('scale', scale)]:
        if value is not None:
            setattr(o, prop, value)
            o.keyframe_insert(data_path=prop, frame=frame, group=o.get('fc_control', 'Lift Deck'))


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def prepare_source():
    """Append the reviewed model, add editable controls/actions, save a NEW library."""
    if SOURCE.exists():
        raise FileExistsError('Animated source exists; load it instead of rebuilding')
    previous = bpy.context.window.scene
    s = append_source(STATIC)
    b = studio()
    try:
        bpy.context.window.scene = s
        s.name = 'FC Lift Deck animated offline source'
        b.MATS = {m.get('fc_material'): m for o in s.objects for m in getattr(o.data, 'materials', [])
                  if m and m.get('fc_material')}
        ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
        arm = next(o for o in s.objects if o.get('fc_root') == 'rearm_arm')
        hoist = next(o for o in s.objects if o.get('fc_root') == 'rearm_hoist')
        part = lambda name: [o for o in s.objects if o.get('fc_part') == name]
        original = list(s.objects)
        arm['fc_control'], hoist['fc_control'] = 'Arm swing', 'Hoist drop'
        line = part('rearm drop line')[0]
        heads = part('rearm coupling head') + part('coupling amber tell-tale')
        for o in [line] + heads:
            o['fc_control'] = 'Hoist drop'

        # One editable lens material per landing light, out of light sampling.
        lights = sorted(part('landing light lens'), key=lambda o: o['fc_light_index'])
        base_emission = lights[0].data.materials[0].node_tree.nodes['Principled BSDF'] \
            .inputs['Emission Strength'].default_value
        shaders = []
        for o in lights:
            mat = o.data.materials[0].copy()
            mat.name = f'Lift Deck light {o["fc_light_index"]}'
            mat.cycles.emission_sampling = 'NONE'
            o.data.materials[0] = mat
            o['fc_control'] = 'Landing lights'
            shaders.append(mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'])

        def light_keys(frame, k, damaged=False, gain=1.0):
            for i, shader in enumerate(shaders):
                level = chase(i, k)
                if damaged and i == 6:
                    level *= DAMAGED_FLICKER[k % 8]
                shader.default_value = base_emission * level * gain
                shader.keyframe_insert('default_value', frame=frame)

        rest = {o: (tuple(o.location), tuple(o.rotation_euler), tuple(o.scale)) for o in s.objects}
        line_length = .32

        def arm_keys(frame, swing=0., drop=0.):
            ax, ay, az = rest[arm][1]
            keys(arm, frame, rotation=(ax, ay, az + math.radians(swing)))
            (lx, ly, lz), _, (sx, sy, sz) = rest[line]
            keys(line, frame, location=(lx, ly, lz - drop / 2),
                 scale=(sx, sy, sz * (line_length + drop) / line_length))
            for o in heads:
                hx, hy, hz = rest[o][0]
                keys(o, frame, location=(hx, hy, hz - drop))

        # Explicit cyan transfer glow under the coupling head; no simulation or render-time RNG.
        glow_mat = b.material('Lift Deck rearm transfer', (.10, .80, 1.0), 0, .4, False, 3.2)
        coupling = part('rearm coupling head')[0]
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
        glow = bpy.context.object
        glow.name, glow.parent = 'Lift Deck rearm transfer glow', hoist
        glow.data.materials.append(glow_mat)
        for poly in glow.data.polygons:
            poly.use_smooth = True
        glow['fc_effect'] = True
        glow['fc_control'] = 'Rearm effect'
        glow_z = rest[coupling][0][2] - .12

        def effect_keys(frame, power, drop=0.):
            size = .24 * power
            keys(glow, frame, location=(0, 0, glow_z - drop), scale=(size, size, size * .55))

        # Timeline: rest 0, idle 1-8, active 21-36, make 41-52, damaged idle 61-68, damaged active 71-86.
        for frame in (0, 9, 20, 37, 40, 53, 60, 69, 70, 87):
            arm_keys(frame)
            effect_keys(frame, 0)
            light_keys(frame, 0)
        for k in range(8):
            for start, damaged in ((1, False), (61, True)):
                arm_keys(start + k)
                effect_keys(start + k, 0)
                light_keys(start + k, k, damaged)
        for k in range(16):
            for start, damaged in ((21, False), (71, True)):
                arm_keys(start + k, SWING[k], DROP[k])
                effect_keys(start + k, TRANSFER[k], DROP[k])
                light_keys(start + k, k % 8, damaged)

        # Construction: ground-anchored parts rise from z=0 by group; the arm unfolds; lights come on last.
        for group, (start, end, names) in MAKE_GROUPS.items():
            for o in original:
                if o.parent != ground or o.get('fc_part') not in names:
                    continue
                o['fc_control'] = 'Construction ' + group
                (lx, ly, lz), _, (sx, sy, sz) = rest[o]
                for frame in (0, 40, 53, 87):
                    keys(o, frame, location=(lx, ly, lz), scale=(sx, sy, sz))
                for k in range(12):
                    g = smooth((k - start) / (end - start))
                    keys(o, 41 + k, location=(lx, ly, lz * g), scale=(sx * bool(g), sy * bool(g), sz * g))
        missing = [o.get('fc_part') for o in original if o.parent == ground and o.get('fc_part')
                   and not any(o.get('fc_part') in names for _, _, names in MAKE_GROUPS.values())]
        if missing:
            raise ValueError('Parts without a construction group: ' + repr(sorted(set(missing))))
        _, _, (sx, sy, sz) = rest[arm]
        for frame in (0, 40, 53, 87):
            keys(arm, frame, scale=(sx, sy, sz))
        for k in range(12):
            g = smooth((k - ARM_MAKE[0]) / (ARM_MAKE[1] - ARM_MAKE[0]))
            keys(arm, 41 + k, scale=(sx * g, sy * g, sz * g))
            arm_keys(41 + k)
            effect_keys(41 + k, 0)
            light_keys(41 + k, 0, gain=MAKE_LAMPS[k])

        # Every integer frame is keyed; linear keys avoid overshoot between them.
        def linear(owner):
            if owner.animation_data and owner.animation_data.action:
                for layer in owner.animation_data.action.layers:
                    for strip in layer.strips:
                        for bag in strip.channelbags:
                            for fc in bag.fcurves:
                                for point in fc.keyframe_points:
                                    point.interpolation = 'LINEAR'
        for o in s.objects:
            if o.animation_data and o.animation_data.action:
                o.animation_data.action.name = 'Lift Deck / ' + o.get('fc_control', o.name)
                linear(o)
        for mat in bpy.data.materials:
            if mat.name.startswith('Lift Deck ') and mat.node_tree and mat.node_tree.animation_data:
                linear(mat.node_tree)
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_animation_notes'] = ('Rest 0 (landing-light chase position 0); Idle 1-8; Active 21-36; Make 41-52; '
                                   'Damaged idle 61-68; Damaged active 71-86. Arm over the pad on active steps '
                                   '4-11, coupling lowered 6-10, transfer glow 7-10. Offline presentation only.')
        s['fc_clips'] = json.dumps(LAYERS)
        s.render.fps = 25
        s.frame_start, s.frame_end = 0, 87
        s.cycles.use_animated_seed = False
        for name, frame in [('REST', 0), ('IDLE', 1), ('ACTIVE', 21), ('MAKE', 41),
                            ('DAMAGED IDLE', 61), ('DAMAGED ACTIVE', 71)]:
            s.timeline_markers.new(name, frame=frame)
        s.frame_set(0)
        bpy.context.view_layer.update()
        for o in s.objects:
            o['fc_rest_location'] = list(o.location)
            o['fc_rest_rotation'] = list(o.rotation_euler)
            o['fc_rest_scale'] = list(o.scale)
        bpy.data.libraries.write(str(SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(SOURCE), 'objects': len(s.objects), 'sha256': sha(SOURCE)}
    finally:
        bpy.context.window.scene = previous


def start_render(output=OUT, samples=False, asynchronous=True):
    """Render saved actions sequentially; sample mode covers four phases per layer."""
    ready()
    if SCENE is None or STATE.get('running'):
        raise RuntimeError('Load source first; wait for existing batch')
    output = Path(output)
    if output.exists():
        raise FileExistsError('Choose a fresh output directory')
    output.mkdir(parents=True)
    jobs = [(layer, step, frame) for layer, frames in LAYERS.items()
            for step, frame in enumerate(frames)
            if not samples or step in (0, len(frames) // 4, len(frames) // 2, len(frames) - 1)]
    s = SCENE
    b = studio()
    effects = [o for o in s.objects if o.get('fc_effect')]
    mats = {m.get('fc_material'): m for o in s.objects if o.type in ('MESH', 'CURVE')
            for m in o.data.materials if m}
    # Same soot material and damage rules as directorate_expansion_visuals.start_render().
    if 'soot' not in mats:
        mats['soot'] = b.material('Expansion soot', (.036, .031, .027), .1, .96, True)
        mats['soot']['fc_material'] = 'soot'
    previous = bpy.context.window.scene
    frame_rest, subframe_rest = s.frame_current, s.frame_subframe
    rest = {o: (o.rotation_euler.copy(), o.hide_render,
                list(o.data.materials) if o.type in ('MESH', 'CURVE') else None) for o in s.objects}
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath)
    STATE.clear()
    STATE.update(running=True, done=0, total=len(jobs), error=None, outputs=[], samples=samples,
                 source_sha256=sha(SOURCE), static_source_sha256=sha(STATIC),
                 scripts={p.name: sha(p) for p in (Path(__file__), HERE / 'refine_visuals.py')},
                 blender=bpy.app.version_string, tick_ms=TICK_MS, layers=LAYERS, facings=[0])

    def status():
        tmp = output / 'render-status.tmp'
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(output / 'render-status.json')

    def reset():
        for o, (rot, hidden, materials) in rest.items():
            o.rotation_euler, o.hide_render = rot.copy(), hidden
            if materials is not None:
                for i, mat in enumerate(materials):
                    o.data.materials[i] = mat

    def restore():
        reset()
        s.frame_set(frame_rest, subframe=subframe_rest)
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath = render_rest
        bpy.context.window.scene = previous

    def tick():
        try:
            layer, step, frame = jobs.pop(0)
            reset()
            bpy.context.window.scene = s
            s.frame_set(frame)
            damaged = layer.startswith('damaged')
            for o in effects:
                o.hide_render = layer not in EFFECT_LAYERS
            for o in s.objects:
                if o.get('fc_damage_only'):
                    o.hide_render = not damaged
                if damaged and o.get('fc_damage_hide'):
                    o.hide_render = True
                if damaged and o.get('fc_damage_tilt'):
                    o.rotation_euler = tuple(a + d for a, d in zip(o.rotation_euler, o['fc_damage_tilt']))
                if damaged and o.get('fc_damage_scorch') and o.type in ('MESH', 'CURVE'):
                    for i in range(len(o.data.materials)):
                        o.data.materials[i] = mats['soot']
            s.render.resolution_x = s.render.resolution_y = 256
            s.render.resolution_percentage = 100
            path = output / 'frames' / layer / '00' / f'{step:02d}.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
            STATE.update(done=STATE['done'] + 1, running=bool(jobs))
            if not jobs:
                restore()
            status()
            return .1 if jobs else None
        except Exception:
            STATE.update(running=False, error=traceback.format_exc())
            try:
                restore()
            finally:
                status()
            return None

    try:
        status()
        if asynchronous:
            bpy.app.timers.register(tick, first_interval=.5)
        else:
            while STATE['running']:
                tick()
            if STATE['error']:
                raise RuntimeError(STATE['error'])
    except Exception:
        restore()
        raise
    return dict(STATE)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--samples', action='store_true')
    parser.add_argument('--source', type=Path, default=SOURCE,
                        help='draft animated source for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_liftdeck_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(prepare_source()))
    else:
        load_source()
        print(json.dumps(start_render(args.output, args.samples, asynchronous=False)))
