"""Draft Skimmer (army-expansion aircraft): saved-source static design exporter.

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|review|verify
                 --output DIR [--source DRAFT]
MCP: import into a fresh retained module; build() once, else load_source(); start_render(mode, DIR).

Follows the Flak Stack/Gatewatch exporters: one owned scene, a ground anchor, reversible
posing, receipts with source/renderer hashes and isolated verify/sample output. Geometry
helpers come from tools/directorate_expansion_visuals.py and isolated_output() from
tools/emplacement_visuals.py; both are imported unchanged. Offline review art only.
Vehicle frames: 128x128 RGBA, scale 0.5, offset (0,-7), ortho 4.9; facings 0-31 (non-classic).

Owner decisions 2026-12-03: flat blade disc overlay (rotor 1x4, offset rotated by the engine),
so the fan housings are drawn on the body and only the blade discs carry fc_layer='rotor'.
Landed pose is cut; no damaged state exists for units.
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


d = _load('aircraft_parts', HERE / 'directorate_expansion_visuals.py')
e = _load('aircraft_emplacement_contract', HERE / 'emplacement_visuals.py')
b = d.b
SOURCE = MOD / 'art/source/aircraft/skimmer.blend'
OUT = MOD / 'art/aircraft/skimmer'
SCENE = None
REST = {}
STATE = {}
FACINGS = tuple(range(0, 32, 4))
FAN_X = 1.10          # lateral fan centre (BU, before SCALE); hull half-width is ~.58
FAN_Z = .62           # duct bottom
DUCT_H = .32          # duct height
DUCT_R = .44          # inner duct radius
DISC_Z = FAN_Z + DUCT_H + .05    # blade disc just above the rim: the overlay hides no housing
SCALE = 1.25          # whole model, stored on the ground anchor (owner: bigger on screen, v2)
VERSION = 2           # v2: grimdark gothic armored gunship restyle (owner request 2026-12-03)
RENDERERS = (Path(__file__), HERE / 'directorate_expansion_visuals.py', HERE / 'refine_visuals.py',
             HERE / 'emplacement_visuals.py')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    d.ready()
    if STATE.get('running'):
        raise RuntimeError('A Skimmer batch is already running')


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


def duct(name, x, parent):
    """Open fan ring: thin-walled iron shroud, ceramic lip, ownership band on the upper lip."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=DUCT_R + .04, depth=DUCT_H,
                                        end_fill_type='NOTHING', location=(x, 0, FAN_Z + DUCT_H/2))
    shroud = b.finish(bpy.context.object, 'Expansion ' + name + ' shroud', 'iron', parent)
    shroud['fc_part'] = 'duct shroud'
    solid = shroud.modifiers.new('Shroud wall', 'SOLIDIFY')
    solid.thickness, solid.offset = .075, 1
    shroud.modifiers.new('Shroud normals', 'WEIGHTED_NORMAL')
    for z, minor, mat, part in [(FAN_Z + DUCT_H - .01, .055, 'ceramic', 'duct upper lip'),
                                (FAN_Z + .01, .045, 'edge', 'duct lower lip')]:
        bpy.ops.mesh.primitive_torus_add(major_radius=DUCT_R + .075, minor_radius=minor,
                                         major_segments=40, minor_segments=10, location=(x, 0, z))
        lip = b.finish(bpy.context.object, 'Expansion ' + name + ' ' + part, mat, parent)
        lip['fc_part'] = part
    bpy.ops.mesh.primitive_torus_add(major_radius=DUCT_R + .075, minor_radius=.022,
                                     major_segments=40, minor_segments=6,
                                     location=(x, 0, FAN_Z + DUCT_H + .035))
    band = b.finish(bpy.context.object, 'Expansion ' + name + ' ownership band', 'team', parent)
    band['fc_part'] = 'duct ownership band'
    # Hub and three struts below the disc keep the open ring readable at 64 px.
    d.cyl('fan hub', (x, 0, FAN_Z + DUCT_H*.55), .12, .20, 'black', parent)
    d.cyl('hub cap', (x, 0, FAN_Z + DUCT_H*.55 + .11), .085, .03, 'edge', parent)
    for k in range(3):
        a = math.tau*k/3 + math.pi/2
        d.link('duct strut', (x + .10*math.cos(a), .10*math.sin(a), FAN_Z + DUCT_H*.45),
               (x + (DUCT_R + .02)*math.cos(a), (DUCT_R + .02)*math.sin(a), FAN_Z + DUCT_H*.45), .025, 'edge', parent)


