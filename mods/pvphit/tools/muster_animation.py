"""Offline Muster Hall animation: prepare once, then render only the saved source.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render --output NEW_DIR [--samples] [--source DRAFT]
MCP: import into a fresh retained module; load_source(); start_render(NEW_DIR).
No runtime art, static sources, or existing output directories are overwritten.
Building frames: 256x256 RGBA, one facing, scale 0.5, offset (0,-14), ortho 9.8.
Layer names follow tools/refit_animation.py; they are not a runtime contract.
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
STATIC = MOD / 'art/source/army-expansion/muster.blend'
SOURCE = MOD / 'art/source/army-expansion/muster-animated.blend'
OUT = MOD / 'art/army-expansion-animation/muster'
LAYERS = {'rest': (0,), 'idle': tuple(range(1, 9)),
          'active-mechanics': tuple(range(21, 37)), 'active': tuple(range(21, 37)),
          'make': tuple(range(41, 53)),
          'damaged-idle': tuple(range(61, 69)), 'damaged-active': tuple(range(71, 87))}
TICK_MS = {'rest': None, 'idle': 80, 'active-mechanics': 80, 'active': 80, 'make': 160,
           'damaged-idle': 80, 'damaged-active': 80}
EFFECT_LAYERS = ('active', 'damaged-active')
STATE = {}
SCENE = None

# Door cycle, one row per 80 ms step; step 0 is the closed rest pose.
# Rolls up over steps 1-4, holds fully open over 4-10 (7 steps, 560 ms), closes over 11-15.
LIFT = (0, .22, .52, .82, 1, 1, 1, 1, 1, 1, 1, .80, .56, .32, .12, 0)
LIFT_TRAVEL = 1.25          # shutter rises this far (BU) at LIFT = 1
ROLL_Z = 1.80               # a slat whose centre passes this height has rolled into the lintel
# Effects (active only): interior floodlight follows the opening; the apron beacon strobes.
EFFECT_STEPS = tuple(k for k, v in enumerate(LIFT) if v)
STROBE = tuple(0 if not v else (1 if k % 2 else .55) for k, v in enumerate(LIFT))
IDLE_PULSE = tuple(.5 - .5 * math.cos(math.tau * k / 8) for k in range(8))
BEACON_IDLE = (1, 1, 1, 1, 2.6, 3.2, 1, 1)
DAMAGED_LAMP = (1, .15, .85, .05, .05, .7, .2, .9)
MAKE_LAMPS = (0,) * 9 + (.35, .75, 1)
# Construction groups: (start, end) in make steps; growth reaches 1 at `end`.
MAKE_GROUPS = {
    'foundation': (-1, 2, {'iron foundation', 'refractory foundation'}),
    'base': (1, 3, {'foundation anchor bolt', 'front apron slab', 'apron guide stripe', 'apron chevron',
                    'hall plinth', 'door sill step', 'rally post base'}),
    'walls': (2, 5, {'hall lower walls', 'hall ceramic upper walls', 'front corner buttress',
                     'buttress oxide shield', 'door portal pillar', 'pillar oxide guard', 'door recess',
                     'barrack window slit', 'window amber glow'}),
    'roof': (4, 7, {'hall roof coping', 'hall ceramic roof', 'door portal lintel', 'lintel ownership band',
                    'hall roof surround', 'hall roof ownership enamel', 'recessed cooling bank', 'cooling fin',
                    'rear exhaust housing', 'fallen roof plate'}),
    'crown': (6, 8, {'roof clerestory', 'clerestory iron cap', 'clerestory window', 'clerestory amber glow',
                     'Directorate badge', 'three upright bars', 'badge crossbeam', 'roof ventilator drum',
                     'ventilator ceramic cap', 'short exhaust stack', 'exhaust stack collar', 'rally post mast',
                     'rally beacon hood', 'rally beacon lens', 'hooded work lamp', 'amber lens'}),
}
DOOR_MAKE = (7, 9)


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
    if SCENE.get('fc_asset') != 'muster':
        raise ValueError('Wrong source asset')
    return SCENE


def load_source():
    s = append_source(SOURCE)
    if s.get('fc_animation_version') != 1:
        raise ValueError('Not a Muster Hall animation source')
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(SOURCE)}


def studio():
    spec = importlib.util.spec_from_file_location('muster_studio', HERE / 'refine_visuals.py')
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    return b


def keys(o, frame, location=None, rotation=None, scale=None):
    for prop, value in [('location', location), ('rotation_euler', rotation), ('scale', scale)]:
        if value is not None:
            setattr(o, prop, value)
            o.keyframe_insert(data_path=prop, frame=frame, group=o.get('fc_control', 'Muster'))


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
        s.name = 'FC Muster Hall animated offline source'
        b.MATS = {m.get('fc_material'): m for o in s.objects for m in getattr(o.data, 'materials', [])
                  if m and m.get('fc_material')}
        ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
        door = next(o for o in s.objects if o.get('fc_root') == 'door')
        part = lambda name: [o for o in s.objects if o.get('fc_part') == name]
        original = list(s.objects)
        door['fc_control'] = 'Door'
        slats = sorted(part('door shutter slat'), key=lambda o: o.location.z) + part('door bottom rail')
        for o in slats:
            o['fc_control'] = 'Door roll-up'

        def emitter_group(name, objects):
            """One editable lens material per group; out of light sampling so pulses don't reshuffle noise."""
            mat = objects[0].data.materials[0].copy()
            mat.name = 'Muster ' + name
            mat.cycles.emission_sampling = 'NONE'
            for o in objects:
                o.data.materials[0] = mat
                o['fc_control'] = name
            return mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']

        base_emission = part('amber lens')[0].data.materials[0].node_tree.nodes['Principled BSDF'] \
            .inputs['Emission Strength'].default_value
        lenses = sorted(part('amber lens'), key=lambda o: o.location.x)
        shaders = {'windows': emitter_group('Window glow', part('clerestory amber glow') + part('window amber glow')),
                   'left': emitter_group('Lamp left', [lenses[0]]),
                   'right': emitter_group('Lamp right', [lenses[1]]),
                   'beacon': emitter_group('Rally beacon', part('rally beacon lens'))}

        def lamp_keys(frame, **values):
            for key, shader in shaders.items():
                shader.default_value = base_emission * values.get(key, 1)
                shader.keyframe_insert('default_value', frame=frame)

        rest = {o: (tuple(o.location), tuple(o.rotation_euler), tuple(o.scale)) for o in s.objects}
        door_z = door.location.z

        def door_keys(frame, lift):
            rise = lift * LIFT_TRAVEL
            for o in slats:
                (lx, ly, lz), _, sc = rest[o]
                rolled = door_z + lz + rise > ROLL_Z
                keys(o, frame, location=(lx, ly, lz + rise), scale=(0, 0, 0) if rolled else sc)

        # Explicit emissive effect meshes; no simulation, handlers or render-time RNG.
        flood_mat = b.material('Muster interior flood', (1, .62, .30), 0, .5, False, 2.2)
        flare_mat = b.material('Muster beacon flare', (1, .55, .16), 0, .5, False, 3.0)
        effects = []
        for z in (.66, 1.02, 1.38):
            # In front of the dark recess face (y -.72) but inside the closed shutter's
            # volume (y -.73..-.67), so only the opening reveals them.
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -.724, z))
            o = bpy.context.object
            o.name, o.parent = f'Muster interior flood {z:.2f}', ground
            o.data.materials.append(flood_mat)
            effects.append(('flood', o, (1.66, .004, .07)))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=(1.95, -2.16, 1.32))
        o = bpy.context.object
        o.name, o.parent = 'Muster beacon flare', ground
        o.data.materials.append(flare_mat)
        effects.append(('flare', o, (.10, .10, .08)))
        for _, o, _ in effects:
            o['fc_effect'] = True
            o['fc_control'] = 'Door effects'
            for poly in o.data.polygons:
                poly.use_smooth = True

        def effect_keys(frame, step=None):
            for kind, o, size in effects:
                power = 0 if step is None else (LIFT[step] if kind == 'flood' else STROBE[step])
                keys(o, frame, scale=tuple(v * bool(power) * (1 if kind == 'flood' else power) for v in size))

        # Timeline: rest 0, idle 1-8, active 21-36, make 41-52, damaged idle 61-68, damaged active 71-86.
        for frame in (0, 9, 20, 37, 40, 53, 60, 69, 70, 87):
            door_keys(frame, 0)
            effect_keys(frame)
            lamp_keys(frame)
        for k in range(8):
            for start, damaged in ((1, False), (61, True)):
                frame = start + k
                door_keys(frame, 0)
                effect_keys(frame)
                glow = 1 + 1.6 * IDLE_PULSE[k]
                lamp_keys(frame, windows=glow, beacon=BEACON_IDLE[k], left=DAMAGED_LAMP[k] if damaged else 1)
        for k in range(16):
            for start, damaged in ((21, False), (71, True)):
                frame = start + k
                door_keys(frame, LIFT[k])
                effect_keys(frame, k)
                lamp_keys(frame, windows=1 + .6 * LIFT[k], beacon=1, left=DAMAGED_LAMP[k % 8] if damaged else 1)

        # Construction: ground-anchored parts rise from z=0 by group; the door drops in; lamps light last.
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
        (dx, dy, dz), _, (sx, sy, sz) = rest[door]
        for frame in (0, 40, 53, 87):
            keys(door, frame, scale=(sx, sy, sz))
        for k in range(12):
            g = smooth((k - DOOR_MAKE[0]) / (DOOR_MAKE[1] - DOOR_MAKE[0]))
            keys(door, 41 + k, scale=(sx * bool(g), sy * bool(g), sz * g))
            door_keys(41 + k, 0)
            effect_keys(41 + k)
            light = MAKE_LAMPS[k]
            lamp_keys(41 + k, windows=light, left=light, right=light, beacon=light)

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
                o.animation_data.action.name = 'Muster / ' + o.get('fc_control', o.name)
                linear(o)
        for mat in bpy.data.materials:
            if mat.name.startswith('Muster ') and mat.node_tree and mat.node_tree.animation_data:
                linear(mat.node_tree)
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_animation_notes'] = ('Rest 0; Idle 1-8; Active 21-36; Make 41-52; Damaged idle 61-68; '
                                   'Damaged active 71-86. Door fully open on active steps 4-10. Damage geometry '
                                   'is applied at render time from the static fc_damage_* tags. Offline presentation only.')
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
    bpy.app.driver_namespace['fc_muster_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(prepare_source()))
    else:
        load_source()
        print(json.dumps(start_render(args.output, args.samples, asynchronous=False)))
