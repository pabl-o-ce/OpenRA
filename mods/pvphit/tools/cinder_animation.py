"""Offline Cinder animation: prepare once, then render only the saved source.

Blender CLI: --background --factory-startup --python this_file -- prepare
             --background --factory-startup --python this_file -- render --output NEW_DIR
MCP: import into a fresh retained module; load_source(); start_render(NEW_DIR).
No runtime art, static sources, or existing output directories are overwritten.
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
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
STATIC = MOD / 'art/source/directorate-expansion/cinder.blend'
SOURCE = MOD / 'art/source/directorate-expansion/cinder-animated.blend'
OUT = MOD / 'art/directorate-expansion-animation/cinder'
FACINGS = tuple(range(0, 32, 4))
LAYERS = {'rest': (0,), 'move': tuple(range(1, 9)),
          'fire-mechanics': tuple(range(21, 33)), 'fire': tuple(range(21, 33))}
STATE = {}
SCENE = None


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
    if SCENE.get('fc_asset') != 'cinder':
        raise ValueError('Wrong source asset')
    return SCENE


def load_source():
    s = append_source(SOURCE)
    if s.get('fc_animation_version') != 1:
        raise ValueError('Not a Cinder animation source')
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(SOURCE)}


def curves(o):
    action = o.animation_data.action
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


def keys(o, frame, location=None, rotation=None, scale=None):
    for prop, value in [('location', location), ('rotation_euler', rotation), ('scale', scale)]:
        if value is not None:
            setattr(o, prop, value)
            o.keyframe_insert(data_path=prop, frame=frame, group=o.get('fc_control', 'Cinder'))


def prepare_source():
    """Append the reviewed model, add editable controls/actions, save a NEW library."""
    if SOURCE.exists():
        raise FileExistsError('Animated source exists; load it instead of rebuilding')
    previous = bpy.context.window.scene
    s = append_source(STATIC)
    spec = importlib.util.spec_from_file_location('cinder_studio', HERE / 'refine_visuals.py')
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    try:
        bpy.context.window.scene = s
        s.name = 'FC Cinder animated offline source'
        b.MATS = {m.get('fc_material'): m for o in s.objects for m in getattr(o.data, 'materials', [])
                  if m and m.get('fc_material')}
        ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
        projector = next(o for o in s.objects if o.get('fc_root') == 'projector')
        original = list(s.objects)

        def control(name, parent, loc=(0, 0, 0)):
            o = b.empty('Cinder ' + name, parent)
            o.location = loc
            o.empty_display_type = 'PLAIN_AXES'
            o.empty_display_size = .18
            o['fc_control'] = name
            return o

        chassis = control('Suspension', ground)
        gear = {'track belt bed', 'road wheel', 'wheel hub', 'top track grouser',
                'bottom track grouser', 'end belt tread'}
        for o in original:
            if o.parent == ground and o.get('fc_part') not in gear:
                # Both parents have identity rest transforms, preserving local/world placement.
                o.parent = chassis
        recoil = control('Paired nozzle recoil', projector)
        nozzle_parts = {'projector jacket', 'projector muzzle rim', 'dark recessed nozzle', 'nozzle separator'}
        for o in original:
            if o.parent == projector and o.get('fc_part') in nozzle_parts:
                o.parent = recoil

        # Reuse the existing editable shoes on a continuous racetrack path.
        # Two additional shoes per belt replace the static vertical end blocks.
        radius, half = .2775, 1.0
        perimeter = 4 * half + math.tau * radius
        pitch = perimeter / 28

        def belt(distance, x):
            d = distance % perimeter
            if d < 2 * half:
                y, z, angle = -half + d, .66, 0
            elif d < 2 * half + math.pi * radius:
                a = (d - 2 * half) / radius
                y, z, angle = half + radius * math.sin(a), .3825 + radius * math.cos(a), -a
            elif d < 4 * half + math.pi * radius:
                y, z, angle = half - (d - 2 * half - math.pi * radius), .105, -math.pi
            else:
                a = (d - 4 * half - math.pi * radius) / radius
                y, z, angle = -half - radius * math.sin(a), .3825 - radius * math.cos(a), -math.pi - a
            return (x, y, z), (angle, 0, 0)

        for o in original:
            if o.get('fc_part') == 'end belt tread':
                o.hide_render = o.hide_viewport = True
                o['fc_preserved_static_detail'] = True
        for side in (-1, 1):
            x = side * 1.03
            shoes = [o for o in original if o.get('fc_part') in ('top track grouser', 'bottom track grouser')
                     and o.location.x * side > 0]
            for _ in range(2):
                shoes.append(b.box('Cinder end circulating shoe', (x, 0, .66), (.56, .11, .045),
                                   'edge', ground, .008))
            for j, o in enumerate(shoes):
                o['fc_control'] = 'Circulating track'
                o['fc_belt_side'], o['fc_belt_index'] = side, j
                o.data.materials.clear()
                o.data.materials.append(b.MATS['edge'])
                # Intermediate quarter frames also keep curved end travel editable/smooth.
                for k in range(33):
                    loc, rot = belt(j * pitch - pitch * k / 32, x)
                    keys(o, 1 + k / 4, location=loc, rotation=rot)
                loc, rot = belt(j * pitch, x)
                for frame in (0, 20, 21, 32):
                    keys(o, frame, location=loc, rotation=rot)
        for o in original:
            if o.get('fc_part') in ('road wheel', 'wheel hub'):
                o['fc_control'] = 'Road wheel rotation'
                rest = o.rotation_euler.copy()
                # One cylinder facet per loop keeps rotationally symmetric wheels seamless.
                for frame, phase in [(0, 0), (1, 0), (9, 1), (20, 0), (21, 0), (32, 0)]:
                    rot = (rest.to_matrix() @ Matrix.Rotation(-phase * math.tau / 20, 3, 'Z')).to_euler()
                    keys(o, frame, rotation=rot)
        for k in range(9):
            phase = math.tau * k / 8
            keys(chassis, 1 + k, location=(0, 0, .012 * math.sin(phase)),
                 rotation=(.007 * math.sin(phase), .004 * math.sin(phase * 2), 0))
        for frame in (0, 20, 21, 32):
            keys(chassis, frame, location=(0, 0, 0), rotation=(0, 0, 0))

        # Small protected actuator, connected to the existing rear manifold.
        b.cyl('Cinder valve housing', (.86, 1.04, 1.27), .095, .19, 'iron', chassis)
        b.box('Cinder valve oxide guard', (.96, 1.04, 1.31), (.06, .30, .24), 'rust', chassis, .012)
        valve = control('Pressure valve lift', chassis, (.86, 1.04, 1.40))
        b.cyl('Cinder valve piston', (0, 0, -.055), .035, .16, 'edge', valve)
        b.box('Cinder valve bridge', (0, 0, .025), (.18, .08, .035), 'edge', valve, .008)
        b.box('Cinder valve amber witness', (0, -.045, .03), (.08, .014, .024), 'amber', valve, .002)
        for frame in (0, 1, 9, 20):
            keys(recoil, frame, location=(0, 0, 0))
            keys(valve, frame, location=(.86, 1.04, 1.40))
        recoil_steps = (0, .10, .17, .14, .105, .075, .045, .025, .012, .005, 0, 0)
        valve_steps = (0, .065, .10, .10, .08, .055, .025, .008, 0, 0, 0, 0)
        for k, (r, v) in enumerate(zip(recoil_steps, valve_steps)):
            keys(recoil, 21 + k, location=(0, r, 0))
            keys(valve, 21 + k, location=(.86, 1.04, 1.40 + v))

        # Explicit meshes/actions, no simulation cache, handlers or render-time RNG.
        rng = random.Random(91030)
        for side in (-1, 1):
            jet = control('Hot vapor ' + str(side), projector, (side * .19, -.635, .025))
            jet['fc_effect'] = True
            for j in range(15):
                bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
                o = bpy.context.object
                o.name = f'Cinder vapor {side:+d} {j:02d}'
                o.parent = jet
                o['fc_effect'] = True
                o['fc_control'] = 'Pressure discharge'
                for poly in o.data.polygons:
                    poly.use_smooth = True
                core = j < 3
                color = (1, .48, .13) if core else (.67, .70, .69)
                mat = b.material(o.name, color, 0, .92, False, .7 if core else .15)
                o.data.materials.append(mat)
                shader = mat.node_tree.nodes.get('Principled BSDF')
                progress = j / 14
                jitter = (rng.uniform(-1, 1), rng.uniform(-1, 1))
                strength = (0, .65, 1, .83, .57, .30, .10, 0, 0, 0, 0, 0)
                for frame in (0, 1, 9, 20):
                    keys(o, frame, scale=(0, 0, 0), location=(0, 0, 0))
                    shader.inputs['Alpha'].default_value = 0
                    shader.inputs['Alpha'].keyframe_insert('default_value', frame=frame)
                for k, power in enumerate(strength):
                    length = (.18 + .64 * progress) * min(1, .45 + k * .25)
                    width = (.035 + .11 * progress) * power
                    spread = .13 * progress * min(1, k / 3)
                    scale = (width, width * (2.0 if core else 1.35), width * .8)
                    if core and k > 3:
                        scale = (0, 0, 0)
                    keys(o, 21 + k, location=(jitter[0] * spread, -length, jitter[1] * spread), scale=scale)
                    shader.inputs['Alpha'].default_value = min(.82, power * (.9 if core else .62))
                    shader.inputs['Alpha'].keyframe_insert('default_value', frame=21 + k)
        # Linear keys avoid overshoot in scale, recoil, and belt paths.
        for o in s.objects:
            if o.animation_data and o.animation_data.action:
                o.animation_data.action.name = 'Cinder / ' + o.get('fc_control', o.name)
                for fc in curves(o):
                    # Unwrap rotations across the path seam before interpolation.
                    if o.get('fc_control') == 'Circulating track' and fc.data_path == 'rotation_euler' and fc.array_index == 0:
                        points = [p for p in fc.keyframe_points if 1 <= p.co.x <= 9]
                        for a, z in zip(points, points[1:]):
                            while z.co.y - a.co.y > math.pi:
                                z.co.y -= math.tau
                            while z.co.y - a.co.y < -math.pi:
                                z.co.y += math.tau
                    for point in fc.keyframe_points:
                        point.interpolation = 'LINEAR'
        for mat in bpy.data.materials:
            if not mat.name.startswith('Cinder vapor') or not mat.node_tree.animation_data:
                continue
            for fc in curves(mat.node_tree):
                for point in fc.keyframe_points:
                    point.interpolation = 'LINEAR'
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_animation_notes'] = 'Rest 0; Move 1-8 (closure 9); Fire 21-32. 25 fps. Offline presentation only.'
        s['fc_clips'] = json.dumps(LAYERS)
        s.render.fps = 25
        s.frame_start, s.frame_end = 0, 32
        s.cycles.use_animated_seed = False
        for name, frame in [('REST', 0), ('MOVE start', 1), ('MOVE closure', 9), ('FIRE start', 21), ('FIRE rest', 32)]:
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


def refine_source():
    """Polish a newly authored source in place; exports remain independently receipted."""
    s = append_source(SOURCE)
    projector = next(o for o in s.objects if o.get('fc_root') == 'projector')
    jets = [o for o in s.objects if o.get('fc_control', '').startswith('Hot vapor ')]
    if len(jets) != 2:
        raise ValueError('Expected two saved projector vapor assemblies')
    puff_count = 0
    for jet in jets:
        factor = 1.30 / 1.65
        if jet.parent.get('fc_control') == 'Paired nozzle recoil':
            # First polish pass: let the puff remain in world space as the nozzle recoils.
            jet.parent = projector
            factor = 1.30
        elif jet.parent != projector:
            raise ValueError('Unexpected effect hierarchy; refusing a second refinement')
        # Give the plume room around the broadside and diagonal silhouette.
        for puff in jet.children:
            for fc in curves(puff):
                if fc.data_path == 'scale':
                    for point in fc.keyframe_points:
                        if point.co.x >= 21 and point.co.y:
                            point.co.y *= factor
                if fc.data_path == 'location' and fc.array_index == 1:
                    for point in fc.keyframe_points:
                        if point.co.x >= 21:
                            point.co.y *= .52/.64
                if fc.data_path == 'location' and fc.array_index in (0, 2):
                    for point in fc.keyframe_points:
                        if point.co.x >= 21:
                            point.co.y *= .10/.13
            puff_count += 1
    if puff_count != 30:
        raise ValueError('Unexpected puff count')
    s['fc_animation_notes'] = 'Vapor leaves the muzzle independently of nozzle recoil; calibrated to retain the transparent canvas margin.'
    destination = SOURCE.with_suffix('.polished.blend')
    if destination.exists():
        raise FileExistsError('Polish destination already exists')
    bpy.data.libraries.write(str(destination), {s}, fake_user=True, compress=True)
    destination.replace(SOURCE)
    return {'source': str(SOURCE), 'sha256': sha(SOURCE), 'puffs': puff_count}


def start_render(output=OUT, samples=False, asynchronous=True):
    """Render saved actions sequentially; sample mode covers four phases per facing."""
    ready()
    if SCENE is None or STATE.get('running'):
        raise RuntimeError('Load source first; wait for existing batch')
    output = Path(output)
    if output.exists():
        raise FileExistsError('Choose a fresh output directory')
    output.mkdir(parents=True)
    jobs = [(layer, facing, step, frame) for layer, frames in LAYERS.items()
            for facing in FACINGS for step, frame in enumerate(frames)
            if not samples or step in (0, 2, 4, len(frames) - 1)]
    s = SCENE
    ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
    effects = [o for o in s.objects if o.get('fc_effect')]
    previous = bpy.context.window.scene
    frame_rest, subframe_rest = s.frame_current, s.frame_subframe
    ground_rest = ground.rotation_euler.copy()
    hidden = {o: o.hide_render for o in effects}
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath)
    STATE.clear()
    STATE.update(running=True, done=0, total=len(jobs), error=None, outputs=[], samples=samples,
                 source_sha256=sha(SOURCE), static_source_sha256=sha(STATIC),
                 scripts={p.name: sha(p) for p in (Path(__file__), HERE / 'refine_visuals.py')},
                 blender=bpy.app.version_string, frame_ms=40, layers=LAYERS, facings=FACINGS)

    def status():
        tmp = output / 'render-status.tmp'
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(output / 'render-status.json')

    def restore():
        s.frame_set(frame_rest, subframe=subframe_rest)
        ground.rotation_euler = ground_rest
        for o, value in hidden.items():
            o.hide_render = value
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath = render_rest
        bpy.context.window.scene = previous

    def tick():
        try:
            layer, facing, step, frame = jobs.pop(0)
            bpy.context.window.scene = s
            s.frame_set(frame)
            ground.rotation_euler.z = math.radians(facing * 11.25)
            for o in effects:
                o.hide_render = layer != 'fire'
            s.render.resolution_x = s.render.resolution_y = 128
            s.render.resolution_percentage = 100
            path = output / 'frames' / layer / f'{facing:02d}' / f'{step:02d}.png'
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
    parser.add_argument('command', choices=('prepare', 'refine', 'render'))
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--samples', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    bpy.app.driver_namespace['fc_cinder_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(prepare_source()))
    elif args.command == 'refine':
        print(json.dumps(refine_source()))
    else:
        load_source()
        print(json.dumps(start_render(args.output, args.samples, asynchronous=False)))
