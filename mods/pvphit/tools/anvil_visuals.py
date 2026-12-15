"""Anvil Gunship (army-expansion heavy aircraft): saved-source static design exporter.

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|review|verify
                 --output DIR [--source DRAFT]

Same pipeline as tools/aircraft_visuals.py (Draft Skimmer), which is imported unchanged for
its helpers (duct, disc, lancet, pinnacle); their module constants are set per fan and each
fan is built under a mount empty so the 2-fan helpers place four corner fans.
Owner decisions 2026-12-03: metal palette with little white (tools/aircraft_metal.py), a 192 px
frame at the same world scale (ortho 7.35 = 26.1 px/BU, offset 0,-7), four flat-disc fans
sharing one 1x4 rotor sprite, induction cannon (cyan seams), requires the Laboratory (rules later).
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

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


av = _load('anvil_skimmer_parts', HERE / 'aircraft_visuals.py')
metal = _load('anvil_metal', HERE / 'aircraft_metal.py')
d, b, e = av.d, av.b, av.e
SOURCE = MOD / 'art/source/aircraft/anvil.blend'
OUT = MOD / 'art/aircraft/anvil'
SIZE = 192
ORTHO = 7.35
SCENE = None
REST = {}
STATE = {}
FACINGS = tuple(range(0, 32, 4))
FAN_X, FAN_Y = 1.35, 1.12
SCALE = 1.25          # whole model on the ground anchor; ~1.35x the Skimmer on screen
FANS = {'fl': (-1, -1), 'fr': (1, -1), 'rl': (-1, 1), 'rr': (1, 1)}   # (x sign, y sign); -Y is forward
RENDERERS = (Path(__file__), HERE / 'aircraft_visuals.py', HERE / 'aircraft_metal.py',
             HERE / 'directorate_expansion_visuals.py', HERE / 'refine_visuals.py', HERE / 'emplacement_visuals.py')
ROOTS = ['fan_fl', 'fan_fr', 'fan_rl', 'fan_rr', 'ground', 'muzzle']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    d.ready()
    if STATE.get('running'):
        raise RuntimeError('An Anvil batch is already running')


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
    """One corner fan: mount empty at (0, y), Skimmer duct + disc at x inside it."""
    sx, sy = FANS[key]
    mount = b.empty('Anvil fan mount ' + key, ground)
    mount.location = (0, sy*FAN_Y, 0)
    mount['fc_mount'] = key
    av.duct('fan duct ' + key, sx*FAN_X, mount)
    pivot = av.disc('l' if sx < 0 else 'r', mount)
    pivot['fc_root'] = 'fan_' + key
    pivot.name = 'FC2 Anvil fan disc ' + key
    return mount


def model(ground):
    box, cyl, plate, link, hose = d.box, d.cyl, d.plate, d.link, d.hose
    # Heavy armored hull: iron keel, steel slab, reinforced prow, oxide belly armor.
    plate('armored belly keel', 0, .05, 1.34, 3.10, .36, .74, 'iron', .82)
    plate('hull armor slab', 0, .05, 1.44, 2.80, .70, 1.12, 'ceramic', .86)
    plate('reinforced prow', 0, -1.72, 1.12, .70, .44, 1.06, 'ceramic', .55)
    box('prow oxide armor', (0, -2.06, .74), (.74, .08, .40), 'rust', bevel=.014)
    for z in (.62, .86):
        box('prow armor strap', (0, -2.11, z), (.80, .035, .05), 'edge', bevel=.004)
    for side in (-1, 1):
        for y in (-1.0, -.35, .30, .95):
            box('belly armor plate', (side*.70, y, .56), (.07, .56, .30), 'rust', bevel=.008)
            cyl('armor rivet', (side*.745, y, .66), .026, .02, 'edge', rot=(0, math.pi/2, 0))
    # Crew citadel with amber lancet windows (the Skimmer's motif).
    plate('crew citadel', 0, -.70, 1.00, 1.10, 1.08, 1.56, 'iron', .80)
    plate('citadel crown', 0, -.70, .86, .92, 1.54, 1.66, 'ceramic', .82)
    av.lancet('central lancet window', 0, -1.262, 1.16, .24, .34, 'amber')
    for x in (-.26, .26):
        av.lancet('flanking lancet window', x, -1.262, 1.18, .13, .26, 'amber')
    box('window tracery sill', (0, -1.28, 1.145), (.74, .05, .05), 'edge', bevel=.004)
    for side in (-1, 1):
        for y in (-.20, .35, .90):
            av.lancet('hull lancet slit', side*.712, y, .80, .11, .22, side=True)
    d.enamel('spine', (0, .50, 1.13), .16, .50)
    # Keel-slung induction cannon (keeps the citadel clear): forged barrel, collars, cyan seams.
    cyl('cannon mantlet', (0, -1.30, .40), .22, .26, 'iron', rot=(math.pi/2, 0, 0))
    box('cannon receiver', (0, -.85, .40), (.34, .80, .28), 'iron', bevel=.015)
    cyl('forged induction barrel', (0, -1.98, .40), .085, 1.10, 'edge', rot=(math.pi/2, 0, 0))
    for y in (-1.55, -1.80, -2.05):
        cyl('induction collar', (0, y, .40), .15, .11, 'iron', rot=(math.pi/2, 0, 0))
        cyl('restrained induction seam', (0, y - .065, .40), .118, .022, 'cyan', rot=(math.pi/2, 0, 0))
    cyl('muzzle brake', (0, -2.55, .40), .14, .16, 'iron', rot=(math.pi/2, 0, 0))
    cyl('recessed bore', (0, -2.635, .40), .075, .01, 'black', rot=(math.pi/2, 0, 0))
    muzzle = b.empty('Anvil induction cannon muzzle', ground)
    muzzle['fc_root'] = 'muzzle'
    muzzle.location = (0, -2.66, .40)
    # Rear block: exhaust stacks, heat shield, hanging banner with the faction badge, tail lamp.
    plate('rear engine block', 0, 1.35, .96, .80, .70, 1.30, 'iron', .82)
    box('rear heat shield', (0, 1.77, 1.00), (.70, .06, .46), 'rust', bevel=.01)
    for side in (-1, 1):
        cyl('exhaust stack', (side*.28, 1.40, 1.50), .10, .56, 'iron')
        cyl('stack heat collar', (side*.28, 1.40, 1.44), .125, .10, 'rust')
        cyl('stack crown', (side*.28, 1.40, 1.79), .115, .05, 'edge')
        cyl('stack mouth', (side*.28, 1.40, 1.82), .075, .012, 'black')
        hose('stack feed pipe', [(side*.28, 1.40, 1.25), (side*.55, 1.30, 1.15), (side*.68, .95, 1.00)], .04)
    box('banner rod', (0, 1.815, 1.30), (.46, .03, .03), 'edge', bevel=.004)
    box('hanging banner', (0, 1.82, 1.12), (.36, .025, .32), 'rust', bevel=.004)
    d.badge((0, 1.835, 1.14), .44, True)
    for side in (-1, 1):
        d.lamp(side*.46, -1.98, .98)
    # Pinnacles on the hull shoulders and outrigger roots.
    for x in (-.58, .58):
        for y in (-1.25, 1.20):
            av.pinnacle(x, y, 1.10, .34, .12)
    # Four corner fans on outriggers with flying buttresses.
    for key, (sx, sy) in FANS.items():
        y = sy*FAN_Y
        x_in = sx*(FAN_X - av.DUCT_R - .07)
        link('outrigger beam', (sx*.66, y, .86), (x_in, y, av.FAN_Z + av.DUCT_H*.5), .075, 'iron')
        link('outrigger brace', (sx*.66, y - sy*.35, .80), (x_in, y - sy*.12, av.FAN_Z + av.DUCT_H*.4), .05, 'edge')
        mid = (sx*.86, y, 1.20)
        link('flying buttress', (sx*.62, y, 1.10), mid, .05, 'iron')
        link('flying buttress', mid, (x_in, y, av.FAN_Z + av.DUCT_H - .02), .05, 'iron')
        cyl('buttress cap', mid, .07, .055, 'ceramic')
        fan(key, ground)
    # Heavy skids keep the hull lifted.
    for side in (-1, 1):
        link('skid rail', (side*.60, -1.35, .09), (side*.60, 1.35, .09), .06, 'edge')
        for y in (-.85, .80):
            link('skid strut', (side*.60, y, .11), (side*.48, y, .42), .05, 'iron')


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
        SCENE = d.SCENE = av.SCENE = b.studio('Anvil Gunship')
        SCENE.name = 'FC Army Expansion Anvil Gunship'
        SCENE.render.resolution_x = SCENE.render.resolution_y = SIZE
        SCENE.camera.data.ortho_scale = ORTHO
        SCENE['fc_asset'] = 'anvil'
        SCENE['fc_review_only'] = True
        SCENE['fc_forward'] = '-Y'
        SCENE['fc_scale'] = .5
        SCENE['fc_offset'] = [0, -7]
        SCENE['fc_frame'] = SIZE
        SCENE['fc_rotor'] = 'four flat discs sharing one 1x4 overlay; fc_layer=rotor objects only'
        SCENE['fc_version'] = 1
        SCENE.cycles.seed = 91
        ground = d.ROOT = b.empty('Anvil Gunship ground anchor')
        ground['fc_root'] = 'ground'
        av.FAN_X, av.FAN_Z, av.DUCT_H, av.DUCT_R = FAN_X, .70, .34, .50
        av.DISC_Z = av.FAN_Z + av.DUCT_H + .05
        model(ground)
        SCENE['fc_duct'] = json.dumps({'fan_x': FAN_X, 'fan_y': FAN_Y, 'fan_z': av.FAN_Z, 'duct_h': av.DUCT_H,
                                       'duct_r': av.DUCT_R, 'disc_z': av.DISC_Z})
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
            raise ValueError('Expected one owned Anvil scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'anvil':
        raise ValueError('Wrong source asset')
    if sorted(o.get('fc_root') for o in SCENE.objects if o.get('fc_root')) != ROOTS:
        raise ValueError('Missing unique ground/fan/muzzle anchors')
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
    bpy.app.driver_namespace['fc_anvil_visuals_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        load_source()
        print(json.dumps(start_render(args.mode, args.output, asynchronous=False)))
