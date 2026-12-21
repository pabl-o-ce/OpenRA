"""Mobile HQ (FC.MHQ) offline animation: prepare once from the accepted static, then render.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- prepare
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --output NEW_DIR [--samples]

Static accepted by the owner 2026-12-21 (GitHub #21, gate S): art/source/mobile-hq/mhq.blend is
appended, never written. Clips (owner decision 2026-12-21: move + parked idle loop):
  rest  frame 0                 the accepted pose
  move  frames 1-8, closure 9   circulating belt (Cinder racetrack method), one wheel facet, suspension bob
  idle  frames 21-36, closure 37 sweep paddles turn a quarter (the cross is 4-fold), lamps blink in a
                                front -> keep -> rear chase on per-group copies of the amber material
Closure frames are rendered so the reviewer can measure each loop seam. Proposed sequence ticks
(owner decides at gate A): move 40 ms, idle 80 ms. Pattern of tools/cinder_animation.py; the belt
geometry is recomputed for the longer MHQ running gear (mhq_visuals.LENGTH/WIDTH, imported unchanged).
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
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
STATIC = MOD / 'art/source/mobile-hq/mhq.blend'
SOURCE = MOD / 'art/source/mobile-hq/mhq-animated.blend'
OUT = MOD / 'art/mobile-hq-animation'
SIZE = 160
FACINGS = tuple(range(0, 32, 4))
LAYERS = {'rest': (0,), 'move': tuple(range(1, 9)), 'move-closure': (9,),
          'idle': tuple(range(21, 37)), 'idle-closure': (37,)}
TICKS_MS = {'move': 40, 'idle': 80}
BLINK = {'front': (2, 3), 'keep': (7, 8), 'rear': (12, 13)}   # idle steps with the lamp group lit
BLINK_STRENGTH, LAMP_STRENGTH = 3.0, .5
STATE = {}
SCENE = None


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


RENDERERS = (Path(__file__), HERE / 'mhq_visuals.py', HERE / 'directorate_expansion_visuals.py',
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
    if SCENE.get('fc_asset') != 'mhq':
        raise ValueError('Wrong source asset')
    return SCENE


def load_source():
    s = append_source(SOURCE)
    if s.get('fc_animation_version') != 1:
        raise ValueError('Not a mobile HQ animation source')
    if s.get('fc_static_source_sha256') != sha(STATIC):
        raise ValueError('Accepted static source changed since the animation was prepared')
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(SOURCE)}


def curves(o):
    for layer in o.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


def keys(o, frame, location=None, rotation=None):
    for prop, value in [('location', location), ('rotation_euler', rotation)]:
        if value is not None:
            setattr(o, prop, value)
            o.keyframe_insert(data_path=prop, frame=frame, group=o.get('fc_control', 'MHQ'))


def prepare_source():
    """Append the accepted model, add controls and actions, save a NEW library."""
    if SOURCE.exists():
        raise FileExistsError('Animated source exists; load it instead of rebuilding')
    previous = bpy.context.window.scene
    s = append_source(STATIC)
    visuals = _load('mhq_static_contract', HERE / 'mhq_visuals.py')
    b = _load('mhq_animation_studio', HERE / 'refine_visuals.py')
    try:
        bpy.context.window.scene = s
        s.name = 'FC Mobile HQ animated offline source'
        b.MATS = {m.get('fc_material'): m for o in s.objects for m in getattr(o.data, 'materials', [])
                  if m and m.get('fc_material')}
        ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
        sweep = next(o for o in s.objects if o.get('fc_root') == 'sweep')
        original = list(s.objects)

        def control(name, parent, loc=(0, 0, 0)):
            o = b.empty('MHQ ' + name, parent)
            o.location = loc
            o['fc_control'] = name
            return o

        chassis = control('Suspension', ground)
        gear = {'track belt bed', 'road wheel', 'wheel hub', 'top track grouser',
                'bottom track grouser', 'end belt tread'}
        for o in original:
            if o.parent == ground and o.get('fc_part') not in gear and o is not chassis:
                o.parent = chassis   # identity rest transforms: placement preserved
        # Racetrack belt through the running_gear() shoe heights (top .66, bottom .105).
        radius, centre = .2775, .3825
        half = visuals.LENGTH*.48 - radius
        x_track = visuals.WIDTH/2 - .22
        perimeter = 4*half + math.tau*radius
        pitch = perimeter/28

        def belt(distance, x):
            d = distance % perimeter
            if d < 2*half:
                y, z, angle = -half + d, centre + radius, 0
            elif d < 2*half + math.pi*radius:
                a = (d - 2*half)/radius
                y, z, angle = half + radius*math.sin(a), centre + radius*math.cos(a), -a
            elif d < 4*half + math.pi*radius:
                y, z, angle = half - (d - 2*half - math.pi*radius), centre - radius, -math.pi
            else:
                a = (d - 4*half - math.pi*radius)/radius
                y, z, angle = -half - radius*math.sin(a), centre - radius*math.cos(a), -math.pi - a
            return (x, y, z), (angle, 0, 0)

        for o in original:
            if o.get('fc_part') == 'end belt tread':
                o.hide_render = o.hide_viewport = True
                o['fc_preserved_static_detail'] = True
        for side in (-1, 1):
            x = side*x_track
            shoes = [o for o in original if o.get('fc_part') in ('top track grouser', 'bottom track grouser')
                     and o.location.x*side > 0]
            if len(shoes) != 26:
                raise ValueError('Unexpected shoe count')
            for _ in range(2):
                shoes.append(b.box('MHQ end circulating shoe', (x, 0, .66), (.56, .11, .045), 'edge', ground, .008))
            for j, o in enumerate(shoes):
                o['fc_control'] = 'Circulating track'
                o.data.materials.clear()
                o.data.materials.append(b.MATS['edge'])
                for k in range(33):
                    loc, rot = belt(j*pitch - pitch*k/32, x)
                    keys(o, 1 + k/4, location=loc, rotation=rot)
                loc, rot = belt(j*pitch, x)
                for frame in (0, 20, 21, 37):
                    keys(o, frame, location=loc, rotation=rot)
        for o in original:
            if o.get('fc_part') in ('road wheel', 'wheel hub'):
                o['fc_control'] = 'Road wheel rotation'
                rest = o.rotation_euler.copy()
                for frame, phase in [(0, 0), (1, 0), (9, 1), (20, 0), (21, 0), (37, 0)]:
                    keys(o, frame, rotation=(rest.to_matrix() @ Matrix.Rotation(-phase*math.tau/20, 3, 'Z')).to_euler())
        for k in range(9):
            phase = math.tau*k/8
            keys(chassis, 1 + k, location=(0, 0, .012*math.sin(phase)),
                 rotation=(.006*math.sin(phase), .003*math.sin(phase*2), 0))
        for frame in (0, 20, 21, 37):
            keys(chassis, frame, location=(0, 0, 0), rotation=(0, 0, 0))
        # Idle: the crossed paddles are 4-fold symmetric, so a quarter turn closes the loop.
        sweep['fc_control'] = 'Sweep rotation'
        rest = sweep.rotation_euler.copy()
        for frame in (0, 9, 20):
            keys(sweep, frame, rotation=rest)
        for k in range(17):
            keys(sweep, 21 + k, rotation=(rest.x, rest.y, rest.z + math.pi/2*k/16))
        # Lamp chase: each group gets its own copy of the amber material, keyed on emission.
        lenses = [o for o in s.objects if o.get('fc_blink') == 'lamp']
        if len(lenses) != 6:
            raise ValueError('Expected six tagged lamps')
        for group, lit in BLINK.items():
            mat = b.material('MHQ amber ' + group, (1, .25, .025), .05, .55, False, LAMP_STRENGTH)
            mat['fc_material'] = 'amber'
            mat['fc_blink_group'] = group
            strength = mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
            for frame in list(range(0, 21)) + list(range(21, 38)):
                strength.default_value = BLINK_STRENGTH if frame - 21 in lit else LAMP_STRENGTH
                strength.keyframe_insert('default_value', frame=frame)
            for fc in curves(mat.node_tree):
                for point in fc.keyframe_points:
                    point.interpolation = 'CONSTANT'
            for o in lenses:
                y = o.matrix_world.translation.y
                if {'front': y < -1.2, 'keep': -1.2 <= y <= 1.2, 'rear': y > 1.2}[group]:
                    o.data.materials[0] = mat
                    o['fc_blink_group'] = group
        if sorted(o['fc_blink_group'] for o in lenses) != ['front', 'front', 'keep', 'keep', 'rear', 'rear']:
            raise ValueError('Lamp groups not two per group')
        for o in s.objects:
            if o.animation_data and o.animation_data.action:
                o.animation_data.action.name = 'MHQ / ' + o.get('fc_control', o.name)
                for fc in curves(o):
                    if o.get('fc_control') == 'Circulating track' and fc.data_path == 'rotation_euler' \
                            and fc.array_index == 0:
                        points = [p for p in fc.keyframe_points if 1 <= p.co.x <= 9]
                        for a, z in zip(points, points[1:]):
                            while z.co.y - a.co.y > math.pi:
                                z.co.y -= math.tau
                            while z.co.y - a.co.y < -math.pi:
                                z.co.y += math.tau
                    for point in fc.keyframe_points:
                        point.interpolation = 'LINEAR'
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_animation_notes'] = 'Rest 0; Move 1-8 (closure 9); Idle 21-36 (closure 37). Offline review only.'
        s['fc_clips'] = json.dumps(LAYERS)
        s.frame_start, s.frame_end = 0, 37
        s.cycles.use_animated_seed = False
        for name, frame in [('REST', 0), ('MOVE start', 1), ('MOVE closure', 9),
                            ('IDLE start', 21), ('IDLE closure', 37)]:
            s.timeline_markers.new(name, frame=frame)
        s.frame_set(0)
        bpy.context.view_layer.update()
        bpy.data.libraries.write(str(SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(SOURCE), 'objects': len(s.objects), 'sha256': sha(SOURCE)}
    finally:
        bpy.context.window.scene = previous


def render(output=OUT, samples=False):
    """Render every clip frame at 8 facings (samples: steps 0, 2, 4 and last only)."""
    ready()
    if SCENE is None:
        raise RuntimeError('Load source first')
    output = Path(output)
    if output.exists():
        raise FileExistsError('Choose a fresh output directory')
    output.mkdir(parents=True)
    jobs = [(layer, facing, step, frame) for layer, frames in LAYERS.items()
            for facing in FACINGS for step, frame in enumerate(frames)
            if not samples or step in (0, 2, 4, len(frames) - 1)]
    s = SCENE
    ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
    previous = bpy.context.window.scene
    ground_rest = ground.rotation_euler.copy()
    STATE.clear()
    STATE.update(running=True, done=0, total=len(jobs), error=None, outputs=[], samples=samples,
                 source_sha256=sha(SOURCE), static_source_sha256=sha(STATIC),
                 scripts={p.name: sha(p) for p in RENDERERS}, blender=bpy.app.version_string,
                 frame_size=SIZE, ticks_ms=TICKS_MS, layers=LAYERS, facings=FACINGS)

    def status():
        tmp = output / 'render-status.tmp'
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(output / 'render-status.json')

    try:
        status()
        bpy.context.window.scene = s
        s.render.resolution_x = s.render.resolution_y = SIZE
        s.render.resolution_percentage = 100
        for layer, facing, step, frame in jobs:
            s.frame_set(frame)
            ground.rotation_euler.z = ground_rest.z + math.radians(facing*11.25)
            path = output / 'frames' / layer / f'{facing:02d}' / f'{step:02d}.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
            STATE['done'] += 1
            if STATE['done'] % 20 == 0:
                status()
        STATE['running'] = False
    except Exception:
        STATE.update(running=False, error=traceback.format_exc())
        raise
    finally:
        s.frame_set(0)
        ground.rotation_euler = ground_rest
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
