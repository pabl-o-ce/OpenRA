"""Offline Refit Gantry animation: prepare once, then render only the saved source.

Blender CLI: --background --factory-startup --python this_file -- prepare
             --background --factory-startup --python this_file -- render --output NEW_DIR [--samples]
MCP: import into a fresh retained module; load_source(); start_render(NEW_DIR).
No runtime art, static sources, or existing output directories are overwritten.
Building frames: 256x256 RGBA, one facing, scale 0.5, offset (0,-14), ortho 9.8.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import random
import sys
import traceback

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
STATIC = MOD / 'art/source/directorate-expansion/refit.blend'
SOURCE = MOD / 'art/source/directorate-expansion/refit-animated.blend'
OUT = MOD / 'art/directorate-expansion-animation/refit'
LAYERS = {'rest': (0,), 'idle': tuple(range(1, 9)),
          'active-mechanics': tuple(range(21, 37)), 'active': tuple(range(21, 37)),
          'make': tuple(range(41, 53)),
          'damaged-idle': tuple(range(61, 69)), 'damaged-active': tuple(range(71, 87))}
TICK_MS = {'rest': None, 'idle': 80, 'active-mechanics': 80, 'active': 80, 'make': 160,
           'damaged-idle': 80, 'damaged-active': 80}
EFFECT_LAYERS = ('active', 'damaged-active')
STATE = {}
SCENE = None

# Repair cycle, one row per 80 ms step; step 0 is the parked rest pose.
BRIDGE_Y = (.30, .22, .02, -.20, -.30, -.30, -.30, -.30, -.30, -.30, -.30, -.30, -.22, -.02, .16, .27)
CARRIAGE_X = (.52, .45, .30, .12, 0, 0, 0, 0, 0, 0, 0, 0, .08, .25, .41, .49)
EXTEND = (0, 0, 0, 0, .12, .32, .45, .45, .45, .45, .45, .30, .12, 0, 0, 0)
GRIP = (0, 0, 0, 0, 0, 0, .05, .075, .075, .075, .075, .04, 0, 0, 0, 0)
WRIST = (0, 0, 0, 0, 0, 0, 0, 9, -11, 13, -7, 0, 0, 0, 0, 0)
WELD = (0, 0, 0, 0, 0, 0, 0, 1, .65, .9, .35, 0, 0, 0, 0, 0)
IDLE_PULSE = tuple(.5 - .5 * math.cos(math.tau * k / 8) for k in range(8))
DAMAGED_LAMP = (1, .15, .85, .05, .05, .7, .2, .9)
MAKE_LAMPS = (0,) * 9 + (.35, .75, 1)
# Construction groups: (start, end) in make steps; growth reaches 1 at `end`.
MAKE_GROUPS = {
    'foundation': (-1, 2, {'iron foundation', 'refractory foundation'}),
    'deck': (1, 3, {'foundation anchor bolt', 'open service deck', 'service rail',
                    'deck transverse groove', 'open-front approach plate'}),
    'pods': (2, 5, {'gantry side service pod', 'pod oxide service panel', 'pod front ownership',
                    'hooded work lamp', 'amber lens', 'gantry pier base', 'pod roof surround',
                    'pod roof ownership enamel', 'recessed cooling bank', 'cooling fin',
                    'rear instrument cabinet', 'rear cabinet ceramic hood', 'service drawer',
                    'drawer pull', 'Directorate badge', 'three upright bars', 'badge crossbeam'}),
    'piers': (4, 7, {'gantry pier', 'pier oxide inset', 'exposed pier brace', 'fallen pier cladding'}),
    'rails': (6, 8, {'longitudinal overhead rail', 'overhead rail ceramic cap'}),
}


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
    if SCENE.get('fc_asset') != 'refit':
        raise ValueError('Wrong source asset')
    return SCENE


def load_source():
    s = append_source(SOURCE)
    if s.get('fc_animation_version') != 1:
        raise ValueError('Not a Refit Gantry animation source')
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(SOURCE)}


def studio():
    spec = importlib.util.spec_from_file_location('refit_studio', HERE / 'refine_visuals.py')
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    return b


def keys(o, frame, location=None, rotation=None, scale=None):
    for prop, value in [('location', location), ('rotation_euler', rotation), ('scale', scale)]:
        if value is not None:
            setattr(o, prop, value)
            o.keyframe_insert(data_path=prop, frame=frame, group=o.get('fc_control', 'Refit'))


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
        s.name = 'FC Refit Gantry animated offline source'
        b.MATS = {m.get('fc_material'): m for o in s.objects for m in getattr(o.data, 'materials', [])
                  if m and m.get('fc_material')}
        ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
        bridge = next(o for o in s.objects if o.get('fc_root') == 'gantry_bridge')
        carriage = next(o for o in s.objects if o.get('fc_root') == 'service_arm')
        part = lambda name: [o for o in s.objects if o.get('fc_part') == name]
        original = list(s.objects)
        bridge['fc_control'], carriage['fc_control'] = 'Bridge travel', 'Carriage travel'

        def control(name, parent, loc=(0, 0, 0)):
            o = b.empty('Refit ' + name, parent)
            o.location = loc
            o.empty_display_type = 'PLAIN_AXES'
            o.empty_display_size = .18
            o['fc_control'] = name
            return o

        # Telescoping tool head: wrist and grippers lower on the hoist; the piston stretches.
        hoist = control('Hoist extension', carriage)
        for o in part('repair tool wrist') + part('repair gripper') + part('repair gripper tip'):
            o.parent = hoist  # identity rest transforms keep local placement
        piston = part('hoist piston')[0]
        cable = next(o for o in original if o.type == 'CURVE' and o.parent == carriage)
        piston['fc_control'] = cable['fc_control'] = 'Hoist extension'
        grippers = part('repair gripper') + part('repair gripper tip')
        for o in grippers:
            o['fc_control'] = 'Gripper close'

        # Per-lamp lens materials so the pulse and damaged flicker are editable per pod.
        lenses = sorted(part('amber lens'), key=lambda o: o.location.x)
        base_emission = lenses[0].data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value
        lamp_shaders = []
        for side, o in zip(('left', 'right'), lenses):
            mat = o.data.materials[0].copy()
            mat.name = 'Refit lamp lens ' + side
            # Animated emitters stay out of light sampling; otherwise every pulse step
            # reshuffles Cycles noise across the whole sprite.
            mat.cycles.emission_sampling = 'NONE'
            o.data.materials[0] = mat
            o['fc_control'] = 'Lamp ' + side
            lamp_shaders.append(mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'])

        def lamp_keys(frame, left, right):
            for shader, value in zip(lamp_shaders, (left, right)):
                shader.default_value = base_emission * value
                shader.keyframe_insert('default_value', frame=frame)

        rest = {o: (tuple(o.location), tuple(o.rotation_euler), tuple(o.scale)) for o in s.objects}

        def pose(frame, by=.30, cx=.52, ext=0., grip=0., wrist=0.):
            keys(bridge, frame, location=(rest[bridge][0][0], by, rest[bridge][0][2]))
            keys(carriage, frame, location=(cx, rest[carriage][0][1], rest[carriage][0][2]))
            keys(hoist, frame, location=(0, 0, -ext), rotation=(0, 0, math.radians(wrist)))
            pl, pr, ps = rest[piston]
            # The piston spans z -.12..-.77 in carriage space; stretch it to follow the wrist.
            keys(piston, frame, location=(pl[0], pl[1], pl[2] - ext / 2), scale=(ps[0], ps[1], ps[2] * (.65 + ext) / .65))
            cl, _, cs = rest[cable]
            keys(cable, frame, scale=(cs[0], cs[1], cs[2] * (.85 + ext) / .85))
            for o in grippers:
                loc = rest[o][0]
                inward = -grip if loc[0] > 0 else grip
                keys(o, frame, location=(loc[0] + inward, loc[1], loc[2]))

        # Explicit emissive weld meshes on the tool head; no simulation, handlers or render-time RNG.
        weld = control('Weld effect', hoist, (0, 0, -1.31))
        weld['fc_effect'] = True
        effects = []
        rng = random.Random(91203)
        flash_mat = b.material('Refit weld core', (1, .82, .55), 0, .5, False, 3.0)
        spark_mat = b.material('Refit weld sparks', (1, .55, .16), 0, .5, False, 2.4)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
        flash = bpy.context.object
        flash.name, flash.parent = 'Refit weld flash', weld
        flash.data.materials.append(flash_mat)
        effects.append((flash, None))
        for j in range(8):
            a = rng.uniform(0, math.tau)
            direction = (math.cos(a) * rng.uniform(.6, 1), math.sin(a) * rng.uniform(.6, 1), rng.uniform(-.25, .35))
            bpy.ops.mesh.primitive_cube_add(size=1)
            o = bpy.context.object
            o.name, o.parent = f'Refit weld spark {j:02d}', weld
            o.data.materials.append(spark_mat)
            o.rotation_euler = (math.atan2(math.hypot(direction[0], direction[1]), direction[2]), 0,
                                math.atan2(direction[1], direction[0]) + math.pi / 2)
            effects.append((o, direction))
        for o, _ in effects:
            o['fc_effect'] = True
            o['fc_control'] = 'Weld effect'
            for poly in o.data.polygons:
                poly.use_smooth = True

        def weld_keys(frame, power, step):
            for o, direction in effects:
                if direction is None:
                    size = .16 * power
                    keys(o, frame, location=(0, 0, 0), scale=(size, size, size * .8))
                else:
                    reach = .12 + .14 * (step % 2) if power else 0
                    loc = tuple(v * reach for v in direction)
                    keys(o, frame, location=loc, scale=(.02 * bool(power), .02 * bool(power), .20 * power))

        # Timeline: rest 0, idle 1-8, active 21-36, make 41-52, damaged idle 61-68, damaged active 71-86.
        for frame in (0, 9, 20, 37, 40, 53, 60, 69, 70, 87):
            pose(frame)
            weld_keys(frame, 0, 0)
            lamp_keys(frame, 1, 1)
        for k in range(8):
            for start, damaged in ((1, False), (61, True)):
                frame = start + k
                settle = .012 * math.sin(math.tau * k / 8)
                pose(frame, by=.30, cx=.52 + settle)
                weld_keys(frame, 0, 0)
                glow = 1 + 2.5 * IDLE_PULSE[k]
                lamp_keys(frame, glow, DAMAGED_LAMP[k] if damaged else glow)
        for k in range(16):
            for start, damaged in ((21, False), (71, True)):
                frame = start + k
                pose(frame, BRIDGE_Y[k], CARRIAGE_X[k], EXTEND[k], GRIP[k], WRIST[k])
                weld_keys(frame, WELD[k], k)
                glow = 1 + .5 * WELD[k]
                lamp_keys(frame, glow, DAMAGED_LAMP[k % 8] if damaged else glow)

        # Construction: ground-anchored parts rise from z=0 by group; the bridge spans out; lamps light last.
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
                    flat = g if g > 0 else 0
                    keys(o, 41 + k, location=(lx, ly, lz * g), scale=(sx * bool(flat), sy * bool(flat), sz * g))
        for k in range(12):
            span = smooth((k - 7) / 2)
            arm = smooth((k - 9) / 1)
            (bx, by, bz), _, (sx, sy, sz) = rest[bridge]
            keys(bridge, 41 + k, location=(bx, by, bz), scale=(sx * span, sy * bool(span), sz * bool(span)))
            (cx, cy, cz), _, (tx, ty, tz) = rest[carriage]
            keys(carriage, 41 + k, location=(cx, cy, cz), scale=(tx * arm, ty * arm, tz * arm))
            light = MAKE_LAMPS[k]
            lamp_keys(41 + k, light, light)
        for frame in (0, 9, 20, 37, 40, 53, 60, 69, 70, 87):
            keys(bridge, frame, scale=rest[bridge][2])
            keys(carriage, frame, scale=rest[carriage][2])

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
                o.animation_data.action.name = 'Refit / ' + o.get('fc_control', o.name)
                linear(o)
        for mat in bpy.data.materials:
            if mat.name.startswith('Refit lamp lens') and mat.node_tree.animation_data:
                linear(mat.node_tree)
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_animation_notes'] = ('Rest 0; Idle 1-8; Active 21-36; Make 41-52; Damaged idle 61-68; '
                                   'Damaged active 71-86. Damage geometry is applied at render time '
                                   'from the static fc_damage_* tags. Offline presentation only.')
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
            if not samples or step in (0, len(frames) // 4, len(frames) // 2, len(frames) - 1)
            or (samples and layer in ('active', 'damaged-active') and step == 7)]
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
    bpy.app.driver_namespace['fc_refit_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(prepare_source()))
    else:
        load_source()
        print(json.dumps(start_render(args.output, args.samples, asynchronous=False)))
