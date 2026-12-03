"""Flak Stack v2 (offline design candidate): the accepted v1 stack plus a gothic
industrial detail pass - "bell-tower gun mount".

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|review|verify [--output DIR] [--source DRAFT]

The accepted tools/flak_visuals.py is loaded unchanged as a module and pointed at the
v2 paths through its module globals (SOURCE, OUT, model, RENDERERS). Its build() calls
the module-level model(); the v2 model() runs the v1 model first, then adds parts from
tools/army_gothic_parts.py (frozen) and tools/army_gothic_parts_b.py, re-applies the
v1 layer/recoil tagging rule to the new parts and weathers the structural materials.
The v1 receipt lists RENDERERS, so the v2 scripts are hashed in the receipt itself.
Turret, gun pivot and recoil parts keep their v1 names and anchors.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import math
import sys

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
SOURCE = MOD / 'art/source/army-expansion-v2/flak.blend'
OUT = MOD / 'art/army-expansion-v2/flak'


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


f = _load('flak_visuals_v2host', HERE / 'flak_visuals.py')
gp = _load('army_gothic_parts', HERE / 'army_gothic_parts.py')
gb = _load('army_gothic_parts_b', HERE / 'army_gothic_parts_b.py')
d = f.d
V1_MODEL = f.model
RECOIL_PARTS = ('gun receiver', 'receiver heat shield', 'flak barrel', 'flash hider', 'barrel clamp band')


def detail(ground, turret):
    gp.bind(d)
    gb.bind(gp)
    box = d.box
    parts = lambda name: [o for o in d.SCENE.objects if o.get('fc_part', '').startswith(name)]

    # Base: ribbed diagonal buttresses up the stack from the corner fins, finials on the fins.
    for sx in (-1, 1):
        for sy in (-1, 1):
            rib = box('stack corner rib', (sx * .47, sy * .47, 1.60), (.17, .12, 1.48), 'ceramic', bevel=.01)
            rib.rotation_euler.z = math.atan2(sy, sx) + math.pi / 2
            cap = box('stack corner rib cap', (sx * .50, sy * .50, .90), (.16, .20, .07), 'iron', bevel=.006)
            cap.rotation_euler = (.45, 0, math.atan2(sy, sx) + math.pi / 2)
            gp.cone('corner fin finial', (sx * .64, sy * .64, 1.02), .13, 0, .30, 'iron')
            # Crown pinnacles on brackets just outside the turret's sweep.
            box('crown pinnacle bracket', (sx * .54, sy * .54, 2.46), (.22, .22, .10), 'iron', bevel=.006)
            gp.pinnacle('crown pinnacle', sx * .56, sy * .56, 2.51, .16, .20, .36, 'ceramic')

    # Front: hanging ownership banner from the crown, flanking lancets, kiln emblem on the shield,
    # chains with wax seals on the shield straps.
    gp.banner('crown banner', 0, -.56, 2.32, .30, .62, tail_name='crown banner torn tail')
    for x in (-.34, .34):
        gp.lancet('stack lancet', x, -.49, 1.82, 2.24, .09)
    gp.kiln_emblem('shield emblem', 0, -.56, 1.26, .48)
    for x in (-.19, .19):
        gp.chain('shield chain', (x, -.56, 1.58), .18, 5)
        gp.seal_tag('shield seal', x, -.565, 1.38)

    # Right face: twin riser pipes with valve wheels; rivets on the iron band.
    for y in (-.24, .24):
        gp.pipe_run('stack riser pipe', [(.50, y, .86), (.59, y, .96), (.59, y, 2.20), (.50, y, 2.30)], .045,
                    valves=(2,) if y < 0 else ())
    for x0, x1, y in ((-.40, .40, -.505), ):
        gp.rivet_row('stack band rivet', (x0, y, 1.70), (x1, y, 1.70), 9, .018)
    gp.rivet_row('stack band rivet', (.505, -.40, 1.70), (.505, .40, 1.70), 9, .018, (0, math.pi / 2, 0))

    # Turret: crenellated armour shroud, riveted cheeks, a wax seal on the left cheek.
    for x in (-.27, -.09, .09, .27):
        box('shroud merlon', (x, .44, .83), (.09, .08, .10), 'iron', turret, .004)
    for side in (-1, 1):
        for y in (.06, .24):
            box('shroud merlon', (side * .30, y, .83), (.08, .09, .10), 'iron', turret, .004)
        gp.rivet_row('cheek rivet', (side * .445, -.06, .62), (side * .445, .32, .62), 4, .016,
                     (0, math.pi / 2, 0), turret)
    gp.seal_tag('turret seal', -.40, -.165, .62, turret)

    # Damage: front-right crown pinnacle broken, banner tail torn, a spike on the pad.
    for o in parts('crown banner torn tail'):
        o['fc_damage_hide'] = True
    for o in parts('crown pinnacle'):
        if o.location.x > 0 and o.location.y < 0:
            if o['fc_part'].endswith(('spike', 'finial')):
                o['fc_damage_hide'] = True
            if o['fc_part'].endswith('shaft'):
                o['fc_damage_scorch'] = True
    fallen = gp.cone('fallen pinnacle spike', (-.52, -.72, .36), .10, 0, .22, 'iron')
    fallen.rotation_euler = (1.30, .25, .60)
    fallen['fc_damage_only'] = True
    fallen.hide_render = True


def model(ground, turret):
    V1_MODEL(ground, turret)
    detail(ground, turret)
    # Same layer/recoil rule as v1 model(), applied to every object (v1 tags unchanged).
    for o in f.SCENE.objects:
        parent = o
        while parent is not None and parent != turret:
            parent = parent.parent
        o['fc_layer_part'] = 'turret' if parent == turret and o != turret else 'base'
        o['fc_recoil'] = o.get('fc_part') in RECOIL_PARTS
    swaps = gp.weather(f.SCENE)
    f.SCENE['fc_v2'] = 'gothic industrial detail pass'
    f.SCENE['fc_v2_weathered_slots'] = swaps


f.SOURCE, f.OUT = SOURCE, OUT
f.model = model
f.RENDERERS = f.RENDERERS + (Path(__file__), HERE / 'army_gothic_parts.py', HERE / 'army_gothic_parts_b.py')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--mode', choices=('samples', 'review', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    f.SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_flak_v2_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(f.build()))
    else:
        f.load_source()
        state = f.start_render(args.mode, args.output, asynchronous=False)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
