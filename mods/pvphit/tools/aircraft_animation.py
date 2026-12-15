"""Offline Draft Skimmer animation. Prepare a NEW saved source in one step, then render it.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source NEW.blend]
             --background --factory-startup --python this_file -- render --output NEW_DIR [--samples]
MCP: import into a fresh retained module; load_source(); start_render(NEW_DIR).

Runtime-shaped layers (owner decisions 2026-12-03: flat blade disc, no landed pose):
  idle        body only, 32 facings x 1 (fans' housings are part of the body)
  rotor       1 x 4, one blade disc + translucent blur, centred on the sprite origin
  slow-rotor  1 x 4, sharp blades only (grounded / slow), centred on the sprite origin
  muzzle      8 directions x 3, chin-cannon flash only, centred on the sprite origin
  assembled   validation only: body + both discs in 3D, blades held at the overlay's world
              phase, 32 facings x 1. The reviewer composites idle + rotor at the projected
              disc offsets and compares it with this layer.
Rotor phases and overlay positions are applied by code at render time (never keyed), so a
frame evaluation cannot override them. The muzzle flash is keyed (frames 21-23).
Projected disc/muzzle pixel positions and proposed (unverified) WDist offsets are written to
the receipt. Presentation only: no weapon timing, rules or sequences are defined.
Vehicle frames: 128x128 RGBA, scale 0.5, offset (0,-7), ortho 4.9.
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
STATIC = MOD / 'art/source/aircraft/skimmer.blend'
SOURCE = MOD / 'art/source/aircraft/skimmer-animated.blend'
OUT = MOD / 'art/aircraft-animation/skimmer'
FACINGS = tuple(range(32))
MUZZLE_FACINGS = tuple(range(0, 32, 4))
ROTOR_PHASES = (0, 22.5, 45, 67.5)     # degrees; four blades repeat every 90 degrees
MUZZLE_FRAMES = (21, 22, 23)
SIZE = 128
# 128 px over ortho 4.9 at sprite scale 0.5 -> game px per BU; 24 game px = 1024 WDist (one cell).
WDIST_PER_BU = SIZE/4.9*.5*1024/24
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
    if SCENE.get('fc_asset') != 'skimmer':
        raise ValueError('Wrong source asset')
    return SCENE


def load_source(path=SOURCE):
    global LOADED
    s = append_source(path)
    if s.get('fc_animation_version') != 1:
        raise ValueError('Not an animated Skimmer source')
    LOADED = Path(path)
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(LOADED)}


def root(s, name):
    found = [o for o in s.objects if o.get('fc_root') == name]
    if len(found) != 1:
        raise ValueError('Expected one anchor: ' + name)
    return found[0]


def category(o):
    """body | blade_l | blade_r | blur_l | blur_r | muzzle | None (empties/cameras/lights)."""
    if o.type not in ('MESH', 'CURVE', 'FONT'):
        return None
    if o.get('fc_layer') == 'muzzle':
        return 'muzzle'
    if o.get('fc_layer') == 'rotor':
        side = o.parent.get('fc_root', '')[-1]
        return ('blur_' if o.get('fc_rotor_blur') else 'blade_') + side
    return 'body'


def prepare_source(destination=SOURCE):
    """Build the animated source from the accepted static design in one step."""
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError('Animated source exists; use load_source()')
    previous = bpy.context.window.scene
    spec = importlib.util.spec_from_file_location('skimmer_studio', HERE / 'refine_visuals.py')
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    s = append_source(STATIC)
    try:
        bpy.context.window.scene = s
        s.name = 'FC Draft Skimmer animated offline source'
        b.MATS = {m.get('fc_material'): m for o in s.objects for m in getattr(o.data, 'materials', [])
                  if m and m.get('fc_material')}
        for o in s.objects:
            o['fc_original_asset'] = True
        # Translucent blur disc for the fast rotor: same plane as the blades, never shown at rest.
        blur_mat = b.material('Skimmer rotor blur', (.23, .255, .26), .6, .5)
        blur_mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .22
        blur_mat['fc_material'] = 'rotor blur'
        for side in ('l', 'r'):
            pivot = root(s, 'fan_' + side)
            bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=.43, depth=.012, location=(0, 0, .004))
            o = bpy.context.object
            o.name = 'FC2 Skimmer rotor blur ' + side
            o.data.materials.append(blur_mat)
            o.parent = pivot
            o['fc_layer'] = 'rotor'
            o['fc_rotor_blur'] = True
            o['fc_part'] = 'rotor blur disc'
            o.hide_render = True
        # Chin-cannon flash: axial cone, hot core and two side flecks, keyed on frames 21-23.
        muzzle = root(s, 'muzzle')
        flash_mat = b.material('Skimmer muzzle flash', (1, .62, .22), 0, .9, False, 1.4)
        flash_mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .9
        flash_mat['fc_material'] = 'muzzle flash'
        core_mat = b.material('Skimmer muzzle core', (1, .9, .62), 0, .9, False, 2.0)
        core_mat['fc_material'] = 'muzzle core'
        mesh = bpy.data.meshes.new('Skimmer flash cone mesh')
        sides, verts = 12, []
        for y, r in ((0, .16), (-.50, .016)):
            verts.extend((r*math.cos(math.tau*i/sides), y, r*math.sin(math.tau*i/sides)) for i in range(sides))
        faces = [(i, (i+1) % sides, (i+1) % sides + sides, i + sides) for i in range(sides)]
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        cone = bpy.data.objects.new('FC2 Skimmer flash cone', mesh)
        s.collection.objects.link(cone)
        cone.data.materials.append(flash_mat)
        parts = [cone]
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.11)
        core = bpy.context.object
        core.name = 'FC2 Skimmer flash core'
        core.data.materials.append(core_mat)
        parts.append(core)
        for dx in (-.09, .09):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
            fleck = bpy.context.object
            fleck.name = 'FC2 Skimmer flash fleck'
            fleck.data.materials.append(flash_mat)
            fleck['fc_fleck_dx'] = dx
            parts.append(fleck)
        for o in parts:
            o.parent = muzzle
            o['fc_layer'] = 'muzzle'
            o['fc_part'] = 'muzzle flash'
            o.hide_render = True
        powers = {20: 0, 21: 1, 22: .62, 23: .28, 24: 0}
        for frame in (0, 1, 19, 20, 21, 22, 23, 24, 30):
            p = powers.get(frame, 0)
            cone.scale = (p or 0, (.6 + .4*p) if p else 0, p or 0)
            cone.keyframe_insert('scale', frame=frame)
            core.scale = (p, p, p)
            core.keyframe_insert('scale', frame=frame)
            for fleck in parts[2:]:
                k = 1 - p if p else 0
                fleck.location = (fleck['fc_fleck_dx']*(1 + k), -.10 - .12*k, .02*k)
                fleck.scale = (.035*p, .07*p, .035*p)
                fleck.keyframe_insert('location', frame=frame)
                fleck.keyframe_insert('scale', frame=frame)
        for o in parts:
            ad = o.animation_data
            for layer in ad.action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            for k in fc.keyframe_points:
                                k.interpolation = 'CONSTANT'
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_clips'] = json.dumps({'idle': [0], 'assembled': [0], 'rotor': ROTOR_PHASES,
                                    'slow-rotor': ROTOR_PHASES, 'muzzle': MUZZLE_FRAMES})
        s['fc_animation_notes'] = ('Rest 0; muzzle flash keyed 21-23 (constant). Rotor phases are applied '
                                   'by code at render time. Visual timing only.')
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
    """Per facing: projected ground origin, disc centres and muzzle (canvas px), plus WDist proposals."""
    ground, fans = root(s, 'ground'), {k: root(s, 'fan_' + k) for k in 'lr'}
    muzzle = root(s, 'muzzle')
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
            for key, o in (('fan_l', fans['l']), ('fan_r', fans['r']), ('muzzle', muzzle)):
                p = pixel(s, o.matrix_world.translation)
                entry[key] = [round(p[0] - origin[0], 3), round(p[1] - origin[1], 3)]
            out[f'{f:02d}'] = entry
    finally:
        ground.rotation_euler.z = rest
        bpy.context.view_layer.update()
        bpy.context.window.scene = previous
    scale = ground.scale.x

    def wvec(o):
        # Body forward is -Y, right is -X (facing south toward the camera). OpenRA local: X fwd, Y right, Z up.
        x, y, z = (o.location*scale)
        return [round(-y*WDIST_PER_BU), round(-x*WDIST_PER_BU), round(z*WDIST_PER_BU)]
    proposals = {'WithIdleOverlay@ROTOR_L Offset': wvec(fans['l']), 'WithIdleOverlay@ROTOR_R Offset': wvec(fans['r']),
                 'Armament LocalOffset': wvec(muzzle), 'wdist_per_bu': round(WDIST_PER_BU, 3),
                 'status': 'proposed from Blender coordinates; unverified in engine'}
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
    ground, muzzle = root(s, 'ground'), root(s, 'muzzle')
    pivots = {k: root(s, 'fan_' + k) for k in 'lr'}
    objects = [o for o in s.objects if category(o)]
    cats = {o: category(o) for o in objects}
    facings = (0, 8, 16, 24) if samples else FACINGS
    jobs = [('idle', f, 0) for f in facings] + [('assembled', f, 0) for f in facings]
    jobs += [(layer, 0, k) for layer in ('rotor', 'slow-rotor') for k in ((0, 2) if samples else range(4))]
    jobs += [('muzzle', f, k) for f in ((0, 16) if samples else MUZZLE_FACINGS) for k in ((0,) if samples else range(3))]
    previous = bpy.context.window.scene
    frame_rest, subframe_rest = s.frame_current, s.frame_subframe
    ground_rest = (ground.location.copy(), ground.rotation_euler.copy())
    pivot_rest = {k: o.rotation_euler.copy() for k, o in pivots.items()}
    hidden = {o: o.hide_render for o in objects}
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath)
    proj, proposals = projection(s)
    STATE.clear()
    STATE.update(running=True, done=0, total=len(jobs), error=None, outputs=[], samples=samples,
                 source_sha256=sha(LOADED), static_source_sha256=sha(STATIC),
                 scripts={p.name: sha(p) for p in RENDERERS}, blender=bpy.app.version_string,
                 frame_ms=40, facings=facings, muzzle_facings=MUZZLE_FACINGS, rotor_phases=ROTOR_PHASES,
                 muzzle_frames=MUZZLE_FRAMES, frame_size=SIZE, projection=proj, proposed_offsets=proposals)

    def status():
        tmp = output / 'render-status.tmp'
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(output / 'render-status.json')

    def restore():
        s.frame_set(frame_rest, subframe=subframe_rest)
        ground.location, ground.rotation_euler = ground_rest[0].copy(), ground_rest[1].copy()
        for k, o in pivots.items():
            o.rotation_euler = pivot_rest[k].copy()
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
            s.frame_set(MUZZLE_FRAMES[step] if layer == 'muzzle' else 0)
            visible = {'idle': {'body'}, 'assembled': {'body', 'blade_l', 'blade_r'},
                       'rotor': {'blade_l', 'blur_l'}, 'slow-rotor': {'blade_l'}, 'muzzle': {'muzzle'}}[layer]
            for o, c in cats.items():
                o.hide_render = c not in visible
            if layer in ('rotor', 'slow-rotor'):
                pivots['l'].rotation_euler.z = pivot_rest['l'].z - math.radians(ROTOR_PHASES[step])
                centre_on(pivots['l'])
            else:
                ground.rotation_euler.z = ground_rest[1].z + math.radians(facing*11.25)
                if layer == 'assembled':
                    # Hold the blades at the overlay's world phase 0: the engine never rotates the overlay sprite.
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
    bpy.app.driver_namespace['fc_aircraft_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(prepare_source(args.source)))
    else:
        load_source(args.source)
        print(json.dumps(start_render(args.output, args.samples, asynchronous=False)))
