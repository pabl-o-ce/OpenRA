"""Kiln Warden Phase C: offline animation of the three metal Wardens on their armature.

Blender CLI only (never against a live session), one unit per process:
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- prepare --unit UNIT [--source-dir DIR]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --unit UNIT --output NEW_DIR [--verify]

prepare appends the accepted static metal source (art/source/army-expansion-infantry/warden-metal/
UNIT.blend, never modified) and saves a NEW UNIT-animated.blend with:
  - a helmet bone (a copy of the head bone, so rest transforms are unchanged) carrying the helmet shell,
  - effects hidden at rest: drawn-in muzzle flash (Trooper amber, Breacher cyan bolt plus a coil pulse),
    flames, cyan arcs, and soot copies of every part (revealed in three stages for the burn death),
  - every pose bone and effect keyed on every clip frame (constant), so clips cannot bleed.
Poses are written as world-axis joint rotations (the semantics of the earlier pivot skeleton) and
converted to bone-local rotations: Q = M^-1 R M, with M the bone's rest matrix. Bones without a pose
entry stay exactly at zero, so stand reproduces the accepted rest renders.
render loads only the saved animated source; frames are rendered 4x (320 px) and downscaled to 80 px
with the Phase A recipe. Clip design (owner, 2026-12-03): stand, run, shoot (not the Engineer),
two single-facing idles, die1 shot/explosion, die2 burned, die3 electrocuted, die-crushed, icon.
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

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
spec = importlib.util.spec_from_file_location('warden_render_kit', HERE/'infantry_warden_visuals.py')
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
STATIC_DIR = MOD/'art/source/army-expansion-infantry/warden-metal'
SOURCE_DIR = STATIC_DIR
UNITS = ('trooper', 'breacher', 'engineer')
FRAME, SUPER, ICON_RENDER = w.FRAME, w.SUPER, 192
FACINGS = tuple(range(8))
ALL_CLIPS = {'stand': (0, 1, FACINGS, None), 'run': (10, 6, FACINGS, 100), 'shoot': (20, 6, FACINGS, 80),
             'idle1': (30, 14, (0,), 120), 'idle2': (50, 14, (0,), 120), 'die1': (70, 10, (0,), 80),
             'die2': (90, 12, (0,), 80), 'die3': (110, 12, (0,), 80), 'die-crushed': (130, 6, (0,), 80)}
FLASH_STEPS = {'trooper': (1, 3), 'breacher': (1,), 'engineer': ()}
FALL_SIDE = {'trooper': 1, 'breacher': -1, 'engineer': 1}   # Breacher falls left: launcher stays above ground
ICON_CAMERA = {'trooper': (.45, 1.75), 'breacher': (.55, 2.25), 'engineer': (.65, 2.35)}   # z lift, ortho
ICON_FACING = 1
HELMET_PARTS = ('helmet dome', 'helmet nape', 'helmet brow', 'cheek guard', 'crest')
SCENE = ARM = None


def clips(unit):
    return {k: v for k, v in ALL_CLIPS.items() if not (k == 'shoot' and unit == 'engineer')}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def static_path(unit):
    return STATIC_DIR/f'{unit}.blend'


def source_path(unit):
    return SOURCE_DIR/f'{unit}-animated.blend'


def append(path, unit):
    global SCENE, ARM
    w.d.ready()
    if SCENE is not None:
        raise RuntimeError('Load in a fresh Blender process')
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        matches = [n for n in src.scenes if n.startswith('FC Warden ')]
        if len(matches) != 1:
            raise ValueError('Expected one Warden scene')
        dst.scenes = matches
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != unit:
        raise ValueError('Wrong source asset')
    ARM = next(o for o in SCENE.objects if o.type == 'ARMATURE')
    return SCENE


# ---------------------------------------------------------------- poses
def fall(t, side):
    """Sideways collapse 0..1 -> body (world rotation, slide). Ends on the lying probe that fits
    80 px; the slide leads the rotation so the head never leaves the frame mid-fall."""
    t = max(0., min(1., t))
    e = t*t*(3-2*t)
    s = e+.8*e*(1-e)
    return (0, side*e*math.pi/2, 0), (-side*1.12*s, .25*s, .22*e)


def pose_for(unit, clip, step):
    """World-axis joint rotations, slides and scales for one clip frame (empty = exact rest)."""
    rot, loc, scale = {}, {}, {}

    def r(name, x=0, y=0, z=0):
        a = rot.get(name, (0, 0, 0))
        rot[name] = (a[0]+x, a[1]+y, a[2]+z)
    side = FALL_SIDE[unit]
    if clip == 'run':
        ph = 2*math.pi*step/6
        sw, c = math.sin(ph), math.cos(ph)
        r('torso', .14); r('head', -.08)
        r('hip_l', -.55*sw); r('hip_r', .55*sw)
        r('knee_l', .35+.35*c); r('knee_r', .35-.35*c)
        if unit == 'trooper':
            r('shoulder_l', .12*sw); r('shoulder_r', -.08*sw)
        elif unit == 'breacher':   # both hands on the launcher: it stays steady, the body works under it
            r('torso', 0, 0, .05*sw); r('weapon', .03*c)
        else:                      # free arms swing; the crane rig sways a little
            r('shoulder_l', .30*sw); r('shoulder_r', -.22*sw); r('back', 0, .05*sw)
        loc['body'] = (0, 0, .05*abs(c))
    elif clip == 'shoot':
        if unit == 'trooper':
            kick = {0: 0, 1: 1, 2: .35, 3: 1, 4: .3, 5: 0}[step]
            brace = 0 if step == 5 else 1
            r('torso', .08*brace-.07*kick); r('head', .04*brace-.04*kick)
            r('hip_l', -.18*brace); r('hip_r', .12*brace); r('knee_l', .10*brace)
            r('weapon', -.10*kick); r('shoulder_r', -.05*kick); r('shoulder_l', -.05*kick)
        else:   # one heavy lance shot: brace, big kick, slow recovery
            kick = {0: 0, 1: 1, 2: .65, 3: .35, 4: .12, 5: 0}[step]
            brace = 0 if step == 5 else 1
            r('torso', .10*brace-.16*kick); r('head', -.06*kick)
            r('hip_l', -.22*brace); r('hip_r', .16*brace); r('knee_l', .14*brace); r('knee_r', .06*brace)
            r('weapon', -.045*kick)
            loc['weapon'] = (0, .07*kick, 0)
            loc['body'] = (0, .05*kick, 0)
    elif clip == 'idle1':
        k = {0: 0, 1: .3, 2: .7, 3: 1}.get(step, 1 if step <= 9 else {10: .7, 11: .4, 12: .15, 13: 0}[step])
        wob = .05*math.sin(step*1.3) if 4 <= step <= 9 else 0
        if unit == 'trooper':      # checks the wrist gauge
            r('shoulder_l', -.85*k, .45*k); r('elbow_l', -1.1*k); r('head', .35*k+wob, 0, -.55*k); r('torso', 0, 0, -.18*k)
        elif unit == 'breacher':   # rolls the launcher shoulder, easing the weight
            r('torso', 0, -.20*k, .25*k); r('weapon', -.25*k+wob); r('head', 0, 0, -.45*k)
        else:                      # raises the torch to inspect the nozzle
            r('shoulder_r', -.70*k, -.20*k); r('elbow_r', -.55*k); r('head', .20*k+wob, 0, .35*k)
    elif clip == 'idle2':
        ends = step in (0, 13)
        k = 0 if ends else math.sin(math.pi*step/13)
        twist = 0 if ends else math.sin(2*math.pi*step/13)
        if unit == 'trooper':      # shifts the carbine and twists the shoulders
            r('weapon', -.70*k, 0, .30*k); r('torso', 0, 0, .45*twist)
            r('shoulder_l', -.35*k); r('shoulder_r', -.45*k); r('head', 0, 0, -.35*k)
        elif unit == 'breacher':   # leans to the sight, then looks out over the field
            r('head', .25*k, 0, .55*twist); r('torso', .10*k, 0, .25*twist); r('weapon', .08*k)
        else:                      # lifts the wrench and taps it, looking at the crucible
            tap = .15*math.sin(step*2.1) if 3 <= step <= 10 else 0
            r('shoulder_l', -.55*k, -.15*k); r('elbow_l', -.85*k+tap); r('head', -.15*k, 0, .30*k)
    elif clip in ('die1', 'die2', 'die3'):
        n = ALL_CLIPS[clip][1]
        start = {'die1': 3, 'die2': 5, 'die3': 6}[clip]
        t = (step-start)/(n-2-start)
        if step < start:   # hit reaction before the fall
            k = (step+1)/start
            if clip == 'die1':
                r('torso', -.30*k); r('head', -.25*k); r('knee_l', .30*k); r('knee_r', .20*k)
            elif clip == 'die2':
                r('torso', .20*math.sin(step*1.7)); r('head', .25*k)
                if unit != 'breacher':
                    r('shoulder_l', -.7*k); r('elbow_l', -.6*k)
                if unit == 'engineer':
                    r('shoulder_r', -.6*k); r('elbow_r', -.5*k)
            else:
                j = (-1)**step
                r('torso', -.12*j, .06*j); r('head', .10*j); r('hip_l', .10*j); r('hip_r', -.10*j)
                if unit != 'breacher':
                    r('shoulder_l', .35+.2*j)
        rb, lb = fall(t, side)
        r('body', *rb)
        loc['body'] = lb
        if step >= start:
            f = min(1, t)
            r('hip_l', .3*f); r('knee_l', .4*f)
            if unit == 'breacher':     # the launcher tumbles loose
                r('weapon', .45*f, 0, -.35*f)
                loc['weapon'] = (0, -.10*f, .12*f)
            else:
                r('shoulder_l', -.5*f)
            if unit == 'engineer':     # the crane rig folds over
                r('back', 0, -.9*f)   # folds toward the rest-left, i.e. upward once lying
            if step == n-2:
                r('torso', -.04)
    elif clip == 'die-crushed':
        # Knocked flat in three frames onto the lying pose (known to fit 80 px), then pressed along the
        # body's rest X, which is vertical once lying. Pressing a standing figure does not read from the
        # 45-degree camera: the shoulders just face up.
        k = {0: .45, 1: .8, 2: 1, 3: 1, 4: 1, 5: 1}[step]
        press = {0: 0, 1: 0, 2: .5, 3: .85, 4: 1, 5: 1}[step]
        rb, lb = fall(k, side)
        r('body', *rb)
        loc['body'] = lb
        scale['body'] = (1-.55*press, 1, 1)   # flattened only: stretching the length leaves the frame
        r('shoulder_l', -.5*k); r('hip_l', .25*k); r('knee_l', .3*k)
        if unit == 'engineer':   # the crane rig folds over, as in the other deaths
            r('back', 0, -.9*k)
    return rot, loc, scale


def to_local(pb, vec):
    return pb.bone.matrix_local.to_3x3().inverted() @ Vector(vec)


def apply_pose(unit, clip, step, extra=None):
    """Rest = every bone exactly zero; posed bones get Q = M^-1 R M (rotation), M^-1 t (slide)."""
    rot, loc, scale = pose_for(unit, clip, step)
    if extra:
        for k, v in extra[0].items():
            rot[k] = v
        loc.update(extra[1])
    for pb in ARM.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler, pb.location, pb.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
    for name, e in rot.items():
        if not any(e):   # exact rest: M^-1 I M would leave float noise
            continue
        pb = ARM.pose.bones[name]
        m = pb.bone.matrix_local.to_3x3()
        pb.rotation_euler = (m.inverted() @ Euler(e, 'XYZ').to_matrix() @ m).to_euler('XYZ')
    for name, v in loc.items():
        if not any(v):
            continue
        pb = ARM.pose.bones[name]
        pb.location = to_local(pb, v)
    for name, v in scale.items():
        pb = ARM.pose.bones[name]
        m = pb.bone.matrix_local.to_3x3()
        # scale is given along the rest axes; local axis i takes the rest axis it is aligned with
        pb.scale = tuple(v[max(range(3), key=lambda a: abs(m.col[i][a]))] for i in range(3))


# ---------------------------------------------------------------- effects
def effects_visible(unit, clip, step):
    on = set()
    if clip == 'shoot' and step in FLASH_STEPS[unit]:
        on.update(('flash', 'pulse'))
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
    m = bpy.data.materials.new('Warden '+name)
    nodes, links, p = w.principled(m)
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Emission Color'].default_value = (*color, 1)
    p.inputs['Emission Strength'].default_value = strength
    m['fc_material'] = name
    return m


def attach(o, bone):
    pb = ARM.pose.bones[bone]
    tail = ARM.matrix_world @ pb.bone.matrix_local @ Matrix.Translation((0, pb.bone.length, 0))
    o.parent, o.parent_type, o.parent_bone = ARM, 'BONE', bone
    o.matrix_parent_inverse = tail.inverted()


def effect(name, group, bone, loc, size, mat, quat=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x*size[0], v.co.y*size[1], v.co.z*size[2]))
    mesh = bpy.data.meshes.new('Warden effect '+name)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new('Warden effect '+name, mesh)
    SCENE.collection.objects.link(o)
    o.data.materials.append(mat)
    o.location = loc
    if quat is not None:
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = quat
    attach(o, bone)
    o['fc_effect'] = group
    return o


def add_helmet_bone():
    bpy.context.view_layer.objects.active = ARM
    bpy.ops.object.mode_set(mode='EDIT')
    head = ARM.data.edit_bones['head']
    hb = ARM.data.edit_bones.new('helmet')
    hb.head, hb.tail, hb.roll, hb.parent = head.head.copy(), head.tail.copy(), head.roll, head
    bpy.ops.object.mode_set(mode='OBJECT')
    ARM.pose.bones['helmet'].rotation_mode = 'XYZ'
    moved = 0
    for o in SCENE.objects:
        if o.parent == ARM and o.parent_bone == 'head' and \
                any(o.name[len('Warden '):].startswith(k) for k in HELMET_PARTS):
            attach(o, 'helmet')   # re-set the parent inverse: changing parent_bone alone resets it
            moved += 1
    return moved


def bone_point(name, t=0., offset=(0, 0, 0)):
    b = ARM.data.bones[name]
    return b.head_local+(b.tail_local-b.head_local)*t+Vector(offset)


def prepare(unit, source_dir):
    global SOURCE_DIR
    SOURCE_DIR = source_dir
    out = source_path(unit)
    if out.exists():
        raise FileExistsError('Animated source exists; render loads it instead')
    previous = bpy.context.window.scene
    s = append(static_path(unit), unit)
    try:
        bpy.context.window.scene = s
        s.name = s.name+' animated'
        helmet = add_helmet_bone()
        flash = emissive('flash', (1, .80, .42), 10) if unit == 'trooper' else emissive('bolt', (.72, .95, 1), 14)
        flame = emissive('flame', (1, .38, .05), 6)
        arc = emissive('arc', (.30, .85, 1), 9)
        pulse = emissive('coil pulse', (.45, .92, 1), 24)
        soot = bpy.data.materials.new('Warden soot')
        _, _, p = w.principled(soot)
        p.inputs['Base Color'].default_value = (.028, .026, .032, 1)
        p.inputs['Metallic'].default_value, p.inputs['Roughness'].default_value = .55, .75
        soot['fc_material'] = 'soot'
        meshes = [o for o in s.objects if o.type == 'MESH' and o.parent == ARM]

        # Drawn-in muzzle flash: a three-blade star at the muzzle, aligned with the weapon bone.
        if FLASH_STEPS[unit]:
            head, tail = ARM.data.bones['weapon'].head_local, ARM.data.bones['weapon'].tail_local
            axis = (tail-head).normalized()
            q = axis.to_track_quat('Y', 'Z')
            big = 1.0 if unit == 'trooper' else 1.6
            tip = tail+axis*(.10 if unit == 'trooper' else .05)
            reach = .36 if unit == 'trooper' else .20   # the bolt flash is wide, not long: fits the back view
            for i, size in enumerate(((.06, reach, .06), (.24, .06, .06), (.06, .06, .24))):
                effect(f'muzzle flash {i}', 'flash', 'weapon', tip, tuple(c*big for c in size), flash,
                       q @ Euler((0, .5*i, 0)).to_quaternion())
        # Breacher coil pulse: brighter copies of the coil glow bands shown with the bolt.
        pulse_originals = []
        for o in meshes:
            if o.name[len('Warden '):].startswith('coil glow'):
                c = o.copy()
                s.collection.objects.link(c)
                c.name = 'Warden effect coil pulse'
                for slot in c.material_slots:
                    slot.link, slot.material = 'OBJECT', pulse
                c['fc_effect'] = 'pulse'
                o['fc_pulse_original'] = True
                pulse_originals.append(o)
        # Flames (two alternating sets) and cyan arcs (three zigzag sets), front-facing for the death facing.
        for i, (bone, t, off) in enumerate((('torso', .4, (.16, -.30, 0)), ('torso', .8, (-.18, -.26, 0)),
                                            ('knee_l', .5, (0, -.18, 0)), ('knee_r', .3, (0, -.18, 0)),
                                            ('head', .6, (.12, -.20, .05)), ('hips', .2, (-.15, -.28, 0)),
                                            ('hip_r', .5, (.05, -.20, 0)), ('back', .5, (.10, .30, .25)))):
            effect(f'flame {i}', 'flame-a' if i % 2 else 'flame-b', bone, bone_point(bone, t, off),
                   (.11, .06, .24), flame, Euler((0, .3*(-1)**i, 0)).to_quaternion())
        for group, (bone, t, off) in {'arc-a': ('torso', .5, (.34, -.10, 0)), 'arc-b': ('hips', .3, (-.32, -.12, -.25)),
                                      'arc-c': ('head', .6, (.0, -.10, .28))}.items():
            for j in range(3):
                effect(f'{group} {j}', group, bone, bone_point(bone, t, off)+Vector((.07*(-1)**j, 0, .10*j)),
                       (.03, .03, .17), arc, Euler((0, .7*(-1)**j, 0)).to_quaternion())
        # Soot copies of every part, revealed legs -> limbs and weapon -> torso, head, back and under-suit.
        stages = {'char-1': ('hip_l', 'hip_r', 'knee_l', 'knee_r'),
                  'char-2': ('hips', 'shoulder_l', 'shoulder_r', 'elbow_l', 'elbow_r', 'weapon')}
        for o in meshes:
            group = next((g for g, bones in stages.items() if o.parent_bone in bones), 'char-3')
            c = o.copy()
            s.collection.objects.link(c)
            c.name = 'Warden charred '+o.name[len('Warden '):]
            for slot in c.material_slots:
                slot.link, slot.material = 'OBJECT', soot
            c['fc_effect'] = group
            if 'fc_pulse_original' in c:
                del c['fc_pulse_original']
            o['fc_char_group'] = group
        bpy.context.view_layer.update()

        effects = [o for o in s.objects if o.get('fc_effect')]
        charred_originals = [o for o in s.objects if o.get('fc_char_group')]
        for clip, (first, length, _, _) in clips(unit).items():
            for step in range(length):
                frame = first+step
                extra = None
                if clip == 'die1' and step >= 3:   # helmet pops off and lands beside the head
                    k = min(1, (step-3)/4)
                    extra = ({'helmet': (0, 0, 1.2*k)},
                             {'helmet': (.16*k, -.26*k+.10*k*k, .24*math.sin(math.pi*min(1, k*1.3)))})
                apply_pose(unit, clip, step, extra)
                for pb in ARM.pose.bones:
                    for prop in ('location', 'rotation_euler', 'scale'):
                        pb.keyframe_insert(prop, frame=frame, group='warden pose')
                visible = effects_visible(unit, clip, step)
                for o in effects:
                    o.hide_render = o['fc_effect'] not in visible
                    o.keyframe_insert('hide_render', frame=frame)
                for o in charred_originals:
                    hidden = o['fc_char_group'] in visible or (o.get('fc_pulse_original') and 'pulse' in visible)
                    o.hide_render = bool(hidden)
                    o.keyframe_insert('hide_render', frame=frame)
        for o in [ARM]+effects+charred_originals:
            for fc in curves(o):
                for point in fc.keyframe_points:
                    point.interpolation = 'CONSTANT'
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(static_path(unit))
        s['fc_clips'] = json.dumps({k: list(v[:2]) for k, v in clips(unit).items()})
        s['fc_animation_notes'] = ('Every pose bone and effect is keyed on every clip frame (constant). '
                                   'Muzzle flash drawn into shoot. Offline review only.')
        s.render.fps = 25
        s.frame_start, s.frame_end = 0, max(f+n-1 for f, n, _, _ in clips(unit).values())
        s.cycles.use_animated_seed = False
        for clip, (first, _, _, _) in clips(unit).items():
            s.timeline_markers.new(clip.upper(), frame=first)
        s.frame_set(0)
        out.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(out), {s}, fake_user=True, compress=True)
        return {'source': str(out), 'objects': len(s.objects), 'effects': len(effects), 'helmet_parts': helmet,
                'sha256': sha(out)}
    finally:
        bpy.context.window.scene = previous


def curves(o):
    action = o.animation_data.action
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


# ---------------------------------------------------------------- render
def jobs(unit, verify):
    c = clips(unit)
    if verify:
        sample = [('stand', 0, 0), ('run', 2, 3), ('shoot', 1, 1), ('idle1', 0, 6), ('idle2', 0, 7),
                  ('die1', 0, 9), ('die2', 0, 6), ('die3', 0, 3), ('die-crushed', 0, 5), ('icon', ICON_FACING, 0)]
        return [j for j in sample if j[0] in c or j[0] == 'icon']
    out = [(clip, f, k) for clip, (_, n, facings, _) in c.items() for f in facings for k in range(n)]
    return out+[('icon', ICON_FACING, 0)]


def render(unit, output, verify=False):
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    if verify and (MOD/'art') in output.parents:
        raise ValueError('Verification renders must be written outside the art tree')
    s = append(source_path(unit), unit)
    if s.get('fc_animation_version') != 1 or s.get('fc_static_source_sha256') != sha(static_path(unit)):
        raise ValueError('Animated source does not match the accepted static metal source')
    work = jobs(unit, verify)
    output.mkdir(parents=True)
    c = clips(unit)
    state = {'running': True, 'done': 0, 'total': len(work), 'error': None, 'outputs': [], 'verify': verify,
             'unit': unit, 'source_sha256': sha(source_path(unit)), 'static_source_sha256': sha(static_path(unit)),
             'scripts': {p.name: sha(p) for p in (Path(__file__), HERE/'infantry_warden_visuals.py',
                                                  HERE/'directorate_expansion_visuals.py')},
             'blender': bpy.app.version_string, 'frame': FRAME, 'supersample': SUPER,
             'clips': {k: {'first': v[0], 'length': v[1], 'facings': list(v[2]), 'tick_ms': v[3]} for k, v in c.items()},
             'flash_steps': list(FLASH_STEPS[unit]), 'fall_side': FALL_SIDE[unit], 'icon_facing': ICON_FACING,
             'icon_camera': ICON_CAMERA[unit], 'anchor_px': None}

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
            root.rotation_euler.z = math.radians(facing*45)
            if clip == 'icon':
                s.frame_set(0)
                s.render.resolution_x = s.render.resolution_y = ICON_RENDER
                lift, ortho = ICON_CAMERA[unit]
                cam.location = cam_rest[0]+Vector((0, 0, lift))
                cam.data.ortho_scale = ortho
                rel = 'icon-render.png'
                path = output/rel
                s.render.filepath = str(path)
                bpy.ops.render.render(write_still=True, scene=s.name)
            else:
                s.frame_set(c[clip][0]+step)
                s.render.resolution_x = s.render.resolution_y = FRAME*SUPER
                cam.location, cam.data.ortho_scale = cam_rest[0].copy(), cam_rest[1]
                rel = f'frames/{clip}/{facing}/{step:02d}.png'
                master = output/'master'/rel
                master.parent.mkdir(parents=True, exist_ok=True)
                s.render.filepath = str(master)
                bpy.ops.render.render(write_still=True, scene=s.name)
                w.downscale(master, output/rel)
                master.unlink()
            state['outputs'].append(rel)
            state['done'] += 1
            if state['done'] % 20 == 0:
                status()
        state['running'] = False
    except Exception:
        state.update(running=False, error=traceback.format_exc())
        raise
    finally:
        cam.location, cam.data.ortho_scale = cam_rest[0], cam_rest[1]
        root.rotation_euler.z = 0
        bpy.context.window.scene = previous
        status()
    return {k: state[k] for k in ('unit', 'done', 'total', 'error', 'anchor_px')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--unit', choices=UNITS, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source-dir', type=Path, default=SOURCE_DIR,
                        help='directory for UNIT-animated.blend (default: next to the accepted metal sources)')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    SOURCE_DIR = args.source_dir.resolve()
    if args.command == 'prepare':
        print(json.dumps(prepare(args.unit, SOURCE_DIR)))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        print(json.dumps(render(args.unit, args.output, args.verify)))
