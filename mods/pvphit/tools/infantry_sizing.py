"""Infantry Phase 0 size test: a block-figure Directorate soldier in three heights.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --output NEW_DIR [--verify]

Offline review art only: no rig, no runtime sprites, no rules or sequences. The accepted tools
directorate_expansion_visuals.py and refine_visuals.py are imported unchanged (studio, palette,
material family, box/cyl/empty helpers). build() refuses to replace the saved source and render
directories are single-use.

Camera: the vehicle studio direction and pixel density (26.12 render px per Blender unit, i.e.
128 px over ortho 4.9) on a deliberately roomy 96x96 canvas (ortho 3.675) aimed at z 1.0, so no
pose clips. The reviewer measures the extent of every pose and derives the frame size each height
actually needs (the brief's open question: is 64x64 enough?).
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
SOURCE = MOD/'art/source/army-expansion-infantry/infantry-blockout.blend'
SCENE_NAME = 'FC Infantry Size Blockout'
BASE_HEIGHT = 2.2              # the figure is modelled at 2.2 BU and scaled per variant
HEIGHTS = {'h18': 1.8, 'h22': 2.2, 'h26': 2.6}
FACINGS = tuple(range(8))      # 45-degree steps (Red Alert infantry convention)
RUN_FRAMES = 6
CANVAS = 96
ORTHO = 4.9*CANVAS/128         # keeps the vehicle pixel density
TARGET_Z = 1.0
spec = importlib.util.spec_from_file_location('infantry_sizing_parts', HERE/'directorate_expansion_visuals.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
b = d.b


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pivot(name, loc, parent):
    o = b.empty('infantry pivot '+name, parent)
    o.location = loc
    o['fc_pivot'] = name
    return o


def part(name, loc, size, mat, parent, bevel=.02):
    o = b.box('infantry '+name, loc, size, mat, parent, bevel)
    o['fc_part'] = name
    return o


def figure(root):
    """Directorate line soldier block-out, 2.2 BU tall, facing -Y. Local coordinates per pivot."""
    body = pivot('body', (0, 0, 0), root)
    hips = pivot('hips', (0, 0, 1.0), body)
    part('pelvis', (0, 0, 0), (.40, .26, .20), 'iron', hips)
    for side, key in ((-1, 'l'), (1, 'r')):
        hip = pivot('hip_'+key, (side*.12, 0, -.04), hips)
        part('thigh '+key, (0, 0, -.23), (.17, .20, .48), 'edge', hip)
        knee = pivot('knee_'+key, (0, 0, -.47), hip)
        part('shin plate '+key, (0, -.01, -.22), (.17, .20, .46), 'ceramic', knee)
        part('boot '+key, (0, -.06, -.47), (.16, .30, .08), 'iron', knee, .01)
    torso = pivot('torso', (0, 0, .06), hips)
    part('chest plate', (0, -.01, .30), (.50, .32, .54), 'ceramic', torso)
    part('oxide belly guard', (0, -.12, .06), (.40, .10, .14), 'rust', torso, .01)
    part('backpack cell', (0, .21, .32), (.34, .14, .40), 'iron', torso)
    for side, key in ((-1, 'l'), (1, 'r')):
        part('shoulder ownership plate '+key, (side*.31, 0, .52), (.18, .28, .13), 'team', torso, .015)
    head = pivot('head', (0, 0, .62), torso)
    part('neck', (0, 0, .04), (.16, .16, .10), 'iron', head, .01)
    part('helmet', (0, .01, .25), (.32, .34, .30), 'ceramic', head)
    part('helmet ridge', (0, .02, .43), (.10, .28, .07), 'ceramic', head, .01)
    part('visor', (0, -.165, .27), (.24, .02, .08), 'black', head, .004)
    rebreather = b.cyl('infantry rebreather', (0, -.20, .15), .06, .09, 'iron', head, (math.pi/2, 0, 0))
    rebreather['fc_part'] = 'rebreather'
    part('work lamp', (.11, -.175, .36), (.06, .02, .05), 'amber', head, .004)
    for side, key in ((-1, 'l'), (1, 'r')):
        shoulder = pivot('shoulder_'+key, (side*.30, 0, .44), torso)
        part('upper arm '+key, (0, 0, -.18), (.13, .15, .38), 'edge', shoulder)
        elbow = pivot('elbow_'+key, (0, 0, -.36), shoulder)
        part('forearm '+key, (0, -.16, 0), (.12, .34, .12), 'ceramic', elbow)
    gun = pivot('carbine', (.06, -.36, .14), torso)
    part('carbine body', (0, -.05, 0), (.08, .46, .11), 'iron', gun, .01)
    barrel = b.cyl('infantry carbine barrel', (0, -.36, .02), .025, .22, 'edge', gun, (math.pi/2, 0, 0))
    barrel['fc_part'] = 'carbine barrel'


def build():
    d.ready()
    if SOURCE.exists() or bpy.data.scenes.get(SCENE_NAME):
        raise FileExistsError('Source already exists; render loads it instead')
    previous = bpy.context.window.scene
    try:
        b.palette()
        # Same material family as directorate_expansion_visuals.build().
        for role, color, metal, rough in [('ceramic', (.30, .29, .24), .15, .72),
                ('iron', (.065, .082, .09), .70, .60), ('rust', (.23, .045, .025), .25, .77),
                ('edge', (.23, .255, .26), .75, .46)]:
            b.MATS[role] = b.material('Expansion '+role, color, metal, rough, True)
        for role, mat in b.MATS.items():
            mat['fc_material'] = role
        s = b.studio('Infantry size blockout')
        s.name = SCENE_NAME
        s.cycles.seed = 91
        s.render.resolution_x = s.render.resolution_y = CANVAS
        s.camera.data.ortho_scale = ORTHO
        s.camera.location.z += TARGET_Z-.75   # same direction as vehicles, aimed at z TARGET_Z
        s['fc_review_only'] = True
        s['fc_forward'] = '-Y'
        s['fc_scale'] = .5
        s['fc_base_height'] = BASE_HEIGHT
        root = b.empty('infantry ground anchor')
        root['fc_root'] = 'ground'
        figure(root)
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(SOURCE), {s}, fake_user=True, compress=True)
    finally:
        bpy.context.window.scene = previous
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(SOURCE), 'sha256': sha(SOURCE)}


def load_source():
    d.ready()
    with bpy.data.libraries.load(str(SOURCE), link=False) as (src, dst):
        if SCENE_NAME not in src.scenes:
            raise ValueError('Expected scene '+SCENE_NAME)
        dst.scenes = [SCENE_NAME]
    return dst.scenes[0]


def pose(pivots, kind, frame=0):
    """Code-driven poses, no rig. Positive X rotation tips a part toward -Y (forward)."""
    def rot(name, x=0, y=0, z=0):
        pivots[name].rotation_euler = (x, y, z)
    for o in pivots.values():
        o.rotation_euler = (0, 0, 0)
    pivots['body'].location = (0, 0, 0)
    # Carbine held at the hip, both forearms forward (rest of the arm hangs).
    rot('shoulder_l', .25); rot('shoulder_r', .25)
    rot('elbow_l', .0); rot('elbow_r', .0)
    if kind == 'run':
        phase = 2*math.pi*frame/RUN_FRAMES
        swing = math.sin(phase)
        rot('torso', .16)
        rot('hip_l', -.55*swing); rot('hip_r', .55*swing)
        rot('knee_l', .35+.35*math.cos(phase)); rot('knee_r', .35-.35*math.cos(phase))
        rot('shoulder_l', .25+.20*swing); rot('shoulder_r', .25-.20*swing)
        pivots['body'].location = (0, 0, .05*abs(math.cos(phase)))
    elif kind == 'lying':
        # Collapsed on its side across the screen: the widest death pose, centred on the anchor.
        rot('body', 0, math.pi/2, 0)
        pivots['body'].location = (-BASE_HEIGHT/2, 0, .17)
        rot('hip_l', .3); rot('knee_l', .4)


def render(output, verify=False):
    d.ready()
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    if verify and (MOD/'art') in output.parents:
        raise ValueError('Verification renders must be written outside the art tree')
    s = load_source()
    previous = bpy.context.window.scene
    bpy.context.window.scene = s
    root = next(o for o in s.objects if o.get('fc_root') == 'ground')
    pivots = {o['fc_pivot']: o for o in s.objects if o.get('fc_pivot')}
    if verify:
        jobs = [(h, 'stand', 0, 0) for h in HEIGHTS] + [(h, 'run', 2, 3) for h in HEIGHTS] + \
               [(h, 'lying', 0, 0) for h in HEIGHTS]
    else:
        jobs = []
        for h in HEIGHTS:
            jobs += [(h, 'stand', f, 0) for f in FACINGS]
            jobs += [(h, 'run', f, i) for f in FACINGS for i in range(RUN_FRAMES)]
            jobs.append((h, 'lying', 0, 0))
    output.mkdir(parents=True)
    state = {'running': True, 'done': 0, 'total': len(jobs), 'error': None, 'outputs': [], 'verify': verify,
             'sources': {SOURCE.name: sha(SOURCE)},
             'scripts': {p.name: sha(p) for p in (Path(__file__), HERE/'directorate_expansion_visuals.py',
                                                  HERE/'refine_visuals.py')},
             'blender': bpy.app.version_string, 'canvas': CANVAS, 'ortho_scale': ORTHO,
             'camera_target_z': TARGET_Z, 'heights': HEIGHTS, 'anchor_px': {}}

    def status():
        tmp = output/'render-status.tmp'
        tmp.write_text(json.dumps(state, indent=2)+'\n')
        tmp.replace(output/'render-status.json')

    try:
        bpy.context.view_layer.update()
        p = world_to_camera_view(s, s.camera, Vector((0, 0, 0)))
        state['anchor_px'] = [round(p.x*CANVAS, 2), round((1-p.y)*CANVAS, 2)]
        for h, kind, facing, frame in jobs:
            root.scale = (HEIGHTS[h]/BASE_HEIGHT,)*3
            root.rotation_euler.z = math.radians(facing*45)
            pose(pivots, kind, frame)
            name = f'{h}/stand/{facing}.png' if kind == 'stand' else \
                   f'{h}/run/{facing}-{frame}.png' if kind == 'run' else f'{h}/lying.png'
            path = output/name
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            state['outputs'].append(name)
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
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        print(json.dumps(render(args.output, args.verify)))
