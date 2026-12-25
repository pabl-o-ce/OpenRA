"""Sagger Troop Carrier (FC.SAGGER) offline animation: prepare once from the accepted static, then render.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- prepare [--source DRAFT]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --output NEW_DIR [--samples] [--source DRAFT]

Static accepted by the owner 2026-12-24 (GitHub #25, gate S): art/source/sagger/sagger.blend is appended,
never written. Owner decisions for step A: the rear ramp swings open (4 x 80 ms) and snaps shut; the
Scout muzzle flash is reused; the death burst is a follow-up. Idle is one frame, recoil is the engine's.
  rest   frame 0               the accepted pose
  move   frames 1-8, closure 9 circulating belt (racetrack method of tools/mhq_animation.py, adapted to the
                               Sagger gear), one wheel facet, suspension bob; 40 ms
  body   frames 0, 11-14       turret hidden: closed (runtime idle), then the ramp at RAMP_ANGLES
  turret frame 0               turret alone, pivot at x,y = 0
  wreck  frame 14              soot, hull flattened, turret sunk, ramp hanging open
tools/flue_animation.py is loaded unchanged and driven through its module globals (STATIC, SOURCE, OUT,
LAYERS, TICKS_MS, RENDERERS, append_source, prepare_source); its render(), layer posing, receipts and
geometry() are used as they are.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import math
import sys

import bpy
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


a = _load('flue_animation_saggerhost', HERE / 'flue_animation.py')
contract = _load('sagger_static_contract', HERE / 'sagger_visuals.py')
b = a.b
STATIC = MOD / 'art/source/sagger/sagger.blend'
SOURCE = MOD / 'art/source/sagger/sagger-animated.blend'
OUT = MOD / 'art/sagger-animation'
RAMP_ANGLES = (-31, -62, -94, contract.RAMP_OPEN)
RAMP_FRAMES = (11, 12, 13, 14)
HOLD = (0, 10, 14)            # frames at the rest pose around the move clip
GEAR = {'track belt bed', 'road wheel', 'wheel hub', 'top track grouser', 'bottom track grouser',
        'end belt tread'}


def append_source(path):
    a.ready()
    if a.SCENE is not None:
        raise RuntimeError('Load in a fresh module')
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected exactly one owned scene')
        dst.scenes = src.scenes
    a.SCENE = dst.scenes[0]
    if a.SCENE.get('fc_asset') != 'sagger':
        raise ValueError('Wrong source asset')
    return a.SCENE


def curves(o):
    for layer in o.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


def prepare_source():
    """Append the accepted model, add controls and actions, save a NEW library."""
    if a.SOURCE.exists():
        raise FileExistsError('Animated source exists; load it instead of rebuilding')
    previous = bpy.context.window.scene
    s = append_source(STATIC)
    keys = a.keys
    try:
        bpy.context.window.scene = s
        s.name = 'FC Sagger animated offline source'
        b.MATS = {m.get('fc_material'): m for o in s.objects for m in getattr(o.data, 'materials', [])
                  if m and m.get('fc_material')}
        ground, ramp = a.root(s, 'ground'), a.root(s, 'ramp')
        original = list(s.objects)
        chassis = b.empty('Sagger Suspension', ground)
        chassis['fc_control'], chassis['fc_layer_part'] = 'Suspension', 'base'
        for o in original:
            if o.parent == ground and o.get('fc_part') not in GEAR:
                o.parent = chassis   # identity rest transforms: placement preserved

        # Racetrack belt through the running_gear() shoe heights (top .66, bottom .105).
        radius, centre = .2775, .3825
        half = contract.LENGTH*.48 - radius
        x_track = contract.WIDTH/2 - .22
        perimeter = 4*half + math.tau*radius
        pitch = perimeter/28

        def belt(distance, x):
            d = distance % perimeter
            if d < 2*half:
                y, z, angle = -half + d, centre + radius, 0
            elif d < 2*half + math.pi*radius:
                t = (d - 2*half)/radius
                y, z, angle = half + radius*math.sin(t), centre + radius*math.cos(t), -t
            elif d < 4*half + math.pi*radius:
                y, z, angle = half - (d - 2*half - math.pi*radius), centre - radius, -math.pi
            else:
                t = (d - 4*half - math.pi*radius)/radius
                y, z, angle = -half - radius*math.sin(t), centre - radius*math.cos(t), -math.pi - t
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
                o = b.box('Sagger end circulating shoe', (x, 0, .66), (.56, .11, .045), 'edge', ground, .008)
                o['fc_layer_part'], o['fc_part'] = 'base', 'end circulating shoe'
                shoes.append(o)
            for j, o in enumerate(shoes):
                o['fc_control'] = 'Circulating track'
                o.data.materials.clear()
                o.data.materials.append(b.MATS['edge'])
                for k in range(33):
                    loc, rot = belt(j*pitch - pitch*k/32, x)
                    keys(o, 1 + k/4, location=loc, rotation=rot)
                loc, rot = belt(j*pitch, x)
                for frame in HOLD:
                    keys(o, frame, location=loc, rotation=rot)
        for o in original:
            if o.get('fc_part') in ('road wheel', 'wheel hub'):
                o['fc_control'] = 'Road wheel rotation'
                rest = o.rotation_euler.copy()
                for frame, phase in [(1, 0), (9, 1)] + [(f, 0) for f in HOLD]:
                    keys(o, frame, rotation=(rest.to_matrix() @ Matrix.Rotation(-phase*math.tau/20, 3, 'Z')).to_euler())
        for k in range(9):
            phase = math.tau*k/8
            keys(chassis, 1 + k, location=(0, 0, .012*math.sin(phase)),
                 rotation=(.006*math.sin(phase), .003*math.sin(phase*2), 0))
        for frame in HOLD:
            keys(chassis, frame, location=(0, 0, 0), rotation=(0, 0, 0))
        ramp['fc_control'] = 'Rear ramp'
        for frame, angle in [(0, 0), (10, 0)] + list(zip(RAMP_FRAMES, RAMP_ANGLES)):
            keys(ramp, frame, rotation=(math.radians(angle), 0, 0))
        for o in s.objects:
            if o.animation_data and o.animation_data.action:
                o.animation_data.action.name = 'Sagger / ' + o.get('fc_control', o.name)
                for fc in curves(o):
                    if o.get('fc_control') == 'Circulating track' and fc.data_path == 'rotation_euler' \
                            and fc.array_index == 0:
                        points = [p for p in fc.keyframe_points if 1 <= p.co.x <= 9]
                        for p, q in zip(points, points[1:]):
                            while q.co.y - p.co.y > math.pi:
                                q.co.y -= math.tau
                            while q.co.y - p.co.y < -math.pi:
                                q.co.y += math.tau
                    for point in fc.keyframe_points:
                        point.interpolation = 'LINEAR'
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = a.sha(STATIC)
        s['fc_animation_notes'] = 'Rest 0; Move 1-8 (closure 9); Ramp 11-14. Body/turret/wreck layers posed at render time.'
        s['fc_clips'] = json.dumps(a.LAYERS)
        s['fc_ramp_angles'] = RAMP_ANGLES
        s.frame_start, s.frame_end = 0, 14
        s.cycles.use_animated_seed = False
        for name, frame in [('REST', 0), ('MOVE start', 1), ('MOVE closure', 9), ('RAMP opening', 11), ('RAMP open', 14)]:
            s.timeline_markers.new(name, frame=frame)
        s.frame_set(0)
        bpy.context.view_layer.update()
        a.SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(a.SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(a.SOURCE), 'objects': len(s.objects), 'sha256': a.sha(a.SOURCE)}
    finally:
        bpy.context.window.scene = previous


a.STATIC, a.SOURCE, a.OUT = STATIC, SOURCE, OUT
a.LAYERS = {'rest': (0,), 'move': tuple(range(1, 9)), 'move-closure': (9,),
            'body': (0,) + RAMP_FRAMES, 'turret': (0,), 'wreck': (14,)}
a.TICKS_MS = {'move': 40, 'ramp': 80}
a.RENDERERS = (Path(__file__), HERE / 'sagger_visuals.py') + a.RENDERERS
a.append_source, a.prepare_source = append_source, prepare_source


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--samples', action='store_true')
    parser.add_argument('--source', type=Path, default=SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.SOURCE = args.source.resolve()
    if args.command == 'prepare':
        print(json.dumps(prepare_source()))
    else:
        a.load_source()
        print(json.dumps(a.render(args.output, args.samples)))
