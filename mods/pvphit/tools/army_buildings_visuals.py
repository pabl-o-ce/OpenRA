"""Army-expansion buildings (offline design candidates): Muster Hall static model.

Blender CLI: --background --factory-startup --python this_file -- build
             --background --factory-startup --python this_file -- render --output NEW_DIR [--verify]
MCP: import into a fresh retained module; build() once, else load_sources(); start_render(NEW_DIR).

The accepted tools directorate_expansion_visuals.py and refine_visuals.py are imported
unchanged: their geometry helpers, studio, palette and damage rules are reused as-is.
build() refuses to replace a saved source; render directories are single-use.
Outputs are offline review assets; no live mod, sequence, rule or existing source changes.
Building frames: 256x256 RGBA, one facing, scale 0.5, offset (0,-14), ortho 9.8.
Footprint target (owner decision 2026-12-03): 3x3 with a front apron row (xxx xxx ===).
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
SOURCE = MOD/'art/source/army-expansion'
OUT = MOD/'art/army-expansion'
NAMES = ('muster',)
TITLES = {'muster': 'Muster Hall'}
spec = importlib.util.spec_from_file_location('army_expansion_parts', HERE/'directorate_expansion_visuals.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
b = d.b
ASSETS, STATE = {}, {}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def muster():
    """Low infantry barracks: one wide roll-up door onto a front apron, stepped sill,
    corner buttresses, slit windows and a rally beacon. 1 cell ~ 1.84 BU."""
    box, cyl, plate, link = d.box, d.cyl, d.plate, d.link
    d.foundation()
    # Front apron row (the '===' footprint row): open concrete with guide stripes.
    box('front apron slab', (0, -1.62, .40), (4.70, 1.50, .08), 'edge', bevel=.012)
    for x in (-1.05, 1.05):
        box('apron guide stripe', (x, -1.70, .447), (.10, 1.18, .015), 'rust', bevel=0)
    for x in (-.45, .45):
        box('apron chevron', (x, -2.08, .447), (.40, .09, .015), 'rust', bevel=0)
    # Hall body on the back two rows; front wall face at y ~ -0.70.
    plate('hall plinth', 0, .78, 4.66, 2.98, .36, .58, 'iron', .99)
    plate('hall lower walls', 0, .80, 4.50, 2.86, .56, 1.42, 'iron', .985)
    plate('hall ceramic upper walls', 0, .82, 4.40, 2.78, 1.38, 2.12, 'ceramic', .95)
    plate('hall roof coping', 0, .86, 4.18, 2.62, 2.08, 2.18, 'iron', .98)
    plate('hall ceramic roof', 0, .88, 4.02, 2.46, 2.16, 2.26, 'ceramic', .97)
    # Raised clerestory along the hall: the barracks silhouette cue.
    plate('roof clerestory', 0, 1.02, 2.70, 1.30, 2.24, 2.62, 'ceramic', .90)
    plate('clerestory iron cap', 0, 1.02, 2.50, 1.14, 2.60, 2.70, 'iron', .94)
    for x in (-.90, -.45, .45, .90):
        box('clerestory window', (x, .395, 2.43), (.24, .02, .16), 'black', bevel=.003)
        box('clerestory amber glow', (x, .385, 2.40), (.16, .008, .05), 'amber', bevel=0)
    # Door portal: wide recess, heavy frame, ownership lintel band.
    box('door recess', (0, -.66, 1.20), (1.92, .12, 1.30), 'black', bevel=.006)
    for x in (-1.10, 1.10):
        box('door portal pillar', (x, -.78, 1.26), (.30, .30, 1.82), 'iron')
        box('pillar oxide guard', (x, -.94, 1.00), (.22, .04, .78), 'rust', bevel=.006)
    box('door portal lintel', (0, -.80, 2.02), (2.52, .34, .28), 'iron')
    box('lintel ownership band', (0, -.975, 2.02), (1.10, .022, .12), 'team', bevel=.003)
    d.badge((0, .37, 2.52), .62, True)
    # Roll-up shutter on its own pivot so the animation stage can raise it.
    door = b.empty('Muster roll-up door', d.ROOT)
    door['fc_root'] = 'door'
    door.location = (0, -.70, .58)
    for j in range(9):
        box('door shutter slat', (0, 0, .075 + j*.138), (1.84, .06, .125), 'ceramic', door, .010)
    box('door bottom rail', (0, -.02, .03), (1.88, .09, .07), 'edge', door, .008)
    # Stepped sill from the door down to the apron.
    for j, (y, z) in enumerate(((-.90, .52), (-1.08, .48), (-1.26, .44))):
        box('door sill step', (0, y, z), (2.20 - j*.12, .20, .08), 'edge', bevel=.008)
    # Front corner buttresses with work lamps and one barrack slit each side.
    for side in (-1, 1):
        x = side*1.92
        plate('front corner buttress', x, -.40, .74, .80, .36, 2.46, 'ceramic', .86)
        box('buttress oxide shield', (x, -.81, 1.36), (.52, .06, .98), 'rust', bevel=.006)
        d.lamp(x, -.86, 2.16)
        box('barrack window slit', (side*1.40, -.725, 1.62), (.14, .02, .40), 'black', bevel=.003)
        box('window amber glow', (side*1.40, -.736, 1.48), (.09, .008, .07), 'amber', bevel=0)
    # Roof: one modest ownership panel, ventilator cowls, rear exhaust and vents.
    d.enamel('hall roof', (-1.45, .30, 2.28), .62, .48)
    for x, y in ((1.50, .25), (1.50, 1.65)):
        cyl('roof ventilator drum', (x, y, 2.40), .23, .30, 'iron')
        cyl('ventilator ceramic cap', (x, y, 2.59), .29, .09, 'ceramic')
    box('rear exhaust housing', (-1.60, 1.80, 2.36), (.56, .46, .30), 'iron')
    cyl('short exhaust stack', (-1.60, 1.80, 2.78), .16, .56, 'edge')
    cyl('exhaust stack collar', (-1.60, 1.80, 3.07), .20, .06, 'rust')
    for x in (-.60, .60):
        d.vents(x, 1.86, 2.30, .46)
    # Rally beacon post on the apron corner (rally point identity).
    box('rally post base', (1.95, -2.05, .50), (.26, .26, .14), 'iron', bevel=.012)
    link('rally post mast', (1.95, -2.05, .55), (1.95, -2.05, 1.28), .045, 'edge')
    box('rally beacon hood', (1.95, -2.05, 1.32), (.16, .16, .10), 'iron', bevel=.012)
    box('rally beacon lens', (1.95, -2.135, 1.32), (.10, .02, .06), 'amber', bevel=.002)
    # Damage: one ventilator cap blown off, the left buttress shield bent and scorched.
    for o in d.SCENE.objects:
        if o.get('fc_part') == 'ventilator ceramic cap' and o.location.y < 1:
            o['fc_damage_hide'] = True
        if o.get('fc_part') == 'buttress oxide shield' and o.location.x < 0:
            o['fc_damage_tilt'] = [.18, .10, .08]
            o['fc_damage_scorch'] = True
        if o.get('fc_part') == 'hall roof surround':
            o['fc_damage_scorch'] = True
    fragment = box('fallen roof plate', (-1.55, -1.35, .52), (.70, .55, .09), 'ceramic')
    fragment.rotation_euler = (.10, -.14, .35)
    fragment['fc_damage_only'] = True
    fragment.hide_render = True


CREATE = {'muster': muster}


def build(names=NAMES):
    d.ready()
    if ASSETS or any((SOURCE/(name+'.blend')).exists() for name in names):
        raise FileExistsError('Sources already exist; use load_sources() in a fresh module')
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
        SOURCE.mkdir(parents=True, exist_ok=True)
        for name in names:
            d.SCENE = s = b.studio(TITLES[name], building=True)
            s.name = 'FC Army Expansion '+TITLES[name]
            s.cycles.seed = 91
            s['fc_asset'] = name
            s['fc_review_only'] = True
            s['fc_building'] = True
            s['fc_forward'] = '-Y'
            s['fc_scale'] = .5
            s['fc_offset'] = [0, -14]
            s['fc_footprint'] = 'xxx xxx ==='
            d.ROOT = b.empty(TITLES[name]+' ground anchor')
            d.ROOT['fc_root'] = 'ground'
            CREATE[name]()
            ASSETS[name] = s
            bpy.data.libraries.write(str(SOURCE/(name+'.blend')), {s}, fake_user=True, compress=True)
    finally:
        bpy.context.window.scene = previous
    return {name: {'scene': s.name, 'objects': len(s.objects), 'source': str(SOURCE/(name+'.blend')),
                   'sha256': sha(SOURCE/(name+'.blend'))} for name, s in ASSETS.items()}


def load_sources(names=NAMES):
    d.ready()
    if ASSETS:
        raise RuntimeError('Use a fresh module when loading saved sources')
    for name in names:
        with bpy.data.libraries.load(str(SOURCE/(name+'.blend')), link=False) as (src, dst):
            matches = [n for n in src.scenes if n.startswith('FC Army Expansion ')]
            if len(matches) != 1:
                raise ValueError('Expected one army-expansion scene in '+name)
            dst.scenes = matches
        ASSETS[name] = dst.scenes[0]
    return {name: s.name for name, s in ASSETS.items()}


def start_render(output, verify=False, asynchronous=True):
    """Intact, damaged and (unless verify) a 640px hero per building, same rules as
    directorate_expansion_visuals.start_render()."""
    d.ready()
    if not ASSETS or STATE.get('running'):
        raise RuntimeError('Build or load sources first; wait for an existing batch')
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    if output != OUT and OUT in output.parents and not verify:
        raise ValueError('Review renders go to a fresh directory, not inside '+str(OUT))
    if verify and (output == OUT or OUT in output.parents):
        raise ValueError('Verification renders must be written outside '+str(OUT))
    output.mkdir(parents=True)
    jobs = []
    for name in ASSETS:
        jobs += [(name, False, False), (name, True, False)]
        if not verify:
            jobs.append((name, False, True))
    previous = bpy.context.window.scene
    rest = {name: {o.name: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy(), o.hide_render,
                            list(o.data.materials) if o.type in ('MESH', 'CURVE') else None) for o in s.objects}
            for name, s in ASSETS.items()}
    render_rest = {name: (s.render.resolution_x, s.render.resolution_y, s.render.filepath)
                   for name, s in ASSETS.items()}

    def restore(name):
        s = ASSETS[name]
        for o in s.objects:
            loc, rot, scale, hidden, mats = rest[name][o.name]
            o.location, o.rotation_euler, o.scale, o.hide_render = loc.copy(), rot.copy(), scale.copy(), hidden
            if mats is not None:
                for i, mat in enumerate(mats):
                    o.data.materials[i] = mat
        s.render.resolution_x, s.render.resolution_y, s.render.filepath = render_rest[name]

    STATE.clear()
    STATE.update(running=True, done=0, total=len(jobs), error=None, outputs=[], verify=verify,
                 sources={name: sha(SOURCE/(name+'.blend')) for name in ASSETS},
                 scripts={p.name: sha(p) for p in (Path(__file__), HERE/'directorate_expansion_visuals.py',
                                                   HERE/'refine_visuals.py')},
                 blender=bpy.app.version_string)

    def status():
        tmp = output/'render-status.tmp'
        tmp.write_text(json.dumps(STATE, indent=2)+'\n')
        tmp.replace(output/'render-status.json')

    def finish():
        for name in ASSETS:
            restore(name)
        bpy.context.window.scene = previous

    def tick():
        try:
            name, damaged, hero = jobs.pop(0)
            restore(name)
            s = ASSETS[name]
            bpy.context.window.scene = s
            mats = {m.get('fc_material'): m for o in s.objects if o.type in ('MESH', 'CURVE')
                    for m in o.data.materials if m}
            for role, args in [('soot', ((.036, .031, .027), .1, .96, True)), ('review', ((.58, .055, .03), 0, .68))]:
                if role not in mats:
                    mats[role] = b.material('Expansion '+role, *args)
                    mats[role]['fc_material'] = role
            for o in s.objects:
                if o.get('fc_damage_only'):
                    o.hide_render = not damaged
                if damaged and o.get('fc_damage_hide'):
                    o.hide_render = True
                if damaged and o.get('fc_damage_tilt'):
                    o.rotation_euler = tuple(a+t for a, t in zip(o.rotation_euler, o['fc_damage_tilt']))
                if o.type in ('MESH', 'CURVE'):
                    for i, mat in enumerate(o.data.materials):
                        if damaged and o.get('fc_damage_scorch'):
                            o.data.materials[i] = mats['soot']
                        elif hero and mat and mat.get('fc_material') == 'team':
                            o.data.materials[i] = mats['review']
            s.render.resolution_x = s.render.resolution_y = 640 if hero else 256
            path = output/name/('hero.png' if hero else ('damaged' if damaged else 'intact')+'/00.png')
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
            STATE.update(done=STATE['done']+1, running=bool(jobs))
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
    parser.add_argument('--source-dir', type=Path, default=SOURCE,
                        help='draft source directory for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    SOURCE = args.source_dir.resolve()
    bpy.app.driver_namespace['fc_army_buildings_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        load_sources()
        print(json.dumps(start_render(args.output, args.verify, asynchronous=False)))
