"""Mobile HQ (FC.MHQ): saved-source static design exporter. Offline review art only.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source DRAFT]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render \
      --mode samples|review|verify --output DIR [--source DRAFT]

Owner decisions 2026-12-21 (GitHub #21): "folded keep" look - a wide tracked crawler on the Cinder
running gear carrying the Directorate HQ command keep packed down for travel (glazing band, crest
badge, stowed communications sweep, buttress plates folded as skirts); 160 px frame at the vehicle
world scale (ortho 6.125 = 26.1 px/BU, same as the 128 px / 4.9 vehicles), scale 0.5, offset 0,-7.
Materials are the ground-vehicle (Cinder/Lance) palette so it sits with the HQ and the K-6.
tools/directorate_expansion_visuals.py (and through it refine_visuals.py) is imported unchanged.
The sweep paddles hang under one 'sweep' empty and the four amber lamps carry fc_blink, both for
the parked idle loop at step A. No runtime file, sequence or rule is written by this tool.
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


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d = _load('mhq_expansion_parts', HERE / 'directorate_expansion_visuals.py')
b = d.b
provenance = _load('mhq_provenance', HERE / 'provenance.py')
SOURCE = MOD / 'art/source/mobile-hq/mhq.blend'
OUT = MOD / 'art/mobile-hq'
SIZE = 160
ORTHO = 6.125         # 160 / 26.12 px per BU, the 128 px / 4.9 vehicle scale
SCENE = None
REST = {}
STATE = {}
FACINGS = tuple(range(0, 32, 4))
RENDERERS = (Path(__file__), HERE / 'directorate_expansion_visuals.py', HERE / 'refine_visuals.py',
             HERE / 'provenance.py')
ROOTS = ['ground', 'sweep']
LENGTH, WIDTH = 3.30, 3.00


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    d.ready()
    if STATE.get('running'):
        raise RuntimeError('A mobile HQ batch is already running')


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


def blinking_lamp(x, y, z, facing_back=False):
    """d.lamp() plus a tag on its amber lens for the idle blink."""
    before = set(SCENE.objects)
    d.lamp(x, y, z)
    for o in set(SCENE.objects) - before:
        if facing_back:
            o.location.y = 2*y - o.location.y
        if o.get('fc_part') == 'amber lens':
            o['fc_blink'] = 'lamp'


def model(ground):
    box, cyl, plate, link, hose = d.box, d.cyl, d.plate, d.link, d.hose
    # Crawler: Cinder running gear, wider and longer, under a low iron chassis and a ceramic deck.
    d.running_gear(LENGTH, WIDTH)
    plate('crawler chassis', 0, 0, 2.45, 3.35, .36, .80, 'iron', .95)
    plate('load deck', 0, .10, 2.30, 2.95, .78, .92, 'ceramic', .97)
    # Driving cab at the prow, low so the keep stays the silhouette.
    plate('driving cab', 0, -1.30, 1.70, .72, .88, 1.32, 'ceramic', .84)
    box('cab vision recess', (0, -1.66, 1.16), (1.10, .05, .13), 'black', bevel=.006)
    for x in (-.36, 0, .36):
        box('armored cab glazing', (x, -1.69, 1.16), (.28, .03, .06), 'edge', bevel=.003)
    plate('front heat apron', 0, -1.62, 2.00, .30, .42, .80, 'rust', .92)
    for z in (.52, .66):
        box('front shield seam', (0, -1.78, z), (1.70, .04, .04), 'iron', bevel=.004)
    for side in (-1, 1):
        blinking_lamp(side*.98, -1.50, 1.00)
    # Folded HQ: iron fortress base, ceramic command keep, glazing band, roof cap, crest badge.
    plate('folded command fortress', 0, .30, 2.05, 2.05, .90, 1.40, 'iron', .94)
    plate('command keep', 0, .30, 1.62, 1.55, 1.38, 1.96, 'ceramic', .92)
    box('observation recess', (0, -.43, 1.72), (1.25, .06, .17), 'black', bevel=.006)
    for x in (-.40, 0, .40):
        box('armored observation glazing', (x, -.465, 1.72), (.32, .03, .075), 'edge', bevel=.003)
    plate('command roof cap', 0, .30, 1.80, 1.72, 1.94, 2.08, 'ceramic', .90)
    d.badge((0, .10, 2.09), .85)
    for x in (-.58, .58):
        d.enamel('keep roof ' + ('left' if x < 0 else 'right'), (x, .62, 2.09), .34, .40)
    # Heat-exchanger cassettes (HQ motif) slung on the keep flanks.
    for side in (-1, 1):
        box('heat exchanger cassette', (side*.92, .35, 1.60), (.22, 1.15, .34), 'rust')
        for y in (-.05, .20, .45, .70):
            box('radiator ridge', (side*1.04, y, 1.60), (.06, .07, .38), 'edge', bevel=.004)
    # Perimeter buttresses folded down flat along the deck as side armour (HQ motif).
    for side in (-1, 1):
        for y in (-.55, .30, 1.15):
            plate('folded perimeter buttress', side*1.08, y, .30, .62, .86, 1.12, 'ceramic', .80)
            box('buttress replaceable shield', (side*1.24, y, 1.00), (.05, .48, .20), 'rust', bevel=.006)
            cyl('buttress anchor', (side*1.27, y, 1.00), .045, .03, 'edge', rot=(0, math.pi/2, 0))
    # Stowed communications sweep: pedestal at the rear of the keep, paddles laid fore-and-aft.
    plate('communications pedestal', 0, 1.02, .74, .48, 2.06, 2.30, 'iron', .90)
    sweep = b.empty('Mobile HQ communications sweep', ground)
    sweep['fc_root'] = 'sweep'
    sweep.location = (0, 1.02, 2.36)
    for angle in (0, math.pi/2):
        o = box('communications paddle', (0, 0, 0), (1.05, .15, .12), 'edge', parent=sweep)
        o.rotation_euler.z = angle
    cyl('sweep hub', (0, 0, .07), .11, .06, 'iron', parent=sweep)
    for x in (-.50, .50):
        box('crown guard', (x, 1.04, 2.28), (.16, .44, .34), 'ceramic')
    # Keep corner lamps (the HQ entry worklights) blink in the parked loop.
    for x in (-.70, .70):
        blinking_lamp(x, -.52, 1.36)
    # Rear: engine bay, cooling, pressure plumbing, towing beam.
    plate('rear engine bay', 0, 1.45, 1.70, .48, .88, 1.26, 'iron', .90)
    d.vents(-.42, 1.47, 1.28, .52)
    d.vents(.42, 1.47, 1.28, .52)
    box('rear heat shield', (0, 1.72, 1.04), (1.40, .06, .30), 'rust', bevel=.008)
    for side in (-1, 1):
        hose('keep feed hose', [(side*.70, 1.30, 1.30), (side*.92, 1.05, 1.42), (side*.92, .80, 1.48)], .045)
        blinking_lamp(side*.72, 1.80, 1.02, facing_back=True)
    box('rear towing beam', (0, 1.78, .42), (1.55, .16, .14), 'iron')
    for side in (-1, 1):
        cyl('tow eye', (side*.58, 1.84, .50), .085, .06, 'edge', rot=(math.pi/2, 0, 0))
    link('cab grab rail', (-.70, -1.00, 1.36), (.70, -1.00, 1.36), .03)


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
        SCENE = d.SCENE = b.studio('Mobile HQ')
        SCENE.name = 'FC Mobile HQ'
        SCENE.render.resolution_x = SCENE.render.resolution_y = SIZE
        SCENE.camera.data.ortho_scale = ORTHO
        SCENE['fc_asset'] = 'mhq'
        SCENE['fc_review_only'] = True
        SCENE['fc_forward'] = '-Y'
        SCENE['fc_scale'] = .5
        SCENE['fc_offset'] = [0, -7]
        SCENE['fc_frame'] = SIZE
        SCENE['fc_version'] = 1
        SCENE.cycles.seed = 91
        ground = d.ROOT = b.empty('Mobile HQ ground anchor')
        ground['fc_root'] = 'ground'
        model(ground)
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
            raise ValueError('Expected one owned mobile HQ scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'mhq':
        raise ValueError('Wrong source asset')
    if sorted(o.get('fc_root') for o in SCENE.objects if o.get('fc_root')) != ROOTS:
        raise ValueError('Missing unique ground/sweep anchors')
    capture()
    return {'scene': SCENE.name, 'objects': len(SCENE.objects)}


def pose(facing, presentation=False):
    restore()
    mats = {m.get('fc_material'): m for o in SCENE.objects if o.type in ('MESH', 'CURVE')
            for m in o.data.materials if m and m.get('fc_material')}
    if 'review' not in mats:
        mats['review'] = b.material('Expansion review', (.58, .055, .03), 0, .68)
        mats['review']['fc_material'] = 'review'
    for o in SCENE.objects:
        if o.get('fc_root') == 'ground':
            o.rotation_euler.z += math.radians(facing*11.25)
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


def render(mode='samples', output=None):
    """samples/verify: 3 views; review: 8 facings + 1 hero (facing 28, 640 px, red mask)."""
    ready()
    if SCENE is None:
        raise RuntimeError('Build or load the saved source first')
    if mode not in ('samples', 'review', 'verify'):
        raise ValueError(mode)
    output = isolated_output(mode, output)
    if (output / (mode + '-status.json')).exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    output.mkdir(parents=True, exist_ok=True)
    jobs = ([(f, False) for f in (0, 8, 16)] if mode in ('samples', 'verify') else
            [(f, False) for f in FACINGS] + [(28, True)])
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
        for facing, hero in jobs:
            pose(facing, hero)
            s.render.resolution_x = s.render.resolution_y = 640 if hero else SIZE
            s.render.resolution_percentage = 100
            path = output / ('heroes' if hero else 'frames') / f'{facing:02d}.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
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
