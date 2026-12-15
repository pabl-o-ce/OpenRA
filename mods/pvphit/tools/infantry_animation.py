"""Infantry Phase 2: offline Line Trooper animation on the shared skeleton.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- prepare [--source-dir DIR]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --output NEW_DIR [--verify]

prepare appends the reviewed static trooper.blend, adds effect objects (drawn-in muzzle flash,
flames, charred copies, electric arcs, a helmet pivot) and keys EVERY pivot and effect on EVERY
clip frame, so no clip can bleed into another. The result is saved as a NEW trooper-animated.blend;
render loads only that saved source. Effects are hidden at rest, so stand frames reproduce the
accepted Phase 1 rest renders. Owner decisions 2026-12-03: 64x64 frame, 8 facings, no prone,
single-facing idles, 3 deaths + crushed, muzzle flash drawn into shoot.
Offline review art only: no runtime sprites, sequences, rules or sounds.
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
from mathutils import Euler, Matrix, Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
STATIC = MOD/'art/source/army-expansion-infantry/trooper.blend'
SOURCE_DIR = MOD/'art/source/army-expansion-infantry'
FRAME, ICON_RENDER = 64, 192
FACINGS = tuple(range(8))
# clip -> (first timeline frame, length, facings, proposed tick ms)
CLIPS = {'stand': (0, 1, FACINGS, None), 'run': (10, 6, FACINGS, 100), 'shoot': (20, 6, FACINGS, 80),
         'idle1': (30, 14, (0,), 120), 'idle2': (50, 14, (0,), 120), 'die1': (70, 10, (0,), 80),
         'die2': (90, 12, (0,), 80), 'die3': (110, 12, (0,), 80), 'die-crushed': (130, 6, (0,), 80)}
FLASH_STEPS = (1, 3)        # shoot steps that draw the muzzle flash
ICON_FACING = 1
spec = importlib.util.spec_from_file_location('infantry_animation_studio', HERE/'refine_visuals.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
SCENE = None


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_path():
    return SOURCE_DIR/'trooper-animated.blend'


def ready():
    if bpy.app.is_job_running('RENDER'):
        raise RuntimeError('Another render batch is active')
    if bpy.context.mode != 'OBJECT':
        raise RuntimeError('Leave edit/sculpt mode first')


def append(path):
    global SCENE
    ready()
    if SCENE is not None:
        raise RuntimeError('Load in a fresh Blender process')
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected exactly one owned scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'trooper':
        raise ValueError('Wrong source asset')
    return SCENE


# ---------------------------------------------------------------- poses
def pivots(s):
    return {o['fc_pivot']: o for o in s.objects if o.get('fc_pivot')}


def fall(t):
    """Sideways collapse fraction 0..1 -> body (rotation, location). Ends on the Phase 1 lying pose
    that is known to fit 64 px; the slide keeps the corpse centred on the ground anchor."""
    t = max(0., min(1., t))
    e = t*t*(3-2*t)
    s = e+.8*e*(1-e)   # slide leads the rotation mid-fall (else the head leaves the frame), no overshoot
    return (0, e*math.pi/2, 0), (-1.06*s, .25*s, .17*e)


def pose_for(clip, step):
    """Pivot deltas (rotation adds to rest, location replaces rest when given) for one clip frame."""
    rot, loc, scale = {}, {}, {}

    def r(name, x=0, y=0, z=0):
        a = rot.get(name, (0, 0, 0))
        rot[name] = (a[0]+x, a[1]+y, a[2]+z)
    if clip == 'run':
        ph = 2*math.pi*step/6
        sw, c = math.sin(ph), math.cos(ph)
        r('torso', .16); r('head', -.08)
        r('hip_l', -.55*sw); r('hip_r', .55*sw)
        r('knee_l', .35+.35*c); r('knee_r', .35-.35*c)
        r('shoulder_l', .18*sw); r('shoulder_r', -.10*sw)
        loc['body'] = (0, 0, .05*abs(c))
    elif clip == 'shoot':
        kick = {0: 0, 1: 1, 2: .35, 3: 1, 4: .3, 5: 0}[step]
        brace = 0 if step == 5 else 1
        r('torso', .08*brace-.07*kick); r('head', .04*brace-.04*kick)
        r('hip_l', -.18*brace); r('hip_r', .12*brace); r('knee_l', .10*brace)
        r('weapon', -.10*kick); r('shoulder_r', -.05*kick); r('shoulder_l', -.05*kick)
    elif clip == 'idle1':
        # Checks the wrist gauge: the left arm swings out and up across the chest (readable from
        # the front, which is the single idle facing), the head turns down toward it.
        k = {0: 0, 1: .3, 2: .7, 3: 1}.get(step, 1 if step <= 9 else {10: .7, 11: .4, 12: .15, 13: 0}[step])
        r('shoulder_l', -.55*k, .55*k); r('elbow_l', -1.0*k)
        r('head', .30*k, 0, -.35*k)
        if 4 <= step <= 9:
            r('head', .05*math.sin(step*1.3))   # reading the gauge
    elif clip == 'idle2':
        ends = step in (0, 13)   # exact rest at both ends (sin(pi) is not exactly 0)
        k = 0 if ends else math.sin(math.pi*step/13)
        # Shifts the carbine (muzzle up, visible from the front) and twists the shoulders.
        r('weapon', -.45*k, 0, .20*k); r('torso', 0, 0, 0 if ends else .30*math.sin(2*math.pi*step/13))
        r('shoulder_l', -.15*k); r('shoulder_r', -.25*k); r('head', 0, 0, -.20*k)
    elif clip in ('die1', 'die2', 'die3'):
        n = CLIPS[clip][1]
        start = {'die1': 3, 'die2': 5, 'die3': 6}[clip]
        t = (step-start)/(n-2-start)
        if step < start:   # hit reaction before the fall
            k = (step+1)/start
            if clip == 'die1':
                r('torso', -.30*k); r('head', -.25*k); r('knee_l', .30*k); r('knee_r', .20*k)
            elif clip == 'die2':
                r('torso', .20*math.sin(step*1.7)); r('shoulder_l', -.9*k); r('shoulder_r', -.8*k)
                r('elbow_l', -.6*k); r('elbow_r', -.6*k); r('head', .25*k)
            else:
                j = (-1)**step
                r('torso', -.12*j, .06*j); r('head', .10*j); r('shoulder_l', .5+.2*j); r('shoulder_r', .5-.2*j)
                r('hip_l', .10*j); r('hip_r', -.10*j)
        rb, lb = fall(t)
        r('body', *rb)
        loc['body'] = lb
        if step >= start:
            r('hip_l', .3*min(1, t)); r('knee_l', .4*min(1, t))
            r('shoulder_l', -.6*min(1, t)); r('shoulder_r', .4*min(1, t))
            if step == n-2:   # settle bounce, final frame holds
                r('torso', -.04)
    elif clip == 'die-crushed':
        # Flattened in place: tipping over cannot fit 64 px mid-fall (draft 1), so the body is
        # pressed down and splayed, ending as flat plates and limbs.
        k = {0: .5, 1: .8, 2: .95, 3: 1, 4: 1, 5: 1}[step]
        scale['body'] = (1+.30*k, 1+.30*k, 1-.80*k)
        loc['body'] = (0, .32*k, 0)   # splayed legs reach toward the camera; keep them in frame
        r('shoulder_l', 0, -1.2*k); r('shoulder_r', 0, 1.2*k); r('hip_l', 0, -.5*k); r('hip_r', 0, .5*k)
        r('head', .5*k)
    return rot, loc, scale


def apply_pose(s, clip, step):
    p = pivots(s)
    for o in p.values():
        o.rotation_euler = tuple(o['fc_rest'])
        o.location = tuple(o['fc_rest_loc'])
        o.scale = (1, 1, 1)
    rot, loc, scale = pose_for(clip, step)
    for name, d in rot.items():
        e = p[name].rotation_euler
        p[name].rotation_euler = (e.x+d[0], e.y+d[1], e.z+d[2])
    for name, v in loc.items():
        base = Vector(p[name]['fc_rest_loc'])
        p[name].location = base+Vector(v)
    for name, v in scale.items():
        p[name].scale = v


# ---------------------------------------------------------------- effects
def effects_visible(clip, step):
    """Which effect groups render on this clip frame."""
    on = set()
    if clip == 'shoot' and step in FLASH_STEPS:
        on.add('flash')
    if clip == 'die2':
        if 1 <= step <= 9:
            on.add('flame-a' if step % 2 else 'flame-b')
        for group, first in (('char-1', 3), ('char-2', 5), ('char-3', 7)):
            if step >= first:
                on.add(group)
    if clip == 'die3' and 1 <= step <= 8:
        on.add(('arc-a', 'arc-b', 'arc-c')[step % 3])
        if step <= 5:
            on.add(('arc-b', 'arc-c', 'arc-a')[step % 3])
    return on


def emissive(name, color, strength):
    m = b.material(name, color, 0, .5, False, strength)
    m['fc_material'] = name
    return m


def prepare(source_dir):
    global SOURCE_DIR
    SOURCE_DIR = source_dir
    out = source_path()
    if out.exists():
        raise FileExistsError('Animated source exists; render loads it instead')
    previous = bpy.context.window.scene
    s = append(STATIC)
    try:
        bpy.context.window.scene = s
        s.name = 'FC Infantry Line Trooper animated'
        p = pivots(s)
        parts = {o['fc_part']: o for o in s.objects if o.get('fc_part')}
        flash_mat = emissive('flash', (1, .78, .35), 9)
        flame_mat = emissive('flame', (1, .38, .05), 6)
        arc_mat = emissive('arc', (.30, .85, 1), 9)
        soot = b.material('Expansion soot', (.036, .031, .027), .1, .96, True)
        soot['fc_material'] = 'soot'

        def effect(name, group, parent, loc, size, mat, rot=(0, 0, 0)):
            bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
            o = bpy.context.object
            o.scale = size
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            o.rotation_euler = rot
            o.name = 'FC2 infantry effect '+name
            o.data.materials.append(mat)
            o.parent = parent
            o['fc_effect'] = group
            return o

        # Helmet pivot: identity under the head, so rest world transforms are unchanged exactly.
        helmet = b.empty('infantry pivot helmet', p['head'])
        helmet['fc_pivot'] = 'helmet'
        helmet['fc_rest'], helmet['fc_rest_loc'] = [0, 0, 0], [0, 0, 0]
        for name in ('helmet', 'helmet ridge', 'visor', 'work lamp'):
            parts[name].parent = helmet
        # Drawn-in muzzle flash: a small star at the barrel tip (carbine barrel ends near y -0.47).
        for i, (size, rot) in enumerate((((.05, .30, .05), (0, 0, 0)), ((.22, .05, .05), (0, 0, .5)),
                                         ((.05, .05, .22), (.5, 0, 0)))):
            effect(f'muzzle flash {i}', 'flash', p['weapon'], (0, -.58, .02), size, flash_mat, rot)
        # Flames flicker in two alternating sets.
        for i, (pv, loc) in enumerate((('torso', (.14, -.17, .30)), ('torso', (-.16, -.12, .50)),
                                       ('knee_l', (0, -.12, -.15)), ('knee_r', (0, -.12, -.30)),
                                       ('head', (.10, -.10, .40)), ('hips', (-.12, -.14, .02)))):
            effect(f'flame {i}', 'flame-a' if i % 2 else 'flame-b', p[pv], loc, (.09, .05, .20), flame_mat,
                   (0, .3*(-1)**i, 0))
        # Electric arcs: three zigzag sets around the body.
        arcs = {'arc-a': ('torso', (.30, -.05, .25)), 'arc-b': ('hips', (-.28, -.05, -.20)),
                'arc-c': ('head', (.0, -.05, .55))}
        for group, (pv, (x, y, z)) in arcs.items():
            for j in range(3):
                effect(f'{group} {j}', group, p[pv], (x+.06*(-1)**j, y, z+.09*j), (.025, .025, .14), arc_mat,
                       (0, .7*(-1)**j, 0))
        # Charred copies: same mesh, object-level soot material, revealed in three stages.
        stages = {'char-1': ('thigh', 'shin', 'boot'), 'char-2': ('pelvis', 'upper arm', 'forearm', 'carbine'),
                  'char-3': ('chest', 'belly', 'back cell', 'shoulder', 'helmet', 'visor', 'neck', 'rebreather',
                             'work lamp')}
        for o in [o for o in s.objects if o.get('fc_part') and o.type == 'MESH']:
            group = next((g for g, keys in stages.items() if any(o['fc_part'].startswith(k) for k in keys)), None)
            if group is None:
                continue
            c = o.copy()
            s.collection.objects.link(c)
            c.name = 'FC2 infantry charred '+o['fc_part']
            del c['fc_part']
            c['fc_effect'] = group
            for slot in c.material_slots:
                slot.link = 'OBJECT'
                slot.material = soot
            o['fc_char_group'] = group
        bpy.context.view_layer.update()

        effects = [o for o in s.objects if o.get('fc_effect')]
        charred_originals = [o for o in s.objects if o.get('fc_char_group')]
        animated = list(pivots(s).values())
        for clip, (first, length, _, _) in CLIPS.items():
            for step in range(length):
                frame = first+step
                apply_pose(s, clip, step)
                if clip == 'die1' and step >= 3:   # helmet pops off and lands beside the head
                    k = min(1, (step-3)/4)
                    helmet.location = (.14*k, -.24*k+.10*k*k, .22*math.sin(math.pi*min(1, k*1.3)))
                    helmet.rotation_euler = (0, 0, 1.2*k)
                else:
                    helmet.location, helmet.rotation_euler = (0, 0, 0), (0, 0, 0)
                for o in animated:
                    for prop in ('location', 'rotation_euler', 'scale'):
                        o.keyframe_insert(prop, frame=frame, group='infantry pose')
                visible = effects_visible(clip, step)
                for o in effects:
                    o.hide_render = o['fc_effect'] not in visible
                    o.keyframe_insert('hide_render', frame=frame)
                for o in charred_originals:
                    o.hide_render = o['fc_char_group'] in visible
                    o.keyframe_insert('hide_render', frame=frame)
        for o in animated+effects+charred_originals:
            for fc in curves(o):
                for point in fc.keyframe_points:
                    point.interpolation = 'CONSTANT'
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_clips'] = json.dumps({k: list(v[:2]) for k, v in CLIPS.items()})
        s['fc_animation_notes'] = ('Every pivot and effect is keyed on every clip frame (constant). '
                                   'Muzzle flash drawn into shoot steps 1 and 3. Offline review only.')
        s.render.fps = 25
        s.frame_start, s.frame_end = 0, max(f+n-1 for f, n, _, _ in CLIPS.values())
        s.cycles.use_animated_seed = False
        for clip, (first, _, _, _) in CLIPS.items():
            s.timeline_markers.new(clip.upper(), frame=first)
        s.frame_set(0)
        out.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(out), {s}, fake_user=True, compress=True)
        return {'source': str(out), 'objects': len(s.objects), 'effects': len(effects), 'sha256': sha(out)}
    finally:
        bpy.context.window.scene = previous


def curves(o):
    action = o.animation_data.action
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


# ---------------------------------------------------------------- render
def jobs(verify):
    if verify:
        return [('stand', 0, 0), ('run', 2, 3), ('shoot', 1, 1), ('idle1', 0, 6), ('die1', 0, 9),
                ('die2', 0, 6), ('die3', 0, 3), ('die-crushed', 0, 5), ('icon', ICON_FACING, 0)]
    out = [(clip, f, k) for clip, (_, n, facings, _) in CLIPS.items() for f in facings for k in range(n)]
    return out+[('icon', ICON_FACING, 0)]


def render(output, verify=False):
    ready()
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    if verify and (MOD/'art') in output.parents:
        raise ValueError('Verification renders must be written outside the art tree')
    s = append(source_path())
    if s.get('fc_animation_version') != 1 or s.get('fc_static_source_sha256') != sha(STATIC):
        raise ValueError('Animated source does not match the reviewed static trooper.blend')
    work = jobs(verify)
    output.mkdir(parents=True)
    state = {'running': True, 'done': 0, 'total': len(work), 'error': None, 'outputs': [], 'verify': verify,
             'source_sha256': sha(source_path()), 'static_source_sha256': sha(STATIC),
             'scripts': {p.name: sha(p) for p in (Path(__file__), HERE/'refine_visuals.py')},
             'blender': bpy.app.version_string, 'frame': FRAME,
             'clips': {k: {'first': v[0], 'length': v[1], 'facings': list(v[2]), 'tick_ms': v[3]}
                       for k, v in CLIPS.items()},
             'flash_steps': list(FLASH_STEPS), 'icon_facing': ICON_FACING, 'anchor_px': None}

    def status():
        tmp = output/'render-status.tmp'
        tmp.write_text(json.dumps(state, indent=2)+'\n')
        tmp.replace(output/'render-status.json')

    previous = bpy.context.window.scene
    root = next(o for o in s.objects if o.get('fc_root') == 'ground')
    cam = s.camera
    cam_rest = (cam.location.copy(), cam.data.ortho_scale)
    try:
        bpy.context.window.scene = s
        s.frame_set(0)
        bpy.context.view_layer.update()
        v = world_to_camera_view(s, cam, Vector((0, 0, 0)))
        state['anchor_px'] = [round(v.x*FRAME, 2), round((1-v.y)*FRAME, 2)]
        for clip, facing, step in work:
            if clip == 'icon':
                s.frame_set(0)
                s.render.resolution_x = s.render.resolution_y = ICON_RENDER
                cam.location.z = cam_rest[0].z+.55   # head-and-shoulders portrait
                cam.data.ortho_scale = 1.6
                rel = 'icon-render.png'
            else:
                s.frame_set(CLIPS[clip][0]+step)
                s.render.resolution_x = s.render.resolution_y = FRAME
                cam.location, cam.data.ortho_scale = cam_rest[0].copy(), cam_rest[1]
                rel = f'frames/{clip}/{facing}/{step:02d}.png'
            root.rotation_euler.z = math.radians(facing*45)
            path = output/rel
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            state['outputs'].append(rel)
            state['done'] += 1
        state['running'] = False
    except Exception:
        state.update(running=False, error=traceback.format_exc())
        raise
    finally:
        cam.location, cam.data.ortho_scale = cam_rest[0], cam_rest[1]
        root.rotation_euler.z = 0
        s.render.resolution_x = s.render.resolution_y = FRAME
        bpy.context.window.scene = previous
        status()
    return {k: state[k] for k in ('done', 'total', 'error', 'anchor_px')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source-dir', type=Path, default=SOURCE_DIR,
                        help='draft directory for trooper-animated.blend (default: the reviewed source dir)')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    SOURCE_DIR = args.source_dir.resolve()
    if args.command == 'prepare':
        print(json.dumps(prepare(SOURCE_DIR)))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        print(json.dumps(render(args.output, args.verify)))
