"""Flue Battery Carrier (FC.FLUE) offline animation: prepare once from the accepted static, then render.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- prepare
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --output NEW_DIR [--samples]

Static accepted by the owner 2026-12-22 (GitHub #24, gate S): art/source/flue/flue.blend is appended,
never written. Owner decisions at R: 8-frame move loop (40 ms), 1-frame idle, separate 32-facing
turret sheet, pixel recoil from Armament Recoil (no recoil frames), reused Flak Stack muzzle, own wreck.
  rest          frame 0              the accepted pose (plus six tread lugs per wheel, see below)
  move          frames 1-8, closure 9  wheels turn 180 degrees (6 lugs and 20 facets both close); chassis
                                     and turret bob +-.012 BU with a slight pitch (Suspension control)
Render layers (review facings 0, 4, ..., 28; --samples: facings 0, 12, 20):
  rest, move, move-closure   full vehicle
  body                       rest with every fc_layer_part == 'turret' part hidden (runtime body sheet)
  turret                     turret parts only, ground shifted so the turret pivot is at x,y = 0 (height
                             kept): the engine draws it at Turreted.Offset with no z
  wreck                      every surface soot, hull flattened to 0.78, turret dropped and tilted
The smooth S wheels show no rotation, so prepare adds six 'wheel tread lug' blocks per wheel under a
per-wheel 'Wheel spin' empty (the MHQ added circulating shoes the same way); the review measures the
rest-vs-static difference instead of hiding it. Muzzle and turret geometry is measured into the receipt
(BU and proposed WDist) for step G. tools/flue_visuals.py is imported unchanged for the contract.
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
STATIC = MOD / 'art/source/flue/flue.blend'
SOURCE = MOD / 'art/source/flue/flue-animated.blend'
OUT = MOD / 'art/flue-animation'
FACINGS = tuple(range(0, 32, 4))
SAMPLE_FACINGS = (0, 12, 20)
# layer: animation frames (one rendered step per frame)
LAYERS = {'rest': (0,), 'move': tuple(range(1, 9)), 'move-closure': (9,),
          'body': (0,), 'turret': (0,), 'wreck': (0,)}
TICKS_MS = {'move': 40}
LUGS = 6
SPIN_DEGREES = 180    # per loop: a multiple of the 6 lugs (60) and the 20-facet wheel (18) closes the seam
WHEEL_RADIUS = .28
WRECK_HEIGHT = .78
WDIST_PER_BU = 1024 / 1.84                 # 1 cell = 1.84 BU at the vehicle scale
# The engine draws ground offsets 1:1 on both screen axes, the 45-degree render foreshortens depth to .707:
# the least-squares fit over all facings scales ground offsets by (1 + .707) / 2.
GROUND_BALANCE = (1 + math.cos(math.pi/4)) / 2
SCREEN_UP_PER_BU = math.cos(math.pi/4) * (128 / 4.9) * 1024 / 48   # height that projects like the render
STATE = {}
SCENE = None


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


v = _load('flue_static_contract', HERE / 'flue_visuals.py')
b = v.b
SIZE = v.SIZE
RENDERERS = (Path(__file__), HERE / 'flue_visuals.py', HERE / 'directorate_expansion_visuals.py',
             HERE / 'refine_visuals.py', HERE / 'provenance.py')


def ready():
    if bpy.app.is_job_running('RENDER') or STATE.get('running'):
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
    if SCENE.get('fc_asset') != 'flue':
        raise ValueError('Wrong source asset')
    return SCENE


def load_source():
    s = append_source(SOURCE)
    if s.get('fc_animation_version') != 1:
        raise ValueError('Not a Flue Battery animation source')
    if s.get('fc_static_source_sha256') != sha(STATIC):
        raise ValueError('Accepted static source changed since the animation was prepared')
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(SOURCE)}


def root(s, name):
    return next(o for o in s.objects if o.get('fc_root') == name)


def keys(o, frame, location=None, rotation=None):
    for prop, value in [('location', location), ('rotation_euler', rotation)]:
        if value is not None:
            setattr(o, prop, value)
            o.keyframe_insert(data_path=prop, frame=frame, group=o.get('fc_control', 'Flue'))


def prepare_source():
    """Append the accepted model, add lugs, controls and actions, save a NEW library."""
    if SOURCE.exists():
        raise FileExistsError('Animated source exists; load it instead of rebuilding')
    previous = bpy.context.window.scene
    s = append_source(STATIC)
    try:
        bpy.context.window.scene = s
        s.name = 'FC Flue Battery animated offline source'
        b.MATS = {m.get('fc_material'): m for o in s.objects for m in getattr(o.data, 'materials', [])
                  if m and m.get('fc_material')}
        ground = root(s, 'ground')
        original = list(s.objects)

        def control(name, parent, loc=(0, 0, 0)):
            o = b.empty('Flue ' + name, parent)
            o.location = loc
            o['fc_control'] = name
            o['fc_layer_part'] = 'base'
            return o

        # Wheels: one spin empty per wheel; wheel, hub and centre move under it with placement kept.
        wheels = [o for o in original if o.get('fc_part') == 'all terrain wheel']
        if len(wheels) != 6:
            raise ValueError('Expected six wheels')
        spins = []
        for wheel in wheels:
            spin = control('Wheel spin', ground, wheel.location.copy())
            spins.append(spin)
            side, wheel_y = (1 if wheel.location.x > 0 else -1), wheel.location.y
            for o in original:
                if o.get('fc_part') in ('all terrain wheel', 'wheel armored hub', 'wheel center') and \
                        o.parent == ground and abs(o.location.y - wheel_y) < .01 and o.location.x*side > 0:
                    o.location = o.location - spin.location
                    o.parent = spin
            for j in range(LUGS):
                a = j*math.tau/LUGS
                lug = b.box('Flue wheel tread lug', (0, (WHEEL_RADIUS + .012)*math.sin(a),
                                                     (WHEEL_RADIUS + .012)*math.cos(a)),
                            (.20, .075, .05), 'edge', spin, .006)
                lug.rotation_euler.x = -a
                lug['fc_part'] = 'wheel tread lug'
                lug['fc_motion'] = 'wheel'
                lug['fc_layer_part'] = 'base'
                lug['fc_recoil'] = False
        if sum(1 for o in s.objects if o.parent in spins and o.get('fc_part') != 'wheel tread lug') != 18:
            raise ValueError('Wheel parts not grouped three per wheel')
        # Suspension: everything on the ground anchor except the wheels and suspension arms.
        chassis = control('Suspension', ground)
        for o in original:
            if o.parent == ground and o.get('fc_part') != 'suspension arm':
                o.parent = chassis   # identity rest transforms: placement preserved
        for frame in (0,):
            keys(chassis, frame, location=(0, 0, 0), rotation=(0, 0, 0))
            for spin in spins:
                keys(spin, frame, rotation=(0, 0, 0))
        for k in range(9):
            phase = math.tau*k/8
            keys(chassis, 1 + k, location=(0, 0, .012*math.sin(phase)),
                 rotation=(.006*math.sin(phase), .003*math.sin(phase*2), 0))
            for spin in spins:
                keys(spin, 1 + k, rotation=(math.radians(SPIN_DEGREES)*k/8, 0, 0))
        for o in s.objects:
            if o.animation_data and o.animation_data.action:
                o.animation_data.action.name = 'Flue / ' + o.get('fc_control', o.name)
                for layer in o.animation_data.action.layers:
                    for strip in layer.strips:
                        for bag in strip.channelbags:
                            for fc in bag.fcurves:
                                for point in fc.keyframe_points:
                                    point.interpolation = 'LINEAR'
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_animation_notes'] = 'Rest 0; Move 1-8 (closure 9). Layers body/turret/wreck posed at render time.'
        s['fc_clips'] = json.dumps(LAYERS)
        s.frame_start, s.frame_end = 0, 9
        s.cycles.use_animated_seed = False
        for name, frame in [('REST', 0), ('MOVE start', 1), ('MOVE closure', 9)]:
            s.timeline_markers.new(name, frame=frame)
        s.frame_set(0)
        bpy.context.view_layer.update()
        bpy.data.libraries.write(str(SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(SOURCE), 'objects': len(s.objects), 'sha256': sha(SOURCE)}
    finally:
        bpy.context.window.scene = previous


def geometry(s):
    """Turret pivot and muzzle tips at rest, facing 0 (forward = -Y), in BU and proposed WDist."""
    bpy.context.window.scene = s
    s.frame_set(0)
    bpy.context.view_layer.update()
    turret = root(s, 'turret').matrix_world.translation.copy()
    out = {'turret_pivot_bu': [round(c, 4) for c in turret],
           'turreted_offset_wdist': [round(-turret.y*WDIST_PER_BU*GROUND_BALANCE), round(-turret.x*WDIST_PER_BU*GROUND_BALANCE), 0],
           'muzzles': {}}
    for o in s.objects:
        if o.get('fc_muzzle'):
            p = o.matrix_world.translation
            fwd, right, up = -(p.y - turret.y), -(p.x - turret.x), p.z
            out['muzzles'][o['fc_muzzle']] = {
                'bu': [round(c, 4) for c in p],
                'local_offset_wdist': [round(fwd*WDIST_PER_BU*GROUND_BALANCE), round(right*WDIST_PER_BU*GROUND_BALANCE),
                                       round(up*SCREEN_UP_PER_BU)]}
    out['conversion'] = {'ground_wdist_per_bu': round(WDIST_PER_BU*GROUND_BALANCE, 2), 'ground_balance': round(GROUND_BALANCE, 4),
                         'height_wdist_per_bu': round(SCREEN_UP_PER_BU, 2),
                         'note': 'proposal; height uses the 45-degree render projection, tuned in the lab at G'}
    return out


def render(output=OUT, samples=False):
    ready()
    if SCENE is None:
        raise RuntimeError('Load source first')
    output = Path(output)
    if output.exists() and (output / 'render-status.json').exists():
        raise FileExistsError('Choose a fresh output directory')
    output.mkdir(parents=True, exist_ok=True)
    facings = SAMPLE_FACINGS if samples else FACINGS
    jobs = [(layer, facing, step, frame) for layer, frames in LAYERS.items()
            for facing in facings for step, frame in enumerate(frames)]
    s = SCENE
    ground, turret = root(s, 'ground'), root(s, 'turret')
    soot = next((m for o in s.objects for m in getattr(o.data, 'materials', []) if m and m.get('fc_material') == 'soot'),
                None) or b.material('Flue wreck soot', (.036, .031, .027), .1, .96, True)
    rest = {o.name: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy(), o.hide_render,
                     list(o.data.materials) if o.type in ('MESH', 'CURVE') else None) for o in s.objects}
    previous = bpy.context.window.scene
    measured = geometry(s)
    bpy.context.window.scene = previous
    STATE.clear()
    STATE.update(running=True, done=0, total=len(jobs), error=None, outputs=[], samples=samples,
                 source_sha256=sha(SOURCE), static_source_sha256=sha(STATIC),
                 scripts={p.name: sha(p) for p in RENDERERS}, blender=bpy.app.version_string,
                 frame_size=SIZE, ticks_ms=TICKS_MS, layers=LAYERS, facings=facings, geometry=measured)

    def status():
        tmp = output / 'render-status.tmp'
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(output / 'render-status.json')

    def restore():
        for o in s.objects:
            loc, rot, scale, hidden, mats = rest[o.name]
            o.location, o.rotation_euler, o.scale, o.hide_render = loc.copy(), rot.copy(), scale.copy(), hidden
            if mats is not None:
                for i, mat in enumerate(mats):
                    o.data.materials[i] = mat

    def pose(layer, facing, frame):
        restore()
        s.frame_set(frame)
        ground.rotation_euler.z = rest[ground.name][1].z + math.radians(facing*11.25)
        meshes = [o for o in s.objects if o.type in ('MESH', 'CURVE')]
        if layer == 'body':
            for o in meshes:
                if o.get('fc_layer_part') == 'turret':
                    o.hide_render = True
        elif layer == 'turret':
            for o in meshes:
                if o.get('fc_layer_part') != 'turret':
                    o.hide_render = True
            bpy.context.view_layer.update()
            pivot = turret.matrix_world.translation
            ground.location.x -= pivot.x
            ground.location.y -= pivot.y
        elif layer == 'wreck':
            ground.scale.z *= WRECK_HEIGHT
            turret.location.z -= .25
            turret.rotation_euler.x += .34
            turret.rotation_euler.y += .20
            for o in meshes:
                for i in range(len(o.data.materials)):
                    o.data.materials[i] = soot
        bpy.context.view_layer.update()

    try:
        status()
        bpy.context.window.scene = s
        s.render.resolution_x = s.render.resolution_y = SIZE
        s.render.resolution_percentage = 100
        for layer, facing, step, frame in jobs:
            pose(layer, facing, frame)
            path = output / 'frames' / layer / f'{facing:02d}' / f'{step:02d}.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
            STATE['done'] += 1
            if STATE['done'] % 16 == 0:
                status()
        STATE['running'] = False
    except Exception:
        STATE.update(running=False, error=traceback.format_exc())
        raise
    finally:
        restore()
        s.frame_set(0)
        bpy.context.window.scene = previous
        status()
    return {k: v for k, v in STATE.items() if k != 'outputs'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--samples', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if args.command == 'prepare':
        print(json.dumps(prepare_source()))
    else:
        load_source()
        print(json.dumps(render(args.output, args.samples)))
