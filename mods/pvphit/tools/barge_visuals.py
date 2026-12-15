"""Lift Barge (army-expansion transport aircraft): saved-source static design exporter.

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|review|verify
                 --output DIR [--source DRAFT]

Same pipeline as tools/anvil_visuals.py and tools/aircraft_visuals.py (imported unchanged for
duct, disc, lancet, pinnacle).
Owner decisions 2026-12-03: Barge added back to the roster (transport, about 5 infantry, no
weapon, then twin chin guns added 2026-12-04); metal palette with little white (tools/aircraft_metal.py); 192 px frame at the same
world scale (ortho 7.35 = 26.1 px/BU, offset 0,-7); four flat-disc fans sharing one 1x4 rotor
sprite; a hinged rear ramp under its own `ramp` anchor (closed here, animated later).
Owner direction 2026-12-04 (v2): a winged VTOL dropship instead of the four-fan box - slab body,
swept shoulder wings with fan-in-wing lift fans over slung cruise engines, dorsal fin, landing
struts, twin chin guns. It still hovers like the Skimmer and Anvil. Genre reference only; nothing is copied.
Original grimdark-gothic design; no third-party iconography. Offline review art only.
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
from mathutils import Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


av = _load('barge_skimmer_parts', HERE / 'aircraft_visuals.py')
metal = _load('barge_metal', HERE / 'aircraft_metal.py')
d, b, e = av.d, av.b, av.e
SOURCE = MOD / 'art/source/aircraft/barge.blend'
OUT = MOD / 'art/aircraft/barge'
SIZE = 192
ORTHO = 7.35
SCENE = None
REST = {}
STATE = {}
FACINGS = tuple(range(0, 32, 4))
# Four fan-in-wing lift fans (x, y before SCALE); -Y is forward. f = inboard, r = outboard (swept back).
FANS = {'fl': (-.96, .20), 'fr': (.96, .20), 'rl': (-1.78, .42), 'rr': (1.78, .42)}
WING_Z, WING_T = 1.04, .11     # wing underside and thickness
FAN_Z, DUCT_H, DUCT_R = .98, .22, .26
SCALE = 1.15          # whole model on the ground anchor
VERSION = 2           # v2: winged VTOL dropship (owner direction 2026-12-04, replaces the four-fan box)
RENDERERS = (Path(__file__), HERE / 'aircraft_visuals.py', HERE / 'aircraft_metal.py',
             HERE / 'directorate_expansion_visuals.py', HERE / 'refine_visuals.py', HERE / 'emplacement_visuals.py')
ROOTS = ['fan_fl', 'fan_fr', 'fan_rl', 'fan_rr', 'ground', 'muzzle', 'ramp']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    d.ready()
    if STATE.get('running'):
        raise RuntimeError('A Barge batch is already running')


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


def fan(key, ground):
    """One fan-in-wing lift fan: mount empty at (0, y); Skimmer duct + disc at x inside it."""
    x, y = FANS[key]
    mount = b.empty('Barge fan mount ' + key, ground)
    mount.location = (0, y, 0)
    mount['fc_mount'] = key
    av.FAN_X = abs(x)
    av.duct('fan duct ' + key, x, mount)
    # The wing fills the ring from below: a dark well and a visible hub read as an open fan.
    d.cyl('fan well', (x, 0, WING_Z + WING_T + .004), DUCT_R + .01, .008, 'black', mount)
    d.cyl('fan well hub', (x, 0, WING_Z + WING_T + .03), .075, .05, 'edge', mount)
    pivot = av.disc('l' if x < 0 else 'r', mount)
    pivot['fc_root'] = 'fan_' + key
    pivot.name = 'FC2 Barge fan disc ' + key
    return mount


def slab(name, outline, offset, mat='iron', parent=None, bevel=.012):
    """Extrude a planar polygon (3D points) by `offset`: wings, fins, tailplane."""
    bm = bmesh.new()
    low = [bm.verts.new(p) for p in outline]
    high = [bm.verts.new(Vector(p) + Vector(offset)) for p in outline]
    n = len(low)
    bm.faces.new(low)
    bm.faces.new(high)
    for i in range(n):
        bm.faces.new((low[i], low[(i + 1) % n], high[(i + 1) % n], high[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new('Expansion ' + name)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new('Expansion ' + name, mesh)
    SCENE.collection.objects.link(o)
    b.finish(o, 'Expansion ' + name, mat, parent or d.ROOT)
    o['fc_part'] = name
    if bevel:
        mod = o.modifiers.new('Fabricated edge', 'BEVEL')
        mod.width, mod.segments = bevel, 2
        o.modifiers.new('Plate normals', 'WEIGHTED_NORMAL')
    return o


def model(ground):
    box, cyl, plate, link = d.box, d.cyl, d.plate, d.link
    top = WING_Z + WING_T
    # Slab-sided armored troop body: iron keel, steel walls, flat roof deck with a raised spine.
    plate('belly keel', 0, -.05, .92, 2.90, .30, .62, 'iron', .88)
    plate('troop bay hull', 0, .02, 1.12, 2.96, .56, 1.24, 'ceramic', .93)
    plate('roof deck', 0, .22, 1.02, 2.50, 1.20, 1.36, 'iron', .90)
    plate('dorsal spine', 0, .10, .34, 1.90, 1.34, 1.48, 'iron', .70)
    for y in (-.55, .05, .65):
        box('roof rib', (0, y, 1.40), (.98, .06, .10), 'edge', bevel=.005)
    for side in (-1, 1):
        for y in (-.95, -.25, .45, 1.10):
            box('armor skirt', (side*.575, y, .62), (.06, .60, .22), 'rust', bevel=.008)
            cyl('skirt rivet', (side*.61, y, .70), .022, .02, 'edge', rot=(0, math.pi/2, 0))
        box('side hatch frame', (side*.575, .20, .96), (.03, .58, .44), 'edge', bevel=.004)
        box('side hatch panel', (side*.568, .20, .96), (.025, .50, .36), 'iron', bevel=.004)
        av.lancet('hatch porthole', side*.59, .20, 1.00, .11, .16, side=True)
        for y in (-.75, .85):
            av.lancet('bay lancet window', side*.585, y, .94, .11, .22, 'amber', side=True)
    d.enamel('spine ownership', (0, .35, 1.49), .16, .70)
    # Stepped cockpit and a blunt armored nose with a chin sensor turret.
    plate('nose block', 0, -1.52, .98, .74, .32, 1.02, 'iron', .80)
    plate('cockpit house', 0, -1.18, .80, .86, 1.12, 1.56, 'iron', .74)
    av.lancet('central cockpit lancet', 0, -1.56, 1.24, .22, .26, 'amber')
    for x in (-.24, .24):
        av.lancet('flanking cockpit lancet', x, -1.55, 1.24, .13, .21, 'amber')
    box('cockpit tracery sill', (0, -1.58, 1.225), (.70, .05, .04), 'edge', bevel=.004)
    box('nose oxide beak', (0, -1.90, .64), (.90, .08, .26), 'rust', bevel=.012)
    for x in (-.24, .24):
        av.lancet('nose vision slit', x, -1.89, .80, .10, .14)
    # Twin chin guns in a ribbed turret under the nose (owner 2026-12-04); muzzle anchor between the tips.
    cyl('chin turret ring', (0, -1.62, .31), .21, .08, 'edge')
    box('chin gun housing', (0, -1.82, .25), (.36, .34, .18), 'iron', bevel=.014)
    for y in (-1.70, -1.82, -1.94):
        box('housing rib', (0, y, .25), (.39, .03, .21), 'edge', bevel=.004)
    cyl('turret sensor eye', (.20, -1.86, .29), .04, .05, 'amber', rot=(0, math.pi/2, 0))
    for dx in (-.075, .075):
        cyl('chin gun barrel', (dx, -2.20, .24), .036, .56, 'edge', rot=(math.pi/2, 0, 0))
        cyl('barrel jacket', (dx, -2.06, .24), .05, .18, 'iron', rot=(math.pi/2, 0, 0))
        cyl('barrel flash hider', (dx, -2.47, .24), .05, .08, 'iron', rot=(math.pi/2, 0, 0))
    muzzle = b.empty('Barge chin gun muzzle', ground)
    muzzle['fc_root'] = 'muzzle'
    muzzle.location = (0, -2.53, .24)
    for side in (-1, 1):
        d.lamp(side*.36, -1.86, 1.00)
    # Shoulder wings, swept back, with oxide leading edges and tip fences.
    for side in (-1, 1):
        x0, x1 = side*.52, side*2.30
        outline = [(x0, -.50, WING_Z), (x1, .10, WING_Z), (x1, .68, WING_Z), (x0, .90, WING_Z)]
        slab('swept wing', outline if side > 0 else outline[::-1], (0, 0, WING_T), 'iron')
        link('wing leading edge', (side*.56, -.53, top - .04), (side*2.28, .07, top - .04), .04, 'rust')
        link('wing spar rib', (side*.56, .20, top + .01), (side*2.26, .40, top + .01), .022, 'edge')
        box('wing tip fence', (side*2.33, .39, top - .02), (.06, .66, .34), 'edge', bevel=.008)
        av.pinnacle(side*2.33, .33, top + .15, .30, .07)
        d.enamel('wing ownership', (side*1.37, .70, top), .14, .10)
    # Forward-facing cruise engines slung under the lift fans.
    for key, (x, y) in FANS.items():
        ey = y - .06
        box('engine pylon', (x, ey + .02, WING_Z - .08), (.08, .38, .16), 'iron', bevel=.006)
        cyl('engine nacelle', (x, ey, .80), .16, .80, 'iron', rot=(math.pi/2, 0, 0))
        cyl('intake cowl', (x, ey - .42, .80), .185, .08, 'edge', rot=(math.pi/2, 0, 0))
        cyl('intake face', (x, ey - .465, .80), .125, .012, 'black', rot=(math.pi/2, 0, 0))
        cyl('exhaust collar', (x, ey + .43, .80), .145, .10, 'rust', rot=(math.pi/2, 0, 0))
        cyl('exhaust nozzle', (x, ey + .485, .80), .10, .012, 'black', rot=(math.pi/2, 0, 0))
        fan(key, ground)
    # Hinged rear ramp (closed); the pivot sits on the bottom edge of the rear wall.
    ramp = b.empty('Barge rear ramp hinge', ground)
    ramp['fc_root'] = 'ramp'
    ramp.location = (0, 1.50, .52)
    box('rear ramp', (0, .045, .36), (.96, .08, .70), 'iron', ramp, .012)
    for z in (.14, .36, .58):
        box('ramp tread', (0, .095, z), (.86, .03, .05), 'edge', ramp, .004)
    box('ramp oxide trim', (0, .09, .70), (1.00, .04, .06), 'rust', ramp, .004)
    for side in (-1, 1):
        cyl('ramp hinge knuckle', (side*.40, 0, 0), .06, .14, 'edge', ramp, (0, math.pi/2, 0))
        link('ramp hydraulic', (side*.55, 1.30, 1.00), (side*.50, 1.52, .78), .035, 'edge')
    box('rear lintel', (0, 1.50, 1.28), (1.10, .10, .10), 'iron', bevel=.008)
    # Tall dorsal fin with a high tailplane.
    fin = [(-.04, .92, 1.36), (-.04, 1.52, 1.36), (-.04, 1.70, 2.00), (-.04, 1.42, 2.00)]
    slab('dorsal fin', fin, (.08, 0, 0), 'iron')
    link('fin leading edge', (0, .94, 1.38), (0, 1.40, 1.99), .035, 'rust')
    tail = [(-.62, 1.58, 1.94), (-.62, 1.80, 1.94), (.62, 1.80, 1.94), (.62, 1.58, 1.94), (.12, 1.40, 1.94),
            (-.12, 1.40, 1.94)]
    slab('tailplane', tail, (0, 0, .07), 'iron')
    for side in (-1, 1):
        box('tailplane tip', (side*.64, 1.69, 1.975), (.04, .26, .14), 'edge', bevel=.005)
    d.badge((0, 1.62, 1.56), .30, True)
    cyl('fin beacon', (0, 1.56, 2.05), .04, .06, 'amber')
    for x in (-.30, .30):
        av.pinnacle(x, -.80, 1.36, .30, .09)
    # Landing struts with pad feet.
    for side in (-1, 1):
        for y in (-1.10, .95):
            link('landing strut', (side*.48, y, .40), (side*.74, y, .07), .045, 'iron')
            link('strut brace', (side*.48, y + .22, .40), (side*.72, y, .10), .025, 'edge')
            box('landing pad', (side*.76, y, .035), (.26, .32, .05), 'edge', bevel=.008)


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
        SCENE = d.SCENE = av.SCENE = b.studio('Lift Barge')
        SCENE.name = 'FC Army Expansion Lift Barge'
        SCENE.render.resolution_x = SCENE.render.resolution_y = SIZE
        SCENE.camera.data.ortho_scale = ORTHO
        SCENE['fc_asset'] = 'barge'
        SCENE['fc_model'] = 'winged VTOL dropship with twin chin guns'
        SCENE['fc_review_only'] = True
        SCENE['fc_forward'] = '-Y'
        SCENE['fc_scale'] = .5
        SCENE['fc_offset'] = [0, -7]
        SCENE['fc_frame'] = SIZE
        SCENE['fc_rotor'] = 'four fan-in-wing flat discs sharing one 1x4 overlay; fc_layer=rotor objects only'
        SCENE['fc_ramp'] = 'closed at rest; fc_root=ramp hinge rotates about local X to open'
        SCENE['fc_version'] = VERSION
        SCENE.cycles.seed = 94
        ground = d.ROOT = b.empty('Lift Barge ground anchor')
        ground['fc_root'] = 'ground'
        av.FAN_Z, av.DUCT_H, av.DUCT_R = FAN_Z, DUCT_H, DUCT_R
        av.DISC_Z = FAN_Z + DUCT_H + .05
        model(ground)
        SCENE['fc_duct'] = json.dumps({'fans': FANS, 'fan_z': FAN_Z, 'duct_h': DUCT_H, 'duct_r': DUCT_R,
                                       'disc_z': av.DISC_Z})
        ground.scale = (SCALE, SCALE, SCALE)
        SCENE['fc_model_scale'] = SCALE
        bpy.context.view_layer.update()
        metal.apply(SCENE)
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
            raise ValueError('Expected one owned Barge scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'barge':
        raise ValueError('Wrong source asset')
    if sorted(o.get('fc_root') for o in SCENE.objects if o.get('fc_root')) != ROOTS:
        raise ValueError('Missing unique ground/fan/muzzle/ramp anchors')
    capture()
    return {'scene': SCENE.name, 'objects': len(SCENE.objects)}


def pose(facing, rotor=True, presentation=False):
    restore()
    mats = {m.get('fc_material'): m for o in SCENE.objects if o.type in ('MESH', 'CURVE')
            for m in o.data.materials if m and m.get('fc_material')}
    if 'review' not in mats:
        mats['review'] = b.material('Expansion review', (.58, .055, .03), 0, .68)
        mats['review']['fc_material'] = 'review'
    for o in SCENE.objects:
        if o.get('fc_root') == 'ground':
            o.rotation_euler.z += math.radians(facing*11.25)
        if o.get('fc_layer') == 'rotor':
            o.hide_render = not rotor
        if presentation and o.type in ('MESH', 'CURVE'):
            for i, mat in enumerate(o.data.materials):
                if mat and mat.get('fc_material') == 'team':
                    o.data.materials[i] = mats['review']


def start_render(mode='samples', output=None, asynchronous=True):
    """samples/verify: 3 assembled views; review: 8 facings x {assembled, body} + 1 hero."""
    ready()
    if SCENE is None:
        raise RuntimeError('Build or load the saved source first')
    if mode not in ('samples', 'review', 'verify'):
        raise ValueError(mode)
    output = e.isolated_output(mode, output, OUT, ('verify', 'samples'))
    if (output / (mode + '-status.json')).exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    output.mkdir(parents=True, exist_ok=True)
    jobs = ([(f, 'assembled', False) for f in (0, 8, 16)] if mode in ('samples', 'verify') else
            [(f, state, False) for state in ('assembled', 'body') for f in FACINGS] + [(28, 'assembled', True)])
    previous = bpy.context.window.scene
    s = SCENE
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath)
    capture()
    STATE.clear()
    STATE.update(running=True, mode=mode, done=0, total=len(jobs), error=None, outputs=[], frame_size=SIZE,
                 ortho_scale=s.camera.data.ortho_scale, source_sha256=sha(SOURCE),
                 scripts={p.name: sha(p) for p in RENDERERS}, blender=bpy.app.version_string)

    def status():
        p = output / (mode + '-status.json')
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(p)

    def finish():
        restore()
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath = render_rest
        bpy.context.window.scene = previous

    def tick():
        try:
            facing, state, hero = jobs.pop(0)
            bpy.context.window.scene = s
            pose(facing, state == 'assembled', hero)
            s.render.resolution_x = s.render.resolution_y = 640 if hero else SIZE
            s.render.resolution_percentage = 100
            path = output / ('heroes' if hero else 'frames') / state / f'{facing:02d}.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
            STATE.update(done=STATE['done'] + 1, running=bool(jobs))
            if not jobs:
                finish()
            status()
            return .15 if jobs else None
        except Exception:
            STATE.update(running=False, error=traceback.format_exc())
            try:
                finish()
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
        finish()
        raise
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
    bpy.app.driver_namespace['fc_barge_visuals_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        load_source()
        print(json.dumps(start_render(args.mode, args.output, asynchronous=False)))
