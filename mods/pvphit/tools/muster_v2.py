"""Muster Hall v2 (offline design candidate): the accepted v1 hall plus a gothic
industrial detail pass - "fortified drill chapel".

Blender CLI: --background --factory-startup --python this_file -- build [--source-dir DRAFT]
             --background --factory-startup --python this_file -- render --output NEW_DIR [--verify] [--source-dir DRAFT]

The accepted tools/army_buildings_visuals.py is loaded unchanged as a module and
pointed at the v2 paths through its module globals (SOURCE, OUT, CREATE). Its muster()
builds the v1 hall first; detail() then adds the v2 parts from
tools/army_gothic_parts.py and weathers the structural materials. The roll-up door,
recess, slats and their coordinates are untouched, so the accepted door animation
still fits. The accepted renderer's receipt lists only its own dependencies, so this
wrapper writes v2-status.json beside it with the v2 script hashes and the receipt hash.
Building frames: 256x256 RGBA, one facing, scale 0.5, offset (0,-14), ortho 9.8.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import sys

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
SOURCE = MOD / 'art/source/army-expansion-v2'
OUT = MOD / 'art/army-expansion-v2'
V2_SCRIPTS = (Path(__file__), HERE / 'army_gothic_parts.py')


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load('army_buildings_visuals_v2host', HERE / 'army_buildings_visuals.py')
gp = _load('army_gothic_parts', HERE / 'army_gothic_parts.py')
d = m.d
V1_MUSTER = m.muster


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def detail():
    """v2 parts on top of the v1 hall. All coordinates in Blender units, -Y forward."""
    gp.bind(d)
    box = d.box
    parts = lambda name: [o for o in d.SCENE.objects if o.get('fc_part', '').startswith(name)]

    # Portal: a tall pointed arch on the door pillars, a ceramic tympanum with two
    # lancets, the kiln emblem and an apex finial. Door and recess are unchanged.
    gp.pointed_arch('portal arch', 0, -.98, -.66, 2.16, 1.30, 1.42, .22, 'ceramic')
    gp.pointed_arch('portal arch iron rib', 0, -1.00, -.97, 2.16, 1.30, 1.42, .05, 'iron')
    gp.pointed_panel('portal tympanum', 0, -.80, -.66, 2.16, 1.08, 1.20, 2.10, 'ceramic')
    gp.pointed_arch('tympanum tracery', 0, -.84, -.80, 2.20, .86, .96, .05, 'iron')
    for x in (-.60, .60):
        gp.lancet('tympanum lancet', x, -.85, 2.26, 2.86, .17)
    gp.kiln_emblem('portal emblem', 0, -.86, 2.80, 1.05)
    gp.pinnacle('portal apex pinnacle', 0, -.82, 3.50, .16, .10, .24, 'ceramic')
    for x in (-1.19, 1.19):
        box('arch springer block', (x, -.84, 2.21), (.34, .34, .10), 'iron', bevel=.008)

    # Hanging ownership banners in front of the door pillars (left tail tears when damaged).
    gp.banner('portal banner', -1.10, -1.01, 2.00, .26, 1.05, tail_name='portal banner torn tail')
    gp.banner('portal banner', 1.10, -1.01, 2.00, .26, 1.05)

    # Corner buttresses get pinnacles; long sides get flying buttresses with pinnacled piers.
    for side in (-1, 1):
        gp.pinnacle('corner pinnacle', side * 1.92, -.40, 2.46, .34, .30, .46, 'ceramic')
        for y in (.50, 1.70):
            x = side * 2.53
            box('flying buttress pier', (x, y, 1.04), (.30, .34, 1.36), 'ceramic', bevel=.012)
            cap = box('flying buttress pier cap', (x - side * .02, y, 1.74), (.36, .40, .07), 'iron', bevel=.008)
            cap.rotation_euler = (0, side * .35, 0)
            gp.pinnacle('flying buttress pinnacle', x, y, 1.76, .20, .16, .30, 'ceramic')
            gp.slab('flying buttress strut', (x - side * .10, y, 1.62), (side * 2.12, y, 2.02), .20, .11, 'ceramic')
        # Barrack slits become lancets.
        gp.pointed_panel('barrack lancet head', side * 1.40, -.737, -.713, 1.82, .07, .09, 1.80, 'black')

    # Roof: pinnacled vent towers on the ventilators, crenellated side and rear copings,
    # cresting along the clerestory ridge, crenellated exhaust crown.
    for y in (.25, 1.65):
        gp.spire('vent tower spire', 1.50, y, 2.635, .20, .44)
    for side in (-1, 1):
        gp.crenellation('roof coping merlon', (side * 2.00, -.22), (side * 2.00, 2.04), 2.18, 7, (.13, .16, .13))
    gp.crenellation('roof coping merlon', (-1.86, 2.10), (1.86, 2.10), 2.18, 9, (.16, .13, .13))
    for i in range(7):
        x = -1.08 + i * .36
        gp.cone('clerestory ridge cresting', (x, 1.02, 2.83), .07, 0, .26, 'iron')
    # Clerestory cap: transverse iron ribs with rivet heads; rear-corner pinnacles;
    # iron drain spouts projecting from the front coping.
    for i in range(9):
        x = -1.12 + i * .28
        box('clerestory roof rib', (x, 1.02, 2.715), (.05, 1.16, .05), 'iron', bevel=.004)
    for y in (.50, 1.54):
        gp.rivet_row('clerestory cap rivet', (-1.16, y, 2.705), (1.16, y, 2.705), 12, .02, (0, 0, 0))
    for side in (-1, 1):
        gp.pinnacle('rear corner pinnacle', side * 1.96, 2.04, 2.18, .26, .24, .40, 'ceramic')
        spout = box('coping drain spout', (side * 1.56, -.52, 2.12), (.09, .30, .08), 'iron', bevel=.006)
        spout.rotation_euler = (-.25, 0, 0)
    for k in range(6):
        a = k * math.pi / 3
        box('exhaust crown merlon', (-1.60 + .19 * math.cos(a), 1.80 + .19 * math.sin(a), 3.15),
            (.08, .08, .10), 'iron', bevel=.004)
    gp.cone('exhaust soot ring', (-1.60, 1.80, 3.10), .21, .17, .04, 'soot', vertices=16, rot=(0, 0, 0))

    # Machinery: plinth pipe runs with valves, a cable bundle to the right lamp,
    # rivets on the lintel and the lower front wall.
    for side in (-1, 1):
        gp.pipe_run('plinth pipe', [(side * 2.28, -.88, .52), (side * 1.75, -.88, .52), (side * 1.28, -.88, .52)],
                    .05, valves=(1,))
        gp.rivet_row('lower wall rivet', (side * 1.40, -.645, .70), (side * 1.40, -.645, 1.26), 5)
    gp.cable_bundle('lintel cable bundle', [(1.25, -.95, 2.05), (1.46, -.92, 2.15), (1.80, -.89, 2.17)])
    for z in (1.915, 2.125):
        gp.rivet_row('lintel rivet', (-1.15, -.985, z), (1.15, -.985, z), 14)

    # Heraldry: chains and wax-seal tags on the right buttress shield.
    gp.chain('shield chain', (2.08, -.87, 1.82), .26, 6)
    gp.seal_tag('shield seal', 2.08, -.88, 1.52)
    gp.seal_tag('shield seal', 1.76, -.88, 1.78)

    # Damage: left banner tail torn off, left corner pinnacle broken (spike on the ground),
    # front vent spire gone with its cap, left flying buttress and pinnacle scorched.
    for o in parts('portal banner torn tail'):
        o['fc_damage_hide'] = True
    for o in parts('corner pinnacle'):
        if o.location.x < 0 and (o['fc_part'].endswith('spike') or o['fc_part'].endswith('finial')):
            o['fc_damage_hide'] = True
        if o.location.x < 0 and o['fc_part'].endswith('shaft'):
            o['fc_damage_scorch'] = True
    for o in parts('vent tower spire'):
        if o.location.y < 1:
            o['fc_damage_hide'] = True
    for o in parts('flying buttress strut'):
        if o.location.x < 0 and o.location.y < 1:
            o['fc_damage_scorch'] = True
    fallen = gp.cone('fallen pinnacle spike', (-2.30, -1.30, .52), .26, 0, .46, 'iron')
    fallen.rotation_euler = (1.25, .30, .70)
    fallen['fc_damage_only'] = True
    fallen.hide_render = True

    # Heavy weathering on the structural roles (team mask, glass and lamps untouched).
    swaps = gp.weather(d.SCENE)
    d.SCENE['fc_v2'] = 'gothic industrial detail pass'
    d.SCENE['fc_v2_scripts'] = json.dumps({p.name: sha(p) for p in V2_SCRIPTS})
    d.SCENE['fc_v2_weathered_slots'] = swaps


def muster_v2():
    V1_MUSTER()
    detail()


m.SOURCE, m.OUT = SOURCE, OUT
m.CREATE['muster'] = muster_v2


def sidecar(output):
    """v2 provenance next to the accepted renderer's receipt."""
    output = Path(output).resolve()
    receipt = output / 'render-status.json'
    doc = {'v2_scripts': {p.name: sha(p) for p in V2_SCRIPTS},
           'host_renderer': 'army_buildings_visuals.py', 'host_renderer_sha256': sha(HERE / 'army_buildings_visuals.py'),
           'render_status_sha256': sha(receipt),
           'sources': {n: sha(m.SOURCE / (n + '.blend')) for n in m.NAMES}}
    (output / 'v2-status.json').write_text(json.dumps(doc, indent=2) + '\n')
    return doc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source-dir', type=Path, default=SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    m.SOURCE = args.source_dir.resolve()
    bpy.app.driver_namespace['fc_muster_v2_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(m.build()))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        m.load_sources()
        state = m.start_render(args.output, args.verify, asynchronous=False)
        sidecar(args.output)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
