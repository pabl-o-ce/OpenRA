"""Flak Stack (army-expansion anti-air emplacement): saved-source static review exporter.

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|review|verify
                 --output DIR [--source DRAFT]
MCP: import into a fresh retained module; build() once, else load_source(); start_render(mode, DIR).

Follows the Gatewatch exporter (tools/emplacement_visuals.py): separate ground and turret
anchors, pose(facing, damaged), reversible fc_damage_* rules and isolated verify output.
Geometry helpers come from tools/directorate_expansion_visuals.py and isolated_output()
from tools/emplacement_visuals.py; both are imported unchanged. Offline review art only.
Building frames: 256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8; turret facings 0-31.
Footprint target (owner decision 2026-12-03): 1x1, tall. 1 cell ~ 1.84 BU.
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


d = _load('flak_parts', HERE / 'directorate_expansion_visuals.py')
e = _load('flak_emplacement_contract', HERE / 'emplacement_visuals.py')
b = d.b
SOURCE = MOD / 'art/source/army-expansion/flak.blend'
OUT = MOD / 'art/army-expansion/flak'
SCENE = None
REST = {}
STATE = {}
FACINGS = tuple(range(0, 32, 4))
TURRET_Z = 2.62
ELEVATION = -55          # degrees about X; negative raises -Y-facing barrels
RENDERERS = (Path(__file__), HERE / 'directorate_expansion_visuals.py', HERE / 'refine_visuals.py',
             HERE / 'emplacement_visuals.py')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    d.ready()
    if STATE.get('running'):
        raise RuntimeError('A Flak Stack batch is already running')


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


def model(ground, turret):
    box, cyl, plate, link = d.box, d.cyl, d.plate, d.link
    # One-cell footing with four anchored corner fins.
    plate('square footing', 0, 0, 1.78, 1.78, .04, .20, 'iron', .98)
    plate('refractory pad', 0, 0, 1.62, 1.62, .20, .32, 'ceramic', .97)
    for x in (-.64, .64):
        for y in (-.64, .64):
            plate('corner anchor fin', x, y, .34, .34, .30, .86, 'ceramic', .62)
            cyl('fin anchor bolt', (x, y, .89), .07, .04, 'iron')
    # Tall narrow stack: the silhouette cue that separates it from the low Gatewatch.
    plate('stack iron skirt', 0, 0, 1.18, 1.18, .30, .78, 'iron', .95)
    plate('stack ceramic lower', 0, 0, 1.04, 1.04, .74, 1.66, 'ceramic', .92)
    plate('stack iron band', 0, 0, 1.00, 1.00, 1.62, 1.78, 'iron', .98)
    plate('stack ceramic upper', 0, 0, .96, .96, 1.74, 2.42, 'ceramic', .92)
    plate('stack crown ring', 0, 0, 1.06, 1.06, 2.38, 2.54, 'iron', .94)
    box('stack oxide shield', (0, -.505, 1.20), (.46, .05, .78), 'rust', bevel=.008)
    for z in (.95, 1.45):
        box('shield retaining strap', (0, -.535, z), (.52, .03, .05), 'edge', bevel=.005)
    box('stack ownership band', (0, -.462, 2.10), (.48, .022, .13), 'team', bevel=.003)
    box('side ownership band', (.462, 0, 2.10), (.022, .40, .13), 'team', bevel=.003)
    # Ladder on the left face, rear ammunition hoist, crown work lamps.
    for y in (-.13, .13):
        link('ladder rail', (-.60, y, .34), (-.53, y, 2.40), .025, 'edge')
    for k in range(9):
        z = .55 + k*.21
        box('ladder rung', (-.60 + .07*(z - .34)/2.06, 0, z), (.035, .26, .03), 'iron', bevel=.004)
    box('rear ammunition hoist', (0, .60, 1.36), (.40, .22, 1.96), 'iron')
    box('hoist ceramic cap', (0, .60, 2.38), (.48, .30, .10), 'ceramic', bevel=.012)
    for z in (.70, 1.20, 1.70):
        box('hoist service hatch', (0, .715, z), (.26, .02, .22), 'rust', bevel=.004)
    for x in (-.30, .30):
        d.lamp(x, -.52, 2.56)

    # Rotating head: bearing, yoke, shroud with ownership and a sensor; quad elevated guns.
    cyl('turret bearing ring', (0, 0, .05), .50, .10, 'edge', turret)
    cyl('turret bearing collar', (0, 0, .14), .40, .08, 'rust', turret)
    plate('turret yoke base', 0, .06, .92, .86, .16, .42, 'iron', .92, parent=turret)
    box('turret ceramic shroud', (0, .20, .60), (.66, .54, .38), 'ceramic', turret)
    box('turret enamel surround', (0, .22, .805), (.46, .36, .03), 'iron', turret, .008)
    box('turret ownership enamel', (0, .22, .825), (.36, .26, .015), 'team', turret, .003)
    box('rear counterweight', (0, .50, .44), (.66, .16, .30), 'rust', turret)
    box('optical sensor head', (0, -.16, .82), (.20, .20, .16), 'iron', turret, .012)
    box('sensor slit', (0, -.262, .83), (.12, .018, .05), 'black', turret, .002)
    for side in (-1, 1):
        cheek = box('replaceable cheek', (side*.40, .12, .54), (.08, .54, .34), 'ceramic', turret, .012)
        if side == 1:
            cheek['fc_damage_hide'] = True
    pivot = b.empty('Flak elevation pivot', turret)
    pivot['fc_root'] = 'guns'
    pivot.location = (0, -.04, .50)
    pivot.rotation_euler.x = math.radians(ELEVATION)
    for side in (-1, 1):
        x = side*.27
        box('gun receiver', (x, .02, 0), (.19, .50, .22), 'iron', pivot, .012)
        box('receiver heat shield', (x, -.02, .135), (.21, .40, .04), 'rust', pivot, .006)
        for dx in (-.06, .06):
            cyl('flak barrel', (x + dx, -.62, 0), .042, .96, 'edge', pivot, (math.pi/2, 0, 0))
            cyl('flash hider', (x + dx, -1.13, 0), .062, .12, 'iron', pivot, (math.pi/2, 0, 0))
        cyl('barrel clamp band', (x, -.42, 0), .14, .06, 'edge', pivot, (math.pi/2, 0, 0))
    # Damage: right cheek gone, stack shield bent and scorched, shroud scorched, shard on the pad.
    for o in SCENE.objects:
        if o.get('fc_part') == 'stack oxide shield':
            o['fc_damage_tilt'] = [.16, .0, .10]
            o['fc_damage_scorch'] = True
        if o.get('fc_part') == 'turret ceramic shroud':
            o['fc_damage_scorch'] = True
    shard = box('broken cheek shard', (.55, -.62, .37), (.30, .22, .07), 'ceramic')
    shard.rotation_euler = (.20, -.35, .40)
    shard['fc_damage_only'] = True
    shard.hide_render = True
    for o in SCENE.objects:
        parent = o
        while parent is not None and parent != turret:
            parent = parent.parent
        o['fc_layer_part'] = 'turret' if parent == turret and o != turret else 'base'
        o['fc_recoil'] = o.get('fc_part') in ('gun receiver', 'receiver heat shield', 'flak barrel',
                                              'flash hider', 'barrel clamp band')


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
        SCENE = d.SCENE = b.studio('Flak Stack', building=True)
        SCENE.name = 'FC Army Expansion Flak Stack'
        SCENE['fc_asset'] = 'flak'
        SCENE['fc_review_only'] = True
        SCENE['fc_footprint'] = 'x'
        SCENE['fc_forward'] = '-Y'
        SCENE['fc_scale'] = .5
        SCENE['fc_offset'] = [0, -14]
        SCENE.cycles.seed = 91
        ground = d.ROOT = b.empty('Flak Stack ground anchor')
        ground['fc_root'] = 'ground'
        turret = b.empty('Flak Stack turret anchor', ground)
        turret.location.z = TURRET_Z
        turret['fc_root'] = 'turret'
        model(ground, turret)
        SCENE['fc_damage_controls'] = 'fc_damage_hide, fc_damage_only, fc_damage_tilt, fc_damage_scorch'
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
            raise ValueError('Expected one owned Flak Stack scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'flak':
        raise ValueError('Wrong source asset')
    roots = sorted(o.get('fc_root') for o in SCENE.objects if o.get('fc_root'))
    if roots != ['ground', 'guns', 'turret']:
        raise ValueError('Missing unique ground/turret/guns anchors')
    capture()
    return {'scene': SCENE.name, 'objects': len(SCENE.objects)}


def pose(facing, damaged=False, presentation=False):
    restore()
    mats = {m.get('fc_material'): m for o in SCENE.objects if o.type in ('MESH', 'CURVE')
            for m in o.data.materials if m and m.get('fc_material')}
    for role, args in [('soot', ((.036, .031, .027), .1, .96, True)), ('review', ((.58, .055, .03), 0, .68))]:
        if role not in mats:
            mats[role] = b.material('Expansion ' + role, *args)
            mats[role]['fc_material'] = role
    for o in SCENE.objects:
        if o.get('fc_root') == 'turret':
            o.rotation_euler.z += math.radians(facing * 11.25)
        if o.get('fc_damage_only'):
            o.hide_render = not damaged
        if damaged and o.get('fc_damage_hide'):
            o.hide_render = True
        if damaged and o.get('fc_damage_tilt'):
            o.rotation_euler = tuple(a + t for a, t in zip(o.rotation_euler, o['fc_damage_tilt']))
        if o.type in ('MESH', 'CURVE'):
            for i, mat in enumerate(o.data.materials):
                if damaged and o.get('fc_damage_scorch'):
                    o.data.materials[i] = mats['soot']
                elif presentation and mat and mat.get('fc_material') == 'team':
                    o.data.materials[i] = mats['review']


def start_render(mode='samples', output=None, asynchronous=True):
    """samples: 3 intact views; review: intact+damaged at 8 facings + 2 heroes; verify: 3 intact views."""
    ready()
    if SCENE is None:
        raise RuntimeError('Build or load the saved source first')
    if mode not in ('samples', 'review', 'verify'):
        raise ValueError(mode)
    output = e.isolated_output(mode, output, OUT, ('verify', 'samples'))
    if (output / (mode + '-status.json')).exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    output.mkdir(parents=True, exist_ok=True)
    jobs = ([(f, False, False) for f in (0, 8, 16)] if mode in ('samples', 'verify') else
            [(f, damaged, False) for damaged in (False, True) for f in FACINGS] +
            [(28, damaged, True) for damaged in (False, True)])
    previous = bpy.context.window.scene
    s = SCENE
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage,
                   s.render.filepath, s.camera.data.ortho_scale)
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
        (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage,
         s.render.filepath, s.camera.data.ortho_scale) = render_rest
        bpy.context.window.scene = previous

    def tick():
        try:
            facing, damaged, hero = jobs.pop(0)
            bpy.context.window.scene = s
            pose(facing, damaged, hero)
            s.render.resolution_x = s.render.resolution_y = 768 if hero else 256
            s.render.resolution_percentage = 100
            s.camera.data.ortho_scale = 6.6 if hero else 9.8
            state = 'damaged' if damaged else 'intact'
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
    bpy.app.driver_namespace['fc_flak_visuals_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        load_source()
        print(json.dumps(start_render(args.mode, args.output, asynchronous=False)))
