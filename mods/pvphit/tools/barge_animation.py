"""Offline Lift Barge animation (v2 winged VTOL dropship with twin chin guns). Prepare a NEW saved
source in one step, then render it.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source NEW.blend]
             --background --factory-startup --python this_file -- render --output NEW_DIR [--samples]

Generated from tools/anvil_animation.py (four fans, 192 px; not edited) with the Skimmer's orange
chin-gun flash (tools/aircraft_animation.py, doubled for twin barrels) and an `unload` ramp clip.
Layers:
  idle        body only, 32 facings x 1 (ramp closed)
  rotor       1 x 4, one blade disc + translucent blur, centred on the sprite origin
              (all four wing fans share this sprite through four WithIdleOverlay entries)
  slow-rotor  1 x 4, sharp blades only, centred on the sprite origin
  muzzle      8 directions x 3, twin orange chin-gun flash, centred on the sprite origin
  unload      body only, 32 facings x 4: the rear ramp swings from closed to open (on the ground)
  assembled   validation only: body + all four discs in 3D at the overlay's world phase
Rotor phases, ramp angles and positions are applied by code at render time (never keyed); the
muzzle flash is keyed (frames 21-23, constant). Projected fan/muzzle pixels and proposed
(unverified) WDist offsets go into the receipt. Presentation only; no rules or sequences.
Frames: 192x192 RGBA, scale 0.5, offset (0,-7), ortho 7.35.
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
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
STATIC = MOD / 'art/source/aircraft/barge.blend'
SOURCE = MOD / 'art/source/aircraft/barge-animated.blend'
OUT = MOD / 'art/aircraft-animation/barge'
FACINGS = tuple(range(32))
MUZZLE_FACINGS = tuple(range(0, 32, 4))
ROTOR_PHASES = (0, 22.5, 45, 67.5)
MUZZLE_FRAMES = (21, 22, 23)
RAMP_ANGLES = (0, -46, -92, -138)   # degrees about the hinge X axis: closed -> resting on the ground
FANS = ('fl', 'fr', 'rl', 'rr')
SIZE = 192
ORTHO = 7.35
WDIST_PER_BU = SIZE/ORTHO*.5*1024/24
STATE = {}
SCENE = None
LOADED = SOURCE
RENDERERS = (Path(__file__), HERE / 'refine_visuals.py')


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    if bpy.app.is_job_running('RENDER') or any(getattr(m, 'STATE', {}).get('running')
            for m in bpy.app.driver_namespace.values()):
        raise RuntimeError('Another render batch is active')
    if bpy.context.mode != 'OBJECT':
        raise RuntimeError('Leave edit/sculpt mode first')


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
    if SCENE.get('fc_asset') != 'barge':
        raise ValueError('Wrong source asset')
    return SCENE


def load_source(path=SOURCE):
    global LOADED
    s = append_source(path)
    if s.get('fc_animation_version') != 1:
        raise ValueError('Not an animated Barge source')
    LOADED = Path(path)
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(LOADED)}


def root(s, name):
    found = [o for o in s.objects if o.get('fc_root') == name]
    if len(found) != 1:
        raise ValueError('Expected one anchor: ' + name)
    return found[0]


def category(o):
    """body | blade_<fan> | blur_<fan> | muzzle | None."""
    if o.type not in ('MESH', 'CURVE', 'FONT'):
        return None
    if o.get('fc_layer') == 'muzzle':
        return 'muzzle'
    if o.get('fc_layer') == 'rotor':
        fan = o.parent.get('fc_root', '').split('_')[-1]
        return ('blur_' if o.get('fc_rotor_blur') else 'blade_') + fan
    return 'body'


def prepare_source(destination=SOURCE):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError('Animated source exists; use load_source()')
    previous = bpy.context.window.scene
    spec = importlib.util.spec_from_file_location('barge_studio', HERE / 'refine_visuals.py')
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    s = append_source(STATIC)
    try:
        bpy.context.window.scene = s
        s.name = 'FC Lift Barge animated offline source'
        for o in s.objects:
            o['fc_original_asset'] = True
        duct_r = json.loads(s['fc_duct'])['duct_r']
        blur_mat = b.material('Barge rotor blur', (.20, .21, .22), .6, .5)
        blur_mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .22
        blur_mat['fc_material'] = 'rotor blur'
        for fan in FANS:
            pivot = root(s, 'fan_' + fan)
            bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=duct_r - .015, depth=.012, location=(0, 0, .004))
            o = bpy.context.object
            o.name = 'FC2 Barge rotor blur ' + fan
            o.data.materials.append(blur_mat)
            o.parent = pivot
            o['fc_layer'] = 'rotor'
            o['fc_rotor_blur'] = True
            o['fc_part'] = 'rotor blur disc'
            o.hide_render = True
        # Twin orange chin-gun flash (Skimmer recipe per barrel): cone + hot core per barrel, flecks.
        muzzle = root(s, 'muzzle')
        flash_mat = b.material('Barge muzzle flash', (1, .62, .22), 0, .9, False, 1.4)
        flash_mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .9
        flash_mat['fc_material'] = 'muzzle flash'
        core_mat = b.material('Barge muzzle core', (1, .9, .62), 0, .9, False, 2.0)
        core_mat['fc_material'] = 'muzzle core'
        cones, cores, flecks = [], [], []
        for dx in (-.075, .075):
            mesh = bpy.data.meshes.new('Barge flash cone mesh')
            sides, verts = 12, []
            for y, r in ((0, .15), (-.52, .016)):
                verts.extend((dx + r*math.cos(math.tau*i/sides), y, r*math.sin(math.tau*i/sides)) for i in range(sides))
            mesh.from_pydata(verts, [], [(i, (i+1) % sides, (i+1) % sides + sides, i + sides) for i in range(sides)])
            mesh.update()
            cone = bpy.data.objects.new('FC2 Barge flash cone', mesh)
            s.collection.objects.link(cone)
            cone.data.materials.append(flash_mat)
            cones.append(cone)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.10, location=(dx, 0, 0))
            core = bpy.context.object
            core.name = 'FC2 Barge flash core'
            core.data.materials.append(core_mat)
            cores.append(core)
        for dx in (-.20, .20):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
            fleck = bpy.context.object
            fleck.name = 'FC2 Barge flash fleck'
            fleck.data.materials.append(flash_mat)
            fleck['fc_fleck_dx'] = dx
            flecks.append(fleck)
        parts = cones + cores + flecks
        for o in parts:
            o.parent = muzzle
            o['fc_layer'] = 'muzzle'
            o['fc_part'] = 'muzzle flash'
            o.hide_render = True
        powers = {21: 1, 22: .62, 23: .28}
        for frame in (0, 1, 19, 20, 21, 22, 23, 24, 30):
            p = powers.get(frame, 0)
            for cone in cones:
                cone.scale = (p, (.6 + .4*p) if p else 0, p)
                cone.keyframe_insert('scale', frame=frame)
            for core in cores:
                core.scale = (p, p, p)
                core.keyframe_insert('scale', frame=frame)
            for fleck in flecks:
                k = 1 - p if p else 0
                fleck.location = (fleck['fc_fleck_dx']*(1 + k), -.10 - .14*k, .02*k)
                fleck.scale = (.035*p, .07*p, .035*p)
                fleck.keyframe_insert('location', frame=frame)
                fleck.keyframe_insert('scale', frame=frame)
        for o in parts:
            for layer in o.animation_data.action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            for key in fc.keyframe_points:
                                key.interpolation = 'CONSTANT'
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_clips'] = json.dumps({'idle': [0], 'assembled': [0], 'rotor': ROTOR_PHASES,
                                    'slow-rotor': ROTOR_PHASES, 'muzzle': MUZZLE_FRAMES, 'unload': RAMP_ANGLES})
        s['fc_animation_notes'] = ('Rest 0; twin chin-gun flash keyed 21-23 (constant). Rotor phases and ramp '
                                   'angles are applied by code at render time. Visual timing only.')
        s.render.fps = 25
        s.frame_start, s.frame_end = 0, 30
        s.cycles.use_animated_seed = False
        s.frame_set(0)
        bpy.context.view_layer.update()
        bpy.data.libraries.write(str(destination), {s}, fake_user=True, compress=True)
        return {'source': str(destination), 'sha256': sha(destination), 'objects': len(s.objects)}
    finally:
        bpy.context.window.scene = previous


def pixel(s, point):
    v = world_to_camera_view(s, s.camera, point)
    return [round(v.x*SIZE, 3), round((1 - v.y)*SIZE, 3)]


def projection(s):
    ground, muzzle = root(s, 'ground'), root(s, 'muzzle')
    pivots = {f: root(s, 'fan_' + f) for f in FANS}
    rest = ground.rotation_euler.z
    out = {}
    previous = bpy.context.window.scene
    bpy.context.window.scene = s
    try:
        for f in FACINGS:
            ground.rotation_euler.z = rest + math.radians(f*11.25)
            bpy.context.view_layer.update()
            origin = pixel(s, Vector((0, 0, 0)))
            entry = {'origin': origin}
            for key, o in [('fan_' + k, v) for k, v in pivots.items()] + [('muzzle', muzzle)]:
                p = pixel(s, o.matrix_world.translation)
                entry[key] = [round(p[0] - origin[0], 3), round(p[1] - origin[1], 3)]
            out[f'{f:02d}'] = entry
        ground.rotation_euler.z = rest
        bpy.context.view_layer.update()
        inverse = ground.matrix_world.inverted()

        def wvec(o):
            # Ground-local (scaled) position; body forward -Y, right -X. OpenRA local: X fwd, Y right, Z up.
            x, y, z = ground.matrix_world.to_3x3() @ (inverse @ o.matrix_world.translation)
            return [round(-y*WDIST_PER_BU), round(-x*WDIST_PER_BU), round(z*WDIST_PER_BU)]
        proposals = {f'WithIdleOverlay@ROTOR_{k.upper()} Offset': wvec(v) for k, v in pivots.items()}
        proposals.update({'Armament LocalOffset': wvec(muzzle), 'wdist_per_bu': round(WDIST_PER_BU, 3),
                          'status': 'proposed from Blender coordinates; unverified in engine'})
    finally:
        ground.rotation_euler.z = rest
        bpy.context.view_layer.update()
        bpy.context.window.scene = previous
    return out, proposals


def start_render(output=OUT, samples=False, asynchronous=True):
    ready()
    if SCENE is None or STATE.get('running'):
        raise RuntimeError('Load source first; wait for batch')
    output = Path(output)
    if output.exists():
        raise FileExistsError('Choose a fresh render directory')
    output.mkdir(parents=True)
    s = SCENE
    ground, muzzle, ramp = root(s, 'ground'), root(s, 'muzzle'), root(s, 'ramp')
    pivots = {f: root(s, 'fan_' + f) for f in FANS}
    cats = {o: category(o) for o in s.objects if category(o)}
    facings = (0, 8, 16, 24) if samples else FACINGS
    jobs = [('idle', f, 0) for f in facings] + [('assembled', f, 0) for f in facings]
    jobs += [(layer, 0, k) for layer in ('rotor', 'slow-rotor') for k in ((0, 2) if samples else range(4))]
    jobs += [('muzzle', f, k) for f in ((0, 16) if samples else MUZZLE_FACINGS) for k in ((0,) if samples else range(3))]
    jobs += [('unload', f, k) for f in facings for k in ((0, 3) if samples else range(4))]
    previous = bpy.context.window.scene
    frame_rest, subframe_rest = s.frame_current, s.frame_subframe
    ground_rest = (ground.location.copy(), ground.rotation_euler.copy())
    pivot_rest = {k: o.rotation_euler.copy() for k, o in pivots.items()}
    ramp_rest = ramp.rotation_euler.copy()
    hidden = {o: o.hide_render for o in cats}
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath)
    proj, proposals = projection(s)
    STATE.clear()
    STATE.update(running=True, done=0, total=len(jobs), error=None, outputs=[], samples=samples,
                 source_sha256=sha(LOADED), static_source_sha256=sha(STATIC),
                 scripts={p.name: sha(p) for p in RENDERERS}, blender=bpy.app.version_string,
                 frame_ms=40, facings=facings, muzzle_facings=MUZZLE_FACINGS, rotor_phases=ROTOR_PHASES,
                 muzzle_frames=MUZZLE_FRAMES, ramp_angles=RAMP_ANGLES, frame_size=SIZE, fans=FANS, projection=proj, proposed_offsets=proposals)

    def status():
        tmp = output / 'render-status.tmp'
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(output / 'render-status.json')

    def restore():
        s.frame_set(frame_rest, subframe=subframe_rest)
        ground.location, ground.rotation_euler = ground_rest[0].copy(), ground_rest[1].copy()
        for k, o in pivots.items():
            o.rotation_euler = pivot_rest[k].copy()
        ramp.rotation_euler = ramp_rest.copy()
        for o, v in hidden.items():
            o.hide_render = v
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath = render_rest
        bpy.context.window.scene = previous

    def centre_on(o):
        bpy.context.view_layer.update()
        ground.location -= o.matrix_world.translation.copy()
        bpy.context.view_layer.update()

    def tick():
        try:
            layer, facing, step = jobs.pop(0)
            bpy.context.window.scene = s
            ground.location, ground.rotation_euler = ground_rest[0].copy(), ground_rest[1].copy()
            for k, o in pivots.items():
                o.rotation_euler = pivot_rest[k].copy()
            ramp.rotation_euler = ramp_rest.copy()
            if layer == 'unload':
                ramp.rotation_euler.x = ramp_rest.x + math.radians(RAMP_ANGLES[step])
            s.frame_set(MUZZLE_FRAMES[step] if layer == 'muzzle' else 0)
            visible = {'idle': {'body'}, 'unload': {'body'}, 'assembled': {'body'} | {'blade_' + f for f in FANS},
                       'rotor': {'blade_fl', 'blur_fl'}, 'slow-rotor': {'blade_fl'}, 'muzzle': {'muzzle'}}[layer]
            for o, c in cats.items():
                o.hide_render = c not in visible
            if layer in ('rotor', 'slow-rotor'):
                pivots['fl'].rotation_euler.z = pivot_rest['fl'].z - math.radians(ROTOR_PHASES[step])
                centre_on(pivots['fl'])
            else:
                ground.rotation_euler.z = ground_rest[1].z + math.radians(facing*11.25)
                if layer == 'assembled':
                    for k, o in pivots.items():
                        o.rotation_euler.z = pivot_rest[k].z - math.radians(facing*11.25)
                if layer == 'muzzle':
                    centre_on(muzzle)
            s.render.resolution_x = s.render.resolution_y = SIZE
            s.render.resolution_percentage = 100
            name = f'{step:02d}.png' if layer in ('rotor', 'slow-rotor') else f'{facing:02d}/{step:02d}.png'
            path = output / 'frames' / layer / name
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
    parser.add_argument('--source', type=Path, default=SOURCE, help='animated .blend to create (prepare) or render')
    parser.add_argument('--samples', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    bpy.app.driver_namespace['fc_barge_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(prepare_source(args.source)))
    else:
        load_source(args.source)
        print(json.dumps(start_render(args.output, args.samples, asynchronous=False)))