def disc(side, parent):
    """The only rotor-layer geometry: four flat blades on a pivot at the disc centre."""
    pivot = b.empty('Skimmer fan disc ' + side, parent)
    pivot['fc_root'] = 'fan_' + side
    pivot.location = ((-1 if side == 'l' else 1)*FAN_X, 0, DISC_Z)
    for k in range(4):
        a = math.tau*k/4 + .35
        blade = d.box('fan blade', (math.cos(a)*DUCT_R*.52, math.sin(a)*DUCT_R*.52, 0),
                      (DUCT_R*.92, .10, .018), 'edge', pivot, .004)
        blade.rotation_euler = (.20, 0, a)
        blade['fc_layer'] = 'rotor'
    hub = d.cyl('blade hub', (0, 0, .005), .095, .035, 'iron', pivot)
    hub['fc_layer'] = 'rotor'
    return pivot


def lancet(name, x, y, z, width, height, mat='black', depth=.03, parent=None, side=False):
    """Pointed-arch (lancet) window: a pentagonal slab standing on (x, y, z), facing -Y or +-X."""
    w, h = width/2, height
    outline = [(-w, 0), (w, 0), (w, h*.62), (0, h), (-w, h*.62)]
    if side:
        verts = [(x + s*depth/2, y + u, z + v) for s in (-1, 1) for u, v in outline]
    else:
        verts = [(x + u, y + s*depth/2, z + v) for s in (-1, 1) for u, v in outline]
    faces = [tuple(reversed(range(5))), tuple(range(5, 10))] + [(i, (i+1) % 5, (i+1) % 5 + 5, i + 5) for i in range(5)]
    mesh = bpy.data.meshes.new('Expansion ' + name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    o = bpy.data.objects.new('Expansion ' + name, mesh)
    SCENE.collection.objects.link(o)
    b.finish(o, 'Expansion ' + name, mat, parent or d.ROOT)
    o['fc_part'] = name
    return o


def pinnacle(x, y, z, height=.30, base=.11):
    """Small tapered spire with a collar: the gothic finial."""
    d.plate('pinnacle base', x, y, base*1.3, base*1.3, z, z + .05, 'iron', .95)
    d.plate('pinnacle finial', x, y, base, base, z + .05, z + height, 'edge', .12)


def model(ground):
    box, cyl, plate, link, hose = d.box, d.cyl, d.plate, d.link, d.hose
    # Bulky armored mass: iron keel, thick ceramic slab hull, heavy prow wedge, crew citadel.
    plate('armored belly keel', 0, .05, 1.02, 2.25, .34, .62, 'iron', .80)
    plate('hull armor slab', 0, .02, 1.16, 2.05, .58, .98, 'ceramic', .86)
    plate('prow wedge', 0, -1.18, .96, .72, .40, .94, 'ceramic', .55)
    box('prow oxide armor', (0, -1.47, .66), (.62, .07, .34), 'rust', bevel=.012)
    for z in (.56, .76):
        box('prow armor strap', (0, -1.51, z), (.68, .03, .045), 'edge', bevel=.004)
    plate('crew citadel', 0, -.36, .82, .95, .95, 1.32, 'iron', .80)
    plate('citadel ceramic crown', 0, -.36, .70, .80, 1.30, 1.40, 'ceramic', .82)
    # Gothic glazing: three lancet windows on the citadel front, lancet slits along the hull.
    lancet('central lancet window', 0, -.845, 1.00, .20, .30, 'amber')
    for x in (-.22, .22):
        lancet('flanking lancet window', x, -.845, 1.02, .11, .22, 'amber')
    box('window tracery sill', (0, -.86, .985), (.62, .04, .04), 'edge', bevel=.004)
    for side in (-1, 1):
        for y in (-.05, .30, .65):
            lancet('hull lancet slit', side*.585, y, .70, .10, .20, side=True)
    # Spine ownership stripe and badge; ownership also on the duct rims.
    d.enamel('spine', (0, .40, 1.00), .16, .40)
    d.badge((0, .02, 1.405), .30)
    # Exposed war machinery: twin exhaust stacks with heat collars, feed pipes.
    for side in (-1, 1):
        cyl('exhaust stack', (side*.28, .62, 1.22), .085, .52, 'iron')
        cyl('stack heat collar', (side*.28, .62, 1.18), .11, .09, 'rust')
        cyl('stack crown', (side*.28, .62, 1.49), .10, .04, 'edge')
        cyl('stack mouth', (side*.28, .62, 1.515), .065, .012, 'black')
        hose('stack feed pipe', [(side*.28, .62, .98), (side*.46, .62, .96), (side*.56, .40, .80)], .035)
    # Short armored tail with twin fins and finials; amber tail lamp.
    box('armored tail', (0, 1.30, .82), (.42, .70, .26), 'iron', bevel=.025)
    for side in (-1, 1):
        plate('tail fin', side*.17, 1.50, .06, .40, .90, 1.30, 'rust', .70)
        pinnacle(side*.17, 1.50, 1.28, .20, .07)
    box('tail lamp housing', (0, 1.67, .82), (.14, .08, .12), 'iron', bevel=.01)
    box('tail amber lens', (0, 1.715, .82), (.08, .018, .06), 'amber', bevel=.003)
    # Hull shoulder pinnacles.
    for x in (-.50, .50):
        for y in (-.70, .85):
            pinnacle(x, y, .97)
    # Stub wings carry the ducts; rivet studs on the leading edge; rocket pods under the wings.
    for side, tag in ((-1, 'l'), (1, 'r')):
        x = side*FAN_X
        plate('stub wing', side*.70, .05, .42, .82, .62, .76, 'iron', .90)
        box('wing edge trim', (side*.70, -.37, .73), (.44, .04, .05), 'edge', bevel=.006)
        for k in range(4):
            cyl('rivet stud', (side*(.53 + k*.11), -.33, .775), .022, .02, 'edge')
        # Flying buttresses from the hull shoulder to the inner duct rim, below the disc.
        for y in (-.24, .34):
            top = (x - side*(DUCT_R + .05), y, FAN_Z + DUCT_H - .02)
            mid = (side*.66, y, 1.08)
            link('flying buttress', (side*.52, y, .96), mid, .045, 'iron')
            link('flying buttress', mid, top, .045, 'iron')
            cyl('buttress cap', mid, .065, .05, 'ceramic')
        duct('fan duct ' + tag, x, ground)
        disc(tag, ground)
        box('rocket pod', (side*.74, -.12, .46), (.24, .56, .20), 'iron', bevel=.02)
        box('pod oxide band', (side*.74, .04, .46), (.26, .06, .22), 'rust', bevel=.006)
        for dx in (-.055, .055):
            for dz in (-.045, .045):
                cyl('rocket tube', (side*.74 + dx, -.405, .46 + dz), .035, .02, 'black', rot=(math.pi/2, 0, 0))
        d.lamp(side*.36, -1.30, .86)
    # Hanging banner plate under the prow with the faction badge (no borrowed iconography).
    box('banner rod', (0, -1.555, .90), (.44, .03, .03), 'edge', bevel=.004)
    box('hanging banner', (0, -1.56, .74), (.34, .025, .28), 'rust', bevel=.004)
    d.badge((0, -1.585, .76), .42, True)
    # Heavier skids keep the hull visibly lifted.
    for side in (-1, 1):
        link('skid rail', (side*.46, -.85, .09), (side*.46, .90, .09), .05, 'edge')
        for y in (-.45, .50):
            link('skid strut', (side*.46, y, .11), (side*.36, y, .40), .04, 'iron')
    # Twin chin cannon with a ribbed jacket; muzzle anchor between the barrel tips.
    cyl('chin mount', (0, -1.04, .36), .16, .10, 'iron')
    box('cannon jacket', (0, -1.20, .30), (.24, .32, .16), 'iron', bevel=.012)
    for y in (-1.10, -1.20, -1.30):
        box('jacket rib', (0, y, .30), (.27, .03, .19), 'edge', bevel=.004)
    for dx in (-.055, .055):
        cyl('cannon barrel', (dx, -1.52, .30), .032, .44, 'edge', rot=(math.pi/2, 0, 0))
        cyl('barrel flash hider', (dx, -1.75, .30), .045, .07, 'iron', rot=(math.pi/2, 0, 0))
    muzzle = b.empty('Skimmer chin cannon muzzle', ground)
    muzzle['fc_root'] = 'muzzle'
    muzzle.location = (0, -1.80, .30)


def build():
    """Create a new owned scene; refuse to replace any saved source."""
    global SCENE
    ready()
    if SOURCE.exists() or SCENE is not None:
        raise FileExistsError('Source/module already exists: use load_source() in a fresh module')
    previous = bpy.context.window.scene
    try:
        b.palette()
        for key, color, metal, rough in [('ceramic', (.30, .29, .24), .15, .72),
                ('iron', (.065, .082, .09), .70, .60), ('rust', (.23, .045, .025), .25, .77),
                ('edge', (.23, .255, .26), .75, .46)]:
            b.MATS[key] = b.material('Expansion ' + key, color, metal, rough, True)
        for role, mat in b.MATS.items():
            mat['fc_material'] = role
        SCENE = d.SCENE = b.studio('Draft Skimmer')
        SCENE.name = 'FC Army Expansion Draft Skimmer'
        SCENE['fc_asset'] = 'skimmer'
        SCENE['fc_review_only'] = True
        SCENE['fc_forward'] = '-Y'
        SCENE['fc_scale'] = .5
        SCENE['fc_offset'] = [0, -7]
        SCENE['fc_rotor'] = 'flat disc, 1 direction; fc_layer=rotor objects only'
        SCENE.cycles.seed = 91
        ground = d.ROOT = b.empty('Draft Skimmer ground anchor')
        ground['fc_root'] = 'ground'
        model(ground)
        ground.scale = (SCALE, SCALE, SCALE)
        SCENE['fc_model_scale'] = SCALE
        SCENE['fc_version'] = VERSION
        capture()
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(SOURCE), {SCENE}, fake_user=True, compress=True)
        return {'source': str(SOURCE), 'objects': len(SCENE.objects), 'scene': SCENE.name, 'sha256': sha(SOURCE)}
    finally:
        bpy.context.window.scene = previous


def load_source():
    """Append the saved scene without modifying the source or the user's scene."""
    global SCENE
    ready()
    if SCENE is not None:
        raise RuntimeError('Use a fresh module when loading saved sources')
    with bpy.data.libraries.load(str(SOURCE), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected one owned Draft Skimmer scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'skimmer':
        raise ValueError('Wrong source asset')
    roots = sorted(o.get('fc_root') for o in SCENE.objects if o.get('fc_root'))
    if roots != ['fan_l', 'fan_r', 'ground', 'muzzle']:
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
    STATE.update(running=True, mode=mode, done=0, total=len(jobs), error=None, outputs=[],
                 source_sha256=sha(SOURCE), scripts={p.name: sha(p) for p in RENDERERS},
                 blender=bpy.app.version_string)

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
            s.render.resolution_x = s.render.resolution_y = 640 if hero else 128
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
    bpy.app.driver_namespace['fc_aircraft_visuals_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        load_source()
        print(json.dumps(start_render(args.mode, args.output, asynchronous=False)))
