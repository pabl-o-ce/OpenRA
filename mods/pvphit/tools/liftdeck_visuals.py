"""Lift Deck (army-expansion aircraft pad): saved-source static review exporter.

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --output NEW_DIR [--verify] [--source DRAFT]
MCP: import into a fresh retained module; build() once, else load_source(); start_render(NEW_DIR).

Same contract as tools/army_buildings_visuals.py (accepted for the Muster Hall, left
unchanged): directorate_expansion_visuals.py and refine_visuals.py are imported unchanged
for geometry helpers, studio, material family and the fc_damage_* rules. build() refuses
to replace a saved source; render directories are single-use. Offline review art only.
Building frames: 256x256 RGBA, one facing, scale 0.5, offset (0,-14), ortho 9.8.
Footprint target (owner decision 2026-12-03): 2x2, one pad per building (stock Reservable).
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
SOURCE = MOD / 'art/source/army-expansion/liftdeck.blend'
OUT = MOD / 'art/army-expansion/liftdeck'
TITLE = 'Lift Deck'
spec = importlib.util.spec_from_file_location('liftdeck_parts', HERE / 'directorate_expansion_visuals.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
b = d.b
SCENE = None
STATE = {}
PAD = (0, .02)            # pad centre on the deck
DECK_Z = 1.22             # deck top
MAST = (-1.36, 1.34)
ARM_Z = 2.02
ARM_REST = 0              # degrees about Z: folded along the rear edge, pointing +X
RENDERERS = (Path(__file__), HERE / 'directorate_expansion_visuals.py', HERE / 'refine_visuals.py')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def liftdeck():
    """Raised open platform on four pylons with one marked pad, edge landing lights,
    under-deck tanks, a side stair and a rear-left control mast carrying the rearm arm."""
    box, cyl, plate, link = d.box, d.cyl, d.plate, d.link
    px, py = PAD
    plate('iron footing', 0, 0, 3.52, 3.40, .04, .20, 'iron', .985)
    plate('refractory ground slab', 0, 0, 3.32, 3.22, .20, .30, 'ceramic', .98)
    # Pylons and under-deck girders; the open under-deck is the silhouette cue.
    for x in (-1.22, 1.22):
        for y in (-1.15, 1.20):
            plate('deck support pylon', x, y, .50, .50, .30, 1.02, 'ceramic', .82)
            cyl('pylon anchor bolt', (x, y - .30, .33), .06, .04, 'iron')
    for y in (-1.15, 1.20):
        box('under-deck girder', (0, y, .96), (2.70, .20, .16), 'iron')
    for x in (-1.22, 1.22):
        box('under-deck girder', (x, .02, .96), (.20, 2.55, .16), 'iron')
    for x in (-.45, .45):
        cyl('under-deck feed tank', (x, .55, .62), .26, 1.30, 'rust', rot=(math.pi/2, 0, 0))
        for y in (.05, 1.05):
            cyl('tank collar', (x, y, .62), .28, .07, 'edge', rot=(math.pi/2, 0, 0))
    # Deck: iron frame, ceramic plates, one pad with ring markings and a centre mark.
    plate('deck iron frame', 0, .02, 3.18, 3.08, 1.02, 1.12, 'iron', .99)
    plate('ceramic deck plate', 0, .02, 3.04, 2.94, 1.10, DECK_Z, 'ceramic', .985)
    cyl('pad dark surface', (px, py, DECK_Z + .005), 1.10, .02, 'iron')
    cyl('pad marking ring', (px, py, DECK_Z + .016), 1.00, .012, 'rust')
    cyl('pad inner surface', (px, py, DECK_Z + .022), .90, .012, 'iron')
    centre = box('pad centre mark', (px, py, DECK_Z + .032), (.34, .34, .012), 'rust', bevel=0)
    centre.rotation_euler.z = math.pi / 4
    for a in range(4):
        ang = a * math.pi / 2
        chevron = box('pad approach chevron', (px + .62*math.sin(ang), py - .62*math.cos(ang), DECK_Z + .03),
                      (.22, .07, .012), 'ceramic', bevel=0)
        chevron.rotation_euler.z = ang
    # Eight edge landing lights around the pad (animated as a chase later).
    for a in range(8):
        ang = math.tau * a / 8
        x, y = px + 1.18*math.sin(ang), py - 1.18*math.cos(ang)
        cyl('landing light housing', (x, y, DECK_Z + .03), .075, .06, 'iron')
        light = cyl('landing light lens', (x, y, DECK_Z + .068), .05, .02, 'amber')
        light['fc_light_index'] = a
    # Deck-edge ownership plates and front work lamps.
    for x in (-1.20, 1.20):
        d.enamel('deck corner', (x, -1.12, DECK_Z + .02), .36, .30)
    for x in (-.80, .80):
        d.lamp(x, -1.52, 1.05)
    box('front deck fascia', (0, -1.50, 1.07), (2.80, .06, .16), 'iron', bevel=.008)
    # Side stair up to the deck on the right.
    for k in range(5):
        box('deck stair tread', (1.70, -.55 + k*.24, .40 + k*.17), (.34, .20, .06), 'edge', bevel=.006)
    link('stair handrail', (1.86, -.60, .80), (1.86, .45, 1.55), .025, 'edge')
    # Rear-left control mast with a cab, ownership, beacon and the rearm arm pivot.
    mx, my = MAST
    plate('mast base housing', mx, my, .52, .52, DECK_Z, 1.62, 'iron', .90)
    link('control mast', (mx, my, 1.60), (mx, my, 3.05), .09, 'edge')
    box('control cab', (mx, my - .04, 2.55), (.52, .46, .40), 'ceramic', bevel=.02)
    box('cab window', (mx, my - .275, 2.60), (.34, .02, .12), 'black', bevel=.003)
    box('cab ownership band', (mx + .265, my - .04, 2.48), (.02, .34, .10), 'team', bevel=.003)
    box('cab roof', (mx, my - .04, 2.79), (.58, .52, .07), 'iron', bevel=.012)
    box('mast beacon hood', (mx, my, 3.10), (.14, .14, .10), 'iron', bevel=.01)
    box('mast beacon lens', (mx, my - .075, 3.10), (.09, .02, .06), 'amber', bevel=.002)
    d.badge((mx, my - .285, 2.36), .42, True)
    arm = b.empty('Lift Deck rearm arm', d.ROOT)
    arm['fc_root'] = 'rearm_arm'
    arm.location = (mx, my, ARM_Z)
    arm.rotation_euler.z = math.radians(ARM_REST)
    cyl('arm slewing collar', (0, 0, 0), .16, .16, 'rust', arm)
    box('rearm boom', (.80, 0, 0), (1.54, .15, .14), 'iron', arm, .012)
    box('boom ceramic cover', (.70, 0, .095), (1.10, .17, .05), 'ceramic', arm, .008)
    hoist = b.empty('Lift Deck rearm hoist', arm)
    hoist['fc_root'] = 'rearm_hoist'
    hoist.location = (1.52, 0, 0)
    link('rearm drop line', (0, 0, -.04), (0, 0, -.36), .03, 'edge', hoist)
    box('rearm coupling head', (0, 0, -.43), (.20, .20, .14), 'rust', hoist, .012)
    box('coupling amber tell-tale', (0, -.105, -.43), (.08, .012, .04), 'amber', hoist, .002)
    # Damage: one front pylon cap lost, cab scorched, a deck corner plate bent, a fallen panel.
    for o in d.SCENE.objects:
        if o.get('fc_part') == 'control cab':
            o['fc_damage_scorch'] = True
        if o.get('fc_part') == 'deck corner surround' and o.location.x > 0:
            o['fc_damage_tilt'] = [.20, -.10, .06]
            o['fc_damage_scorch'] = True
        if o.get('fc_part') == 'landing light lens' and o.get('fc_light_index') == 3:
            o['fc_damage_hide'] = True
    fragment = box('fallen deck panel', (1.05, -1.62, .36), (.70, .42, .07), 'ceramic')
    fragment.rotation_euler = (.12, .10, -.30)
    fragment['fc_damage_only'] = True
    fragment.hide_render = True


def build():
    global SCENE
    d.ready()
    if SCENE is not None or SOURCE.exists():
        raise FileExistsError('Source already exists; use load_source() in a fresh module')
    previous = bpy.context.window.scene
    try:
        b.palette()
        for role, color, metal, rough in [('ceramic', (.30, .29, .24), .15, .72),
                ('iron', (.065, .082, .09), .70, .60), ('rust', (.23, .045, .025), .25, .77),
                ('edge', (.23, .255, .26), .75, .46)]:
            b.MATS[role] = b.material('Expansion ' + role, color, metal, rough, True)
        for role, mat in b.MATS.items():
            mat['fc_material'] = role
        SCENE = d.SCENE = b.studio(TITLE, building=True)
        SCENE.name = 'FC Army Expansion ' + TITLE
        SCENE.cycles.seed = 91
        SCENE['fc_asset'] = 'liftdeck'
        SCENE['fc_review_only'] = True
        SCENE['fc_building'] = True
        SCENE['fc_forward'] = '-Y'
        SCENE['fc_scale'] = .5
        SCENE['fc_offset'] = [0, -14]
        SCENE['fc_footprint'] = 'xx xx'
        d.ROOT = b.empty(TITLE + ' ground anchor')
        d.ROOT['fc_root'] = 'ground'
        liftdeck()
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(SOURCE), {SCENE}, fake_user=True, compress=True)
    finally:
        bpy.context.window.scene = previous
    return {'scene': SCENE.name, 'objects': len(SCENE.objects), 'source': str(SOURCE), 'sha256': sha(SOURCE)}


def load_source():
    global SCENE
    d.ready()
    if SCENE is not None:
        raise RuntimeError('Use a fresh module when loading saved sources')
    with bpy.data.libraries.load(str(SOURCE), link=False) as (src, dst):
        matches = [n for n in src.scenes if n.startswith('FC Army Expansion ')]
        if len(matches) != 1:
            raise ValueError('Expected one army-expansion scene')
        dst.scenes = matches
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'liftdeck':
        raise ValueError('Wrong source asset')
    return {'scene': SCENE.name, 'objects': len(SCENE.objects)}


def start_render(output, verify=False, asynchronous=True):
    """intact/00, damaged/00 and (unless verify) a 640px hero; same rules as army_buildings_visuals."""
    d.ready()
    if SCENE is None or STATE.get('running'):
        raise RuntimeError('Build or load the source first; wait for an existing batch')
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    if verify and (output == OUT or OUT in output.parents):
        raise ValueError('Verification renders must be written outside ' + str(OUT))
    output.mkdir(parents=True)
    jobs = [(False, False), (True, False)] + ([] if verify else [(False, True)])
    s = SCENE
    previous = bpy.context.window.scene
    rest = {o.name: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy(), o.hide_render,
                     list(o.data.materials) if o.type in ('MESH', 'CURVE') else None) for o in s.objects}
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.filepath)

    def restore():
        for o in s.objects:
            loc, rot, scale, hidden, mats = rest[o.name]
            o.location, o.rotation_euler, o.scale, o.hide_render = loc.copy(), rot.copy(), scale.copy(), hidden
            if mats is not None:
                for i, mat in enumerate(mats):
                    o.data.materials[i] = mat
        s.render.resolution_x, s.render.resolution_y, s.render.filepath = render_rest

    STATE.clear()
    STATE.update(running=True, done=0, total=len(jobs), error=None, outputs=[], verify=verify,
                 source_sha256=sha(SOURCE), scripts={p.name: sha(p) for p in RENDERERS},
                 blender=bpy.app.version_string)

    def status():
        tmp = output / 'render-status.tmp'
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(output / 'render-status.json')

    def finish():
        restore()
        bpy.context.window.scene = previous

    def tick():
        try:
            damaged, hero = jobs.pop(0)
            restore()
            bpy.context.window.scene = s
            mats = {m.get('fc_material'): m for o in s.objects if o.type in ('MESH', 'CURVE')
                    for m in o.data.materials if m}
            for role, args in [('soot', ((.036, .031, .027), .1, .96, True)), ('review', ((.58, .055, .03), 0, .68))]:
                if role not in mats:
                    mats[role] = b.material('Expansion ' + role, *args)
                    mats[role]['fc_material'] = role
            for o in s.objects:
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
                        elif hero and mat and mat.get('fc_material') == 'team':
                            o.data.materials[i] = mats['review']
            s.render.resolution_x = s.render.resolution_y = 640 if hero else 256
            path = output / ('hero.png' if hero else ('damaged' if damaged else 'intact') + '/00.png')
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

    status()
    if asynchronous:
        bpy.app.timers.register(tick, first_interval=.5)
    else:
        while STATE['running']:
            tick()
        if STATE['error']:
            raise RuntimeError(STATE['error'])
    return dict(STATE)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source', type=Path, default=SOURCE,
                        help='draft source for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_liftdeck_visuals_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        load_source()
        print(json.dumps(start_render(args.output, args.verify, asynchronous=False)))
