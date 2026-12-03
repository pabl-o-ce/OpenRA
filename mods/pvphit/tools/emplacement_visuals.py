"""Gatewatch Twin Sentry: saved-source Blender MCP review exporter, not runtime art.

Import in a fresh module; build() once, then load_source() for subsequent edits.
Render samples before review. Never run alongside another Blender render batch.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import traceback

import bpy

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('gatewatch_studio', HERE / 'refine_visuals.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
MOD = HERE.parent
SOURCE = MOD / 'art/source/emplacements/gatewatch-sentry.blend'
OUT = MOD / 'art/emplacements/gatewatch-sentry'
SCENE = None
REST = {}
STATE = {}
FACINGS = tuple(range(0, 32, 4))


def busy():
    return bpy.app.is_job_running('RENDER') or any(
        getattr(m, 'STATE', {}).get('running') or
        getattr(getattr(m, 'base', None), 'STATE', {}).get('running')
        for m in bpy.app.driver_namespace.values())


def ready():
    if busy() or STATE.get('running'):
        raise RuntimeError('Another Blender render/export batch is running')
    if bpy.context.mode != 'OBJECT':
        raise RuntimeError('Leave live edit/sculpt mode before creating export scenes')


def capture():
    REST.clear()
    for o in SCENE.objects:
        REST[o.name] = (o.location.copy(), o.rotation_euler.copy(), o.scale.copy(),
                        o.hide_render, list(o.data.materials) if o.type == 'MESH' else None)


def restore():
    for o in SCENE.objects:
        loc, rot, scale, hidden, mats = REST[o.name]
        o.location, o.rotation_euler, o.scale = loc.copy(), rot.copy(), scale.copy()
        o.hide_render = hidden
        if mats is not None:
            o.data.materials.clear()
            for mat in mats:
                o.data.materials.append(mat)


def build():
    """Create a new owned scene; refuse to replace any saved source."""
    global SCENE
    ready()
    if SOURCE.exists() or SCENE is not None:
        raise FileExistsError('Source/module already exists: use load_source() in a fresh module')
    previous = bpy.context.window.scene
    try:
        b.palette()
        # Match the refined heavy/core material treatment, not the first blockouts.
        for key, color, metal, rough in [
                ('ceramic', (.30, .29, .24), .15, .72),
                ('iron', (.065, .082, .09), .70, .60),
                ('rust', (.23, .045, .025), .25, .77),
                ('edge', (.23, .255, .26), .75, .46)]:
            b.MATS[key] = b.material('Gatewatch ' + key, color, metal, rough, True)
        for role, mat in b.MATS.items():
            mat['fc_material'] = role
        SCENE = b.studio('Gatewatch Twin Sentry', building=True)
        SCENE.name = 'FC Gatewatch Twin Sentry review'
        SCENE['fc_asset'] = 'gatewatch-sentry'
        SCENE['fc_review_only'] = True
        SCENE.cycles.seed = 91
        ground = b.empty('Gatewatch ground anchor')
        ground['fc_root'] = 'ground'
        turret = b.empty('Gatewatch turret anchor', ground)
        turret.location.z = .68
        turret['fc_root'] = 'turret'

        def box(name, loc, size, mat='ceramic', parent=ground, bevel=.025):
            return b.box('Gatewatch ' + name, loc, size, mat, parent, bevel)

        def cyl(name, loc, radius, depth, mat='edge', parent=ground, rot=(0, 0, 0)):
            return b.cyl('Gatewatch ' + name, loc, radius, depth, mat, parent, rot)

        def plate(name, center, width, depth, bottom, top, parent=ground, mat='ceramic'):
            x, y = center
            cut = min(width, depth) * .19
            outline = [(x-width/2+cut, y-depth/2), (x+width/2-cut, y-depth/2),
                       (x+width/2, y-depth/2+cut), (x+width/2, y+depth/2-cut),
                       (x+width/2-cut, y+depth/2), (x-width/2+cut, y+depth/2),
                       (x-width/2, y+depth/2-cut), (x-width/2, y-depth/2+cut)]
            verts = [(px, py, bottom) for px, py in outline]
            verts += [(x+(px-x)*.87, y+(py-y)*.87, top) for px, py in outline]
            faces = [tuple(reversed(range(8))), tuple(range(8, 16))]
            faces += [(i, (i+1)%8, (i+1)%8+8, i+8) for i in range(8)]
            mesh = bpy.data.meshes.new('Gatewatch ' + name)
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            obj = bpy.data.objects.new('Gatewatch ' + name, mesh)
            SCENE.collection.objects.link(obj)
            b.finish(obj, 'Gatewatch ' + name, mat, parent)
            bevel = obj.modifiers.new('Plate edge', 'BEVEL')
            bevel.width, bevel.segments = .018, 2
            obj.modifiers.new('Plate normals', 'WEIGHTED_NORMAL')
            return obj

        plate('octagonal footing', (0, 0), 3.55, 3.30, .04, .22, mat='iron')
        plate('refractory deck', (0, 0), 3.25, 3.0, .22, .35)
        cyl('turntable shadow gap', (0, 0, .42), 1.10, .17, 'black')
        cyl('turntable iron ring', (0, 0, .54), 1.02, .16, 'edge')
        cyl('protected bearing collar', (0, 0, .65), .89, .13, 'rust')
        for x in (-1.21, 1.21):
            for y in (-1.10, 1.10):
                plate('anchored buttress', (x, y), .66, .74, .27, .65)
                cyl('anchor bolt', (x, y, .66), .085, .025, 'iron')
        for side in (-1, 1):
            box('base enamel frame', (side*1.35, 0, .385), (.38, 1.03, .09), 'iron')
            box('base ownership enamel', (side*1.35, 0, .44), (.26, .85, .025), 'team')
            box('front light hood', (side*1.02, -1.41, .43), (.29, .19, .17), 'iron')
            box('amber work light', (side*1.02, -1.515, .43), (.15, .022, .055), 'amber')
        box('rear service step', (0, 1.47, .25), (.90, .29, .13), 'edge')
        for x in (-.27, 0, .27):
            box('service tread', (x, 1.47, .322), (.075, .22, .025), 'black')

        plate('rotating cradle bed', (0, .02), 2.04, 1.65, .02, .22, turret, 'iron')
        box('rear ammunition vault', (0, .56, .49), (1.46, .62, .68), 'iron', turret)
        plate('vault armored roof', (0, .56), 1.64, .77, .78, .96, turret)
        box('turret enamel surround', (0, .54, .977), (.95, .49, .045), 'iron', turret)
        box('turret ownership enamel', (0, .54, 1.006), (.77, .33, .02), 'team', turret)
        for x in (-.52, .52):
            box('rear heat shield', (x, .91, .55), (.36, .07, .45), 'rust', turret)
        for x in (-.32, -.16, 0, .16, .32):
            box('vault cooling louver', (x, .895, .38), (.075, .075, .29), 'edge', turret)
        box('central sight bridge', (0, -.33, .69), (.24, .46, .28), 'ceramic', turret)
        box('recessed optical slit', (0, -.571, .70), (.12, .025, .065), 'black', turret)

        # Equal upright bars over a crossbeam; no imported insignia.
        box('badge backing', (0, -.80, .27), (.61, .34, .04), 'rust', turret)
        for x in (-.17, 0, .17):
            box('Directorate upright', (x, -.78, .301), (.075, .19, .02), 'edge', turret)
        box('Directorate crossbeam', (0, -.925, .301), (.46, .055, .02), 'edge', turret)

        for side in (-1, 1):
            x = side*.43
            box('autocannon receiver', (x, -.22, .53), (.43, 1.06, .46), 'iron', turret)
            box('receiver ceramic lid', (x, -.17, .78), (.39, .76, .055), 'ceramic', turret)
            cyl('barrel jacket', (x, -.91, .54), .15, .56, 'rust', turret, (math.pi/2, 0, 0))
            cyl('forged barrel', (x, -1.38, .54), .105, .48, 'edge', turret, (math.pi/2, 0, 0))
            # A recessed dark bore with a projecting rim, not a luminous cap.
            cyl('muzzle rim', (x, -1.65, .54), .15, .17, 'iron', turret, (math.pi/2, 0, 0))
            cyl('recessed muzzle bore', (x, -1.738, .54), .095, .012, 'black', turret, (math.pi/2, 0, 0))
            for y in (-.74, -.95, -1.13):
                cyl('jacket band', (x, y, .54), .17, .065, 'edge', turret, (math.pi/2, 0, 0))
            # Covered feed channels and exposed mechanisms underneath the armor.
            box('protected ammunition feed', (side*.72, .10, .42), (.22, .78, .26), 'rust', turret)
            for y in (-.12, .08, .28):
                box('feed cover rib', (side*.73, y, .57), (.25, .055, .05), 'edge', turret)
            cyl('elevation trunnion', (side*.86, -.12, .46), .20, .13, 'edge', turret, (0, math.pi/2, 0))
            cheek = plate('replaceable cheek', (side*.87, .02), .32, 1.16, .22, .83, turret)
            if side == 1:
                cheek['fc_damage_hide'] = True
                shard = box('broken cheek shard', (1.01, -.40, .31), (.32, .37, .085), 'ceramic', turret)
                shard.rotation_euler = (.26, -.48, .18)
                shard['fc_damage_only'] = True
                shard.hide_render = True
            for y in (-.37, .37):
                cyl('cheek fixing', (side*.87, y, .84), .045, .035, 'iron', turret)
        # Damaged poses are evaluated relative to the edited saved rest pose.
        for o in SCENE.objects:
            if 'rear heat shield' in o.name and o.location.x > 0:
                o['fc_damage_tilt'] = [.20, .38, .10]
                o['fc_damage_scorch'] = True
            if 'receiver ceramic lid' in o.name and o.location.x > 0:
                o['fc_damage_scorch'] = True
        SCENE['fc_damage_controls'] = 'fc_damage_hide, fc_damage_only, fc_damage_tilt, fc_damage_scorch'
        capture()
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(SOURCE), {SCENE}, fake_user=True, compress=True)
        return {'source': str(SOURCE), 'objects': len(SCENE.objects), 'scene': SCENE.name}
    finally:
        bpy.context.window.scene = previous


def load_source():
    """Append the saved scene without modifying the source or the user's scene."""
    global SCENE
    ready()
    if SCENE is not None:
        raise RuntimeError('Use a fresh module when loading manually edited sources')
    with bpy.data.libraries.load(str(SOURCE), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected one owned Gatewatch scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'gatewatch-sentry':
        raise ValueError('Wrong source asset')
    roots = [o.get('fc_root') for o in SCENE.objects if o.get('fc_root')]
    if sorted(roots) != ['ground', 'turret']:
        raise ValueError('Missing unique ground/turret anchors')
    capture()
    return {'scene': SCENE.name, 'objects': len(SCENE.objects)}


def pose(facing, damaged=False, presentation=False):
    restore()
    mats = {m.get('fc_material'): m for o in SCENE.objects if o.type == 'MESH'
            for m in o.data.materials if m and m.get('fc_material')}
    # The soot/review materials may have no users in a freshly loaded source.
    for role, args in [('soot', ((.036, .031, .027), .1, .96, True)),
                       ('review', ((.58, .055, .03), 0, .68))]:
        if role not in mats:
            mats[role] = b.MATS.get(role)
            if mats[role] is None:
                mats[role] = b.material('Gatewatch ' + role, *args)
                mats[role]['fc_material'] = role
                b.MATS[role] = mats[role]
    for o in SCENE.objects:
        if o.get('fc_root') == 'turret':
            o.rotation_euler.z += math.radians(facing * 11.25)
        if o.get('fc_damage_only'):
            o.hide_render = not damaged
        if damaged and o.get('fc_damage_hide'):
            o.hide_render = True
        if damaged and o.get('fc_damage_tilt'):
            o.rotation_euler = tuple(a+d for a, d in zip(o.rotation_euler, o['fc_damage_tilt']))
        if o.type == 'MESH':
            for i, mat in enumerate(o.data.materials):
                if damaged and o.get('fc_damage_scorch'):
                    o.data.materials[i] = mats['soot']
                elif presentation and mat.get('fc_material') == 'team':
                    o.data.materials[i] = mats['review']


def isolated_output(mode, output, art, guarded=('verify',)):
    """Return the render directory; guarded modes need an isolated one.

    A reproduction written into the reviewed art directory would overwrite the
    reviewed frames, and a reviewer pointed there would compare them to themselves.
    """
    if mode not in guarded:
        return Path(output) if output else art
    if not output:
        raise ValueError(f'{mode} renders need an explicit output directory outside {art}')
    path, reviewed = Path(output).resolve(), Path(art).resolve()
    if path == reviewed or reviewed in path.parents:
        raise ValueError(f'{mode} output must be outside the reviewed art directory: {path}')
    return path


def start_render(mode='samples', output=None):
    """Sequential timer batch: samples=3 intact views, review=16 states + 2 heroes.

    verify requires an isolated reproduction directory outside OUT. No packed runtime files.
    """
    ready()
    if SCENE is None:
        raise RuntimeError('Build or load the saved source first')
    if mode not in ('samples', 'review', 'verify'):
        raise ValueError(mode)
    output = isolated_output(mode, output, OUT)
    # Check the destination before marking this module busy. A bad path must not
    # leave a phantom render blocking the next attempt.
    output.mkdir(parents=True, exist_ok=True)
    jobs = ([(f, False, False) for f in (0, 8, 16)] if mode in ('samples', 'verify') else
            [(f, damaged, False) for damaged in (False, True) for f in FACINGS] +
            [(28, damaged, True) for damaged in (False, True)])
    previous = bpy.context.window.scene
    s = SCENE
    render_rest = (s.render.resolution_x, s.render.resolution_y,
                   s.render.resolution_percentage, s.render.filepath, s.camera.data.ortho_scale)
    capture()
    STATE.clear()
    STATE.update(running=True, mode=mode, done=0, total=len(jobs), error=None,
                 source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                 script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                 outputs=[])

    def status():
        p = output / (mode + '-status.json')
        temp = p.with_suffix('.tmp')
        temp.write_text(json.dumps(STATE, indent=2) + '\n')
        temp.replace(p)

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
            size = 768 if hero else 256
            s.render.resolution_x = s.render.resolution_y = size
            s.render.resolution_percentage = 100
            s.camera.data.ortho_scale = 6.6 if hero else 9.8
            state = 'damaged' if damaged else 'intact'
            path = output / ('heroes' if hero else 'frames') / state / f'{facing:02d}.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
            STATE.update(done=STATE['done']+1, running=bool(jobs))
            if jobs:
                status()
                return .15
            finish()
            status()
        except Exception:
            STATE.update(running=False, error=traceback.format_exc())
            try:
                finish()
            finally:
                status()
        return None

    try:
        status()
        bpy.app.timers.register(tick, first_interval=.5)
    except Exception:
        STATE.update(running=False, error=traceback.format_exc())
        finish()
        raise
    return dict(STATE)
