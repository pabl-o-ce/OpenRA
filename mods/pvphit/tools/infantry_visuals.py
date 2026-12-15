"""Infantry Phase 1: shared Directorate soldier skeleton and three still design candidates.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --output NEW_DIR [--verify]

Owner decisions 2026-12-03: Line Trooper, Coil Breacher, Foundry Engineer; 2.2 BU soldier in a
64x64 frame at scale 0.5 with the vehicle pixel density (ortho 2.45), from the Phase 0 size test.

The skeleton is a hierarchy of named pivot empties with the accepted block-out proportions
(infantry_sizing.py figure()); later animation keyframes these pivots, as the Cinder, Lance and
Refit tools keyframe their control empties. No armature or skinning. Unit kits attach parts to
the pivots. The accepted tools directorate_expansion_visuals.py and refine_visuals.py are
imported unchanged. build() refuses to replace saved sources; render directories are single-use.
Outputs are offline review assets; no live mod, sequence, rule or existing source changes.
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
SOURCE = MOD/'art/source/army-expansion-infantry'
NAMES = ('trooper', 'breacher', 'engineer')
TITLES = {'trooper': 'Line Trooper', 'breacher': 'Coil Breacher', 'engineer': 'Foundry Engineer'}
FACINGS = tuple(range(8))   # 45-degree steps
FRAME = 64
HERO = 320
ORTHO = 4.9*FRAME/128       # vehicle pixel density
TARGET_Z = 1.03             # puts the ground anchor near (32, 52), as measured in Phase 0
spec = importlib.util.spec_from_file_location('infantry_visual_parts', HERE/'directorate_expansion_visuals.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
b = d.b
ASSETS = {}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pivot(name, loc, parent, rest=(0, 0, 0)):
    o = b.empty('infantry pivot '+name, parent)
    o.location = loc
    o.rotation_euler = rest
    o['fc_pivot'] = name
    return o


def part(name, loc, size, mat, parent, bevel=.02, rot=None):
    o = b.box('infantry '+name, loc, size, mat, parent, bevel)
    if rot:
        o.rotation_euler = rot
    o['fc_part'] = name
    return o


def tube(name, loc, radius, depth, mat, parent, rot=(math.pi/2, 0, 0)):
    o = b.cyl('infantry '+name, loc, radius, depth, mat, parent, rot)
    o['fc_part'] = name
    return o


def skeleton(root, arms=(.25, .25), elbows=(0, 0)):
    """Shared pivots, 2.2 BU tall, facing -Y. Positive X rotation tips a part forward (-Y)."""
    p = {}
    p['body'] = pivot('body', (0, 0, 0), root)
    p['hips'] = pivot('hips', (0, 0, 1.0), p['body'])
    for side, key in ((-1, 'l'), (1, 'r')):
        p['hip_'+key] = pivot('hip_'+key, (side*.12, 0, -.04), p['hips'])
        p['knee_'+key] = pivot('knee_'+key, (0, 0, -.47), p['hip_'+key])
    p['torso'] = pivot('torso', (0, 0, .06), p['hips'])
    p['head'] = pivot('head', (0, 0, .62), p['torso'])
    for i, (side, key) in enumerate(((-1, 'l'), (1, 'r'))):
        p['shoulder_'+key] = pivot('shoulder_'+key, (side*.30, 0, .44), p['torso'], (arms[i], 0, 0))
        p['elbow_'+key] = pivot('elbow_'+key, (0, 0, -.36), p['shoulder_'+key], (elbows[i], 0, 0))
    p['weapon'] = pivot('weapon', (.06, -.36, .14), p['torso'])
    p['back'] = pivot('back', (0, .20, .32), p['torso'])
    return p


def limbs(p, shin='ceramic', sleeve='edge'):
    part('pelvis', (0, 0, 0), (.40, .26, .20), 'iron', p['hips'])
    for key in 'lr':
        part('thigh '+key, (0, 0, -.23), (.17, .20, .48), 'edge', p['hip_'+key])
        part('shin plate '+key, (0, -.01, -.22), (.17, .20, .46), shin, p['knee_'+key])
        part('boot '+key, (0, -.06, -.47), (.16, .30, .08), 'iron', p['knee_'+key], .01)
        part('upper arm '+key, (0, 0, -.18), (.13, .15, .38), sleeve, p['shoulder_'+key])
        part('forearm '+key, (0, -.16, 0), (.12, .34, .12), 'ceramic', p['elbow_'+key])
    part('neck', (0, 0, .04), (.16, .16, .10), 'iron', p['head'], .01)


def trooper(p):
    """Line Trooper: short carbine at the hip, rebreather, compact back cell."""
    limbs(p)
    part('chest plate', (0, -.01, .30), (.50, .32, .54), 'ceramic', p['torso'])
    part('oxide belly guard', (0, -.12, .06), (.40, .10, .14), 'rust', p['torso'], .01)
    part('back cell', (0, 0, 0), (.34, .14, .40), 'iron', p['back'])
    part('back cell cap', (0, .02, .23), (.24, .10, .06), 'edge', p['back'], .01)
    for side, key in ((-1, 'l'), (1, 'r')):
        part('shoulder ownership plate '+key, (side*.31, 0, .52), (.18, .28, .13), 'team', p['torso'], .015)
    part('helmet', (0, .01, .25), (.32, .34, .30), 'ceramic', p['head'])
    part('helmet ridge', (0, .02, .43), (.10, .28, .07), 'ceramic', p['head'], .01)
    part('visor', (0, -.165, .27), (.24, .02, .08), 'black', p['head'], .004)
    tube('rebreather', (0, -.20, .14), .065, .10, 'iron', p['head'])
    for side in (-1, 1):
        tube('rebreather canister', (side*.10, -.17, .10), .035, .10, 'edge', p['head'], (0, 0, 0))
    part('work lamp', (.11, -.175, .36), (.06, .02, .05), 'amber', p['head'], .004)
    part('carbine body', (0, -.05, 0), (.08, .46, .11), 'iron', p['weapon'], .01)
    part('carbine magazine', (0, -.04, -.10), (.06, .09, .12), 'edge', p['weapon'], .008)
    tube('carbine barrel', (0, -.36, .02), .025, .22, 'edge', p['weapon'])


def breacher(p):
    """Coil Breacher: long shoulder induction tube with cyan coils, large back cell, heavy pauldrons."""
    limbs(p)
    part('heavy chest plate', (0, -.02, .30), (.54, .36, .56), 'ceramic', p['torso'])
    part('oxide belly guard', (0, -.14, .05), (.44, .10, .14), 'rust', p['torso'], .01)
    for side, key in ((-1, 'l'), (1, 'r')):
        part('ownership pauldron '+key, (side*.34, 0, .53), (.24, .34, .18), 'team', p['torso'], .02)
    part('large back cell', (0, .06, .02), (.44, .22, .58), 'iron', p['back'])
    part('back cell glow window', (0, .18, .04), (.20, .02, .32), 'cyan', p['back'], .004)
    part('helmet', (0, .01, .24), (.34, .36, .30), 'ceramic', p['head'])
    part('visor slit', (0, -.18, .26), (.26, .02, .05), 'cyan', p['head'], .004)
    part('jaw guard', (0, -.15, .12), (.26, .08, .10), 'iron', p['head'], .01)
    # The tube rests on the right shoulder: long front and back overhang is the silhouette.
    launcher = pivot('launcher', (.30, .02, .66), p['torso'])
    tube('induction tube', (0, -.08, 0), .10, 1.30, 'edge', launcher)
    tube('tube muzzle collar', (0, -.74, 0), .13, .08, 'iron', launcher)
    tube('tube breech', (0, .60, 0), .12, .12, 'iron', launcher)
    for i, y in enumerate((-.50, -.36, -.22)):
        tube(f'cyan coil ring {i}', (0, y, 0), .125, .045, 'cyan', launcher)
    tube('tube ownership band', (0, .30, 0), .115, .09, 'team', launcher)
    part('tube grip', (0, -.12, -.13), (.05, .08, .16), 'iron', launcher, .008)
    part('shoulder cradle', (0, .10, -.11), (.10, .22, .10), 'iron', launcher, .01)


def engineer(p):
    """Foundry Engineer: no weapon, tool rig with a sideways crane arm, big amber lamp, satchel, hood."""
    limbs(p, shin='edge')
    part('work chest plate', (0, -.01, .28), (.48, .30, .50), 'ceramic', p['torso'])
    part('ownership chest stripe', (0, -.165, .32), (.16, .02, .42), 'team', p['torso'], .004)
    for side, key in ((-1, 'l'), (1, 'r')):
        # Ownership on the shoulder guards too: the stripe alone read too faintly (review 2026-12-03).
        part('ownership shoulder guard '+key, (side*.30, 0, .50), (.17, .25, .11), 'team', p['torso'], .015)
    # Dark iron, not oxide: a red-brown hood would read as red ownership colour.
    part('work hood', (0, .02, .22), (.34, .36, .28), 'iron', p['head'], .06)
    part('face shield', (0, -.165, .22), (.22, .02, .12), 'black', p['head'], .004)
    part('lamp housing', (0, -.16, .38), (.16, .08, .10), 'iron', p['head'], .01)
    part('amber work lamp', (0, -.205, .38), (.12, .02, .07), 'amber', p['head'], .004)
    satchel = pivot('satchel', (-.27, -.02, -.06), p['hips'])
    part('tool satchel', (-.02, 0, 0), (.16, .30, .26), 'iron', satchel, .015)
    part('satchel ownership flap', (-.105, 0, .05), (.02, .26, .14), 'team', satchel, .004)
    # Tool rig: twin rails rising above the head, crane arm reaching out sideways to the right
    # (reaching forward read too close to the Trooper's outline; review 2026-12-03).
    # Rails stop ~0.25 BU above the hood: taller clips the 64 px frame (draft 1).
    for side in (-1, 1):
        tube('rig rail', (side*.15, .02, .22), .03, .84, 'edge', p['back'], (0, 0, 0))
    for z in (-.10, .26, .60):
        part('rig crossbar', (0, .02, z), (.34, .05, .05), 'iron', p['back'], .008)
    part('rig cell', (0, .02, .08), (.24, .12, .30), 'iron', p['back'])
    arm = pivot('crane arm', (.15, .02, .54), p['back'], (-.08, 0, 1.25))   # near-level: steeper clips the frame top
    part('crane boom', (0, -.22, 0), (.06, .46, .06), 'edge', arm, .008)
    part('wrench head', (0, -.46, -.04), (.16, .07, .10), 'iron', arm, .01)
    part('rig beacon', (-.15, .02, .66), (.07, .07, .06), 'amber', p['back'], .006)


CREATE = {'trooper': (trooper, {}),
          'breacher': (breacher, {'arms': (.25, .55), 'elbows': (0, -.6)}),
          'engineer': (engineer, {'arms': (.10, .10)})}


def anchor(s):
    bpy.context.view_layer.update()
    v = world_to_camera_view(s, s.camera, Vector((0, 0, 0)))
    return [round(v.x*FRAME, 2), round((1-v.y)*FRAME, 2)]


def build(names=NAMES):
    d.ready()
    if ASSETS or any((SOURCE/(n+'.blend')).exists() for n in names):
        raise FileExistsError('Sources already exist; render loads them instead')
    previous = bpy.context.window.scene
    out = {}
    try:
        b.palette()
        # Same material family as directorate_expansion_visuals.build().
        for role, color, metal, rough in [('ceramic', (.30, .29, .24), .15, .72),
                ('iron', (.065, .082, .09), .70, .60), ('rust', (.23, .045, .025), .25, .77),
                ('edge', (.23, .255, .26), .75, .46)]:
            b.MATS[role] = b.material('Expansion '+role, color, metal, rough, True)
        for role, mat in b.MATS.items():
            mat['fc_material'] = role
        SOURCE.mkdir(parents=True, exist_ok=True)
        for name in names:
            create, rest = CREATE[name]
            s = b.studio('Infantry '+TITLES[name])
            s.name = 'FC Infantry '+TITLES[name]
            s.cycles.seed = 91
            s.render.resolution_x = s.render.resolution_y = FRAME
            s.camera.data.ortho_scale = ORTHO
            s.camera.location.z += TARGET_Z-.75   # vehicle camera direction, aimed at TARGET_Z
            s['fc_asset'] = name
            s['fc_review_only'] = True
            s['fc_forward'] = '-Y'
            s['fc_scale'] = .5
            s['fc_height_bu'] = 2.2
            root = b.empty(TITLES[name]+' ground anchor')
            root['fc_root'] = 'ground'
            pivots = skeleton(root, **rest)
            create(pivots)
            for o in s.objects:
                if o.get('fc_pivot'):
                    o['fc_rest'] = list(o.rotation_euler)
                    o['fc_rest_loc'] = list(o.location)
            ASSETS[name] = s
            path = SOURCE/(name+'.blend')
            bpy.data.libraries.write(str(path), {s}, fake_user=True, compress=True)
            out[name] = {'scene': s.name, 'objects': len(s.objects), 'sha256': sha(path), 'anchor_px': anchor(s)}
    finally:
        bpy.context.window.scene = previous
    return out


def load_sources(names=NAMES):
    d.ready()
    for name in names:
        with bpy.data.libraries.load(str(SOURCE/(name+'.blend')), link=False) as (src, dst):
            matches = [n for n in src.scenes if n.startswith('FC Infantry ')]
            if len(matches) != 1:
                raise ValueError('Expected one infantry scene in '+name)
            dst.scenes = matches
        ASSETS[name] = dst.scenes[0]


def pose(s, kind):
    """Rest, or a fit probe: the widest run stride or a sideways collapse. Deltas on the rest pose."""
    pivots = {o['fc_pivot']: o for o in s.objects if o.get('fc_pivot')}
    for o in pivots.values():
        o.rotation_euler = tuple(o['fc_rest'])
        o.location = tuple(o['fc_rest_loc'])

    def add(name, x=0, y=0, z=0):
        o = pivots[name]
        o.rotation_euler = (o.rotation_euler.x+x, o.rotation_euler.y+y, o.rotation_euler.z+z)
    if kind == 'stride':
        add('torso', .16)
        add('hip_l', -.55); add('hip_r', .55)
        add('knee_l', .35); add('knee_r', .35)
        add('shoulder_l', .20); add('shoulder_r', -.20)
    elif kind == 'lying':
        add('body', 0, math.pi/2)
        # Centred on the anchor; pushed slightly away from the camera so its depth stays in frame.
        pivots['body'].location = (-1.06, .25, .17)
        add('hip_l', .3); add('knee_l', .4)
        if 'launcher' in pivots:   # the Breacher's tube falls alongside the body, not toward the camera
            add('launcher', -math.pi/2)   # local X: lays the tube along the body axis
            pivots['launcher'].location.z -= .75   # and slides it from the shoulder toward the hips


def render(output, verify=False):
    d.ready()
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    if verify and (MOD/'art') in output.parents:
        raise ValueError('Verification renders must be written outside the art tree')
    load_sources()
    jobs = []
    for name in NAMES:
        if verify:
            jobs += [(name, 'rest', 0), (name, 'rest', 3), (name, 'stride', 2)]
        else:
            jobs += [(name, 'rest', f) for f in FACINGS]
            jobs += [(name, 'stride', 2), (name, 'stride', 0), (name, 'lying', 0), (name, 'hero', 1)]
    output.mkdir(parents=True)
    state = {'running': True, 'done': 0, 'total': len(jobs), 'error': None, 'outputs': [], 'verify': verify,
             'sources': {n: sha(SOURCE/(n+'.blend')) for n in NAMES},
             'scripts': {p.name: sha(p) for p in (Path(__file__), HERE/'directorate_expansion_visuals.py',
                                                  HERE/'refine_visuals.py')},
             'blender': bpy.app.version_string, 'frame': FRAME, 'hero': HERO, 'ortho_scale': ORTHO,
             'camera_target_z': TARGET_Z, 'anchor_px': {}}

    def status():
        tmp = output/'render-status.tmp'
        tmp.write_text(json.dumps(state, indent=2)+'\n')
        tmp.replace(output/'render-status.json')

    previous = bpy.context.window.scene
    try:
        for name, kind, facing in jobs:
            s = ASSETS[name]
            bpy.context.window.scene = s
            root = next(o for o in s.objects if o.get('fc_root') == 'ground')
            state['anchor_px'][name] = anchor(s)
            root.rotation_euler.z = math.radians(facing*45)
            pose(s, 'rest' if kind == 'hero' else kind)
            swapped = []
            if kind == 'hero':
                review = next((m for m in bpy.data.materials if m.get('fc_material') == 'review'), None)
                if review is None:   # unused in the saved scene, so not stored with it
                    review = b.material('Expansion review', (.58, .055, .03), 0, .68)
                    review['fc_material'] = 'review'
                for o in s.objects:
                    if o.type == 'MESH':
                        for i, m in enumerate(o.data.materials):
                            if m and m.get('fc_material') == 'team':
                                swapped.append((o, i, m))
                                o.data.materials[i] = review
            s.render.resolution_x = s.render.resolution_y = HERO if kind == 'hero' else FRAME
            rel = f'{name}/hero.png' if kind == 'hero' else \
                  f'{name}/rest/{facing}.png' if kind == 'rest' else f'{name}/probe/{kind}-{facing}.png'
            path = output/rel
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            try:
                bpy.ops.render.render(write_still=True, scene=s.name)
            finally:
                for o, i, m in swapped:
                    o.data.materials[i] = m
                s.render.resolution_x = s.render.resolution_y = FRAME
                pose(s, 'rest')
                root.rotation_euler.z = 0
            state['outputs'].append(rel)
            state['done'] += 1
        state['running'] = False
    except Exception:
        state.update(running=False, error=traceback.format_exc())
        raise
    finally:
        bpy.context.window.scene = previous
        status()
    return {k: state[k] for k in ('done', 'total', 'error', 'anchor_px')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--names', nargs='+', choices=NAMES, default=list(NAMES),
                        help='build only these units (their saved sources must not exist)')
    parser.add_argument('--source-dir', type=Path, default=SOURCE,
                        help='draft source directory for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    SOURCE = args.source_dir.resolve()
    if args.command == 'build':
        print(json.dumps(build(tuple(args.names))))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        print(json.dumps(render(args.output, args.verify)))
