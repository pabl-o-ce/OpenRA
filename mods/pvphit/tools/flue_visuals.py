"""Flue Battery Carrier (FC.FLUE): saved-source static design exporter. Offline review art only.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source DRAFT]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render \
      --mode samples|review|verify --output DIR [--source DRAFT]

Owner decisions 2026-12-22 (GitHub #24, step R): light wheeled anti-air escort with a rotating
turret; twin flak barrels at a fixed ~50 degree elevation inside a ceramic "flue" shroud (kiln
chimney), cyan induction coil bands on the barrels; 128 px frame at the vehicle world scale
(ortho 4.9 = 26.1 px/BU), scale 0.5, offset 0,-7; 32 body + 32 turret facings at runtime.
Materials are the ground-vehicle (Cinder/Lance/MHQ) palette. tools/directorate_expansion_visuals.py
(and through it refine_visuals.py) is imported unchanged. Hull parts hang under the 'ground'
anchor and turret parts under the 'turret' anchor (fc_layer_part body/turret for the later layer
split); barrels carry fc_recoil, wheels fc_motion='wheel', amber lamps fc_blink and the barrel tips
one fc_muzzle empty each. No runtime file, sequence or rule is written by this tool.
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
from mathutils import Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d = _load('flue_expansion_parts', HERE / 'directorate_expansion_visuals.py')
b = d.b
provenance = _load('flue_provenance', HERE / 'provenance.py')
SOURCE = MOD / 'art/source/flue/flue.blend'
OUT = MOD / 'art/flue'
SIZE = 128
ORTHO = 4.9           # the 128 px / 4.9 vehicle scale (26.1 px per BU)
HERO = 640
SCENE = None
REST = {}
STATE = {}
FACINGS = tuple(range(0, 32, 4))
TRAVERSE_HULL = 4
TRAVERSE = (0, 8, 16, 24)
RENDERERS = (Path(__file__), HERE / 'directorate_expansion_visuals.py', HERE / 'refine_visuals.py',
             HERE / 'provenance.py')
ROOTS = ['ground', 'turret']
ELEVATION = math.radians(50)
RECOIL_PARTS = ('flak barrel', 'induction coil band', 'flash hider')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    d.ready()
    if STATE.get('running'):
        raise RuntimeError('A Flue Battery batch is already running')


def capture():
    REST.clear()
    for o in SCENE.objects:
        REST[o.name] = (o.location.copy(), o.rotation_euler.copy(), o.scale.copy(), o.hide_render,
                        list(o.data.materials) if o.type in ('MESH', 'CURVE') else None)


def restore():
    for o in SCENE.objects:
        loc, rot, scale, hidden, mats = REST[o.name]
        o.location, o.rotation_euler, o.scale, o.hide_render = loc.copy(), rot.copy(), scale.copy(), hidden
        if mats is not None:
            for i, mat in enumerate(mats):
                o.data.materials[i] = mat


def blinking_lamp(x, y, z, facing_back=False, parent=None):
    """d.lamp() plus a tag on its amber lens for the idle blink."""
    before = set(SCENE.objects)
    d.lamp(x, y, z, parent)
    for o in set(SCENE.objects) - before:
        if facing_back:
            o.location.y = 2*y - o.location.y
        if o.get('fc_part') == 'amber lens':
            o['fc_blink'] = 'lamp'


def hull():
    box, cyl, plate, link = d.box, d.cyl, d.plate, d.link
    # Light escort chassis on six exposed all-terrain wheels (lighter than the Cinder crawler).
    plate('light escort chassis', 0, 0, 1.20, 2.15, .40, .76, 'iron', .92)
    for side in (-1, 1):
        x = side*.74
        for y in (-.72, 0, .72):
            link('suspension arm', (side*.42, y - .12, .50), (x, y, .30), .05)
            wheel = cyl('all terrain wheel', (x, y, .30), .28, .24, 'black', rot=(0, math.pi/2, 0))
            wheel['fc_motion'] = 'wheel'
            for part, offset, radius, depth, mat in (('wheel armored hub', .125, .15, .03, 'iron'),
                                                     ('wheel center', .145, .065, .04, 'edge')):
                o = cyl(part, (x + side*offset, y, .30), radius, depth, mat, rot=(0, math.pi/2, 0))
                o['fc_motion'] = 'wheel'
            box('iron wheel fender', (x, y, .60), (.30, .40, .06), 'iron', bevel=.015)
        box('oxide side rail', (side*.60, .05, .80), (.08, 1.70, .12), 'rust', bevel=.012)
        for y in (-.36, .36):
            box('rail retaining strap', (side*.645, y, .80), (.03, .08, .16), 'edge', bevel=.004)
    # Sloped ceramic glacis and a low crew pod at the prow.
    plate('sloped ceramic glacis', 0, -.82, 1.10, .48, .66, .92, 'ceramic', .70)
    box('front bumper', (0, -1.10, .46), (1.10, .12, .12), 'edge', bevel=.015)
    for z in (.56, .68):
        box('front shield seam', (0, -1.05, z), (.96, .04, .035), 'iron', bevel=.004)
    plate('low crew pod', 0, -.42, .86, .50, .76, 1.04, 'ceramic', .82)
    box('crew vision recess', (0, -.66, .95), (.56, .04, .09), 'black', bevel=.004)
    box('armored vision glazing', (0, -.685, .95), (.40, .02, .05), 'edge', bevel=.003)
    d.badge((0, -.42, 1.05), .40)
    for side in (-1, 1):
        blinking_lamp(side*.40, -1.02, .74)
    # Gun deck carrying the turret ring, ownership enamel on both shoulders.
    plate('ceramic gun deck', 0, .30, 1.12, 1.30, .74, .90, 'ceramic', .94)
    for side in (-1, 1):
        d.enamel('deck shoulder ' + ('left' if side < 0 else 'right'), (side*.42, .62, .90), .12, .34)
    # Rear: ammunition hopper, heat shield, tail lamps.
    box('ammunition hopper', (0, .92, 1.02), (.62, .26, .26), 'iron')
    box('hopper lid', (0, .92, 1.165), (.64, .28, .035), 'rust', bevel=.006)
    box('rear heat shield', (0, 1.10, .70), (1.05, .06, .26), 'rust', bevel=.008)
    for side in (-1, 1):
        blinking_lamp(side*.38, 1.16, .74, facing_back=True)
    link('crew grab rail', (-.34, -.20, 1.08), (.34, -.20, 1.08), .025)


def turret_parts(turret):
    box, cyl, plate, link, hose = d.box, d.cyl, d.plate, d.link, d.hose
    cyl('turret ring bearing', (0, 0, .05), .36, .10, 'black', parent=turret)
    # Flue shroud: a squat tapered kiln chimney, oxide heat band, iron crown with a dark throat.
    plate('flue shroud', 0, .04, .72, .76, .10, .58, 'ceramic', .70, parent=turret)
    plate('oxide heat band', 0, .04, .70, .74, .24, .32, 'rust', .96, parent=turret)
    plate('flue chimney crown', 0, .10, .44, .42, .58, .76, 'iron', .86, parent=turret)
    box('flue throat', (0, .10, .765), (.26, .24, .02), 'black', parent=turret, bevel=.003)
    # Rear bustle with the turret ownership enamel.
    box('turret bustle', (0, .44, .28), (.54, .20, .30), 'ceramic', parent=turret)
    d.enamel('turret bustle', (0, .44, .43), .38, .12, turret)
    # Gun trunnion block and twin flak barrels at the fixed elevation.
    box('gun trunnion', (0, -.30, .32), (.58, .22, .24), 'iron', parent=turret)
    direction = Vector((0, -math.cos(ELEVATION), math.sin(ELEVATION)))
    for side in (-1, 1):
        start = Vector((side*.19, -.36, .34))
        at = lambda t: tuple(start + direction*t)
        link('barrel recoil jacket', at(0), at(.46), .088, 'iron', turret)
        link('flak barrel', at(.10), at(1.22), .056, 'edge', turret)
        link('induction coil band', at(.56), at(.70), .096, 'cyan', turret)
        link('flash hider', at(1.08), at(1.25), .076, 'iron', turret)
        muzzle = b.empty('Flue muzzle ' + ('left' if side < 0 else 'right'), turret)
        muzzle.location = at(1.27)
        muzzle['fc_muzzle'] = 'left' if side < 0 else 'right'
        # Ammunition feed drums on the cheeks, with a feed chute into the receiver.
        cyl('ammo feed drum', (side*.45, -.06, .30), .17, .16, 'iron', turret, (0, math.pi/2, 0))
        cyl('drum end cap', (side*.535, -.06, .30), .11, .02, 'edge', turret, (0, math.pi/2, 0))
        hose('feed chute', [(side*.42, -.18, .36), (side*.30, -.28, .40), (side*.20, -.34, .38)], .035, turret)
    box('gun sight housing', (.30, -.32, .52), (.12, .14, .10), 'iron', parent=turret, bevel=.01)
    box('gun sight glass', (.30, -.392, .52), (.07, .012, .04), 'black', parent=turret, bevel=.002)


def tag(turret):
    for o in SCENE.objects:
        parent = o
        while parent is not None and parent != turret:
            parent = parent.parent
        o['fc_layer_part'] = 'turret' if parent == turret and o != turret else 'base'
        o['fc_recoil'] = o.get('fc_part') in RECOIL_PARTS


def build():
    """Create a new owned scene; refuse to replace any saved source."""
    global SCENE
    ready()
    if SOURCE.exists() or SCENE is not None:
        raise FileExistsError('Source/module already exists: use load_source() in a fresh module')
    previous = bpy.context.window.scene
    try:
        b.palette()
        for key, color, metallic, rough in [('ceramic', (.30, .29, .24), .15, .72),
                ('iron', (.065, .082, .09), .70, .60), ('rust', (.23, .045, .025), .25, .77),
                ('edge', (.23, .255, .26), .75, .46)]:
            b.MATS[key] = b.material('Expansion ' + key, color, metallic, rough, True)
        for role, mat in b.MATS.items():
            mat['fc_material'] = role
        SCENE = d.SCENE = b.studio('Flue Battery')
        SCENE.name = 'FC Flue Battery'
        SCENE.render.resolution_x = SCENE.render.resolution_y = SIZE
        SCENE.camera.data.ortho_scale = ORTHO
        SCENE['fc_asset'] = 'flue'
        SCENE['fc_review_only'] = True
        SCENE['fc_forward'] = '-Y'
        SCENE['fc_scale'] = .5
        SCENE['fc_offset'] = [0, -7]
        SCENE['fc_frame'] = SIZE
        SCENE['fc_elevation_degrees'] = 50
        SCENE['fc_version'] = 1
        SCENE.cycles.seed = 93
        ground = d.ROOT = b.empty('Flue ground anchor')
        ground['fc_root'] = 'ground'
        hull()
        turret = b.empty('Flue turret anchor', ground)
        turret['fc_root'] = 'turret'
        turret.location = (0, .22, .90)
        turret_parts(turret)
        tag(turret)
        bpy.context.view_layer.update()
        capture()
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(SOURCE), {SCENE}, fake_user=True, compress=True)
        return {'source': str(SOURCE), 'objects': len(SCENE.objects), 'scene': SCENE.name, 'sha256': sha(SOURCE)}
    finally:
        bpy.context.window.scene = previous


def load_source():
    global SCENE
    ready()
    if SCENE is not None:
        raise RuntimeError('Use a fresh module when loading saved sources')
    with bpy.data.libraries.load(str(SOURCE), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected one owned Flue Battery scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'flue':
        raise ValueError('Wrong source asset')
    if sorted(o.get('fc_root') for o in SCENE.objects if o.get('fc_root')) != ROOTS:
        raise ValueError('Missing unique ground/turret anchors')
    if sorted(o.get('fc_muzzle') for o in SCENE.objects if o.get('fc_muzzle')) != ['left', 'right']:
        raise ValueError('Missing muzzle empties')
    capture()
    return {'scene': SCENE.name, 'objects': len(SCENE.objects)}


def pose(facing, traverse=0, presentation=False):
    restore()
    mats = {m.get('fc_material'): m for o in SCENE.objects if o.type in ('MESH', 'CURVE')
            for m in o.data.materials if m and m.get('fc_material')}
    if 'review' not in mats:
        mats['review'] = b.material('Expansion review', (.58, .055, .03), 0, .68)
        mats['review']['fc_material'] = 'review'
    for o in SCENE.objects:
        if o.get('fc_root') == 'ground':
            o.rotation_euler.z += math.radians(facing*11.25)
        if o.get('fc_root') == 'turret':
            o.rotation_euler.z += math.radians(traverse*11.25)
        if presentation and o.type in ('MESH', 'CURVE'):
            for i, mat in enumerate(o.data.materials):
                if mat and mat.get('fc_material') == 'team':
                    o.data.materials[i] = mats['review']


def isolated_output(mode, output):
    if mode != 'verify':
        return Path(output) if output else OUT
    if not output or not provenance.isolated(output, OUT):
        raise ValueError(f'verify renders need an explicit output directory outside {OUT}')
    return Path(output)


def jobs_for(mode):
    """(facing, traverse, hero, relative path)."""
    if mode in ('samples', 'verify'):
        return [(f, 0, False, f'frames/{f:02d}.png') for f in (0, 8, 16)]
    return ([(f, 0, False, f'frames/{f:02d}.png') for f in FACINGS] + [(28, 0, True, 'heroes/28.png')] +
            [(TRAVERSE_HULL, t, False, f'traverse/{TRAVERSE_HULL:02d}-{t:02d}.png') for t in TRAVERSE])


def render(mode='samples', output=None):
    """samples/verify: 3 views; review: 8 facings + 1 hero (facing 28, 640 px, red mask) + 4 traverse."""
    ready()
    if SCENE is None:
        raise RuntimeError('Build or load the saved source first')
    if mode not in ('samples', 'review', 'verify'):
        raise ValueError(mode)
    output = isolated_output(mode, output)
    if (output / (mode + '-status.json')).exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    output.mkdir(parents=True, exist_ok=True)
    jobs = jobs_for(mode)
    previous = bpy.context.window.scene
    s = SCENE
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath)
    STATE.clear()
    STATE.update(running=True, mode=mode, done=0, total=len(jobs), error=None, outputs=[], frame_size=SIZE,
                 ortho_scale=s.camera.data.ortho_scale, source_sha256=sha(SOURCE),
                 scripts={p.name: sha(p) for p in RENDERERS}, blender=bpy.app.version_string)

    def status():
        p = output / (mode + '-status.json')
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(p)

    try:
        status()
        bpy.context.window.scene = s
        for facing, traverse, hero, rel in jobs:
            pose(facing, traverse, hero)
            s.render.resolution_x = s.render.resolution_y = HERO if hero else SIZE
            s.render.resolution_percentage = 100
            path = output / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(rel)
            STATE['done'] += 1
            status()
        STATE['running'] = False
    except Exception:
        STATE.update(running=False, error=traceback.format_exc())
        raise
    finally:
        restore()
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath = render_rest
        bpy.context.window.scene = previous
        status()
    return dict(STATE)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--mode', choices=('samples', 'review', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=SOURCE,
                        help='draft source for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    SOURCE = args.source.resolve()
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        load_source()
        print(json.dumps(render(args.mode, args.output)))
