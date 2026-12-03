"""Lift Deck v2 (offline design candidate): the accepted v1 deck plus a gothic
industrial detail pass - "cathedral landing platform".

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --output NEW_DIR [--verify] [--source DRAFT]

The accepted tools/liftdeck_visuals.py is loaded unchanged as a module and pointed at
the v2 paths through its module globals (SOURCE, OUT, liftdeck, RENDERERS). Its build()
calls the module-level liftdeck(); the v2 version runs the v1 liftdeck() first, then
adds parts from tools/army_gothic_parts.py (frozen) and tools/army_gothic_parts_b.py and
weathers the structural materials. The arm, hoist, coupling, drop line and the
fc_light_index landing lights keep their v1 names and anchors, so the accepted rearm
and landing-light animation logic still applies. The receipt lists RENDERERS.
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
SOURCE = MOD / 'art/source/army-expansion-v2/liftdeck.blend'
OUT = MOD / 'art/army-expansion-v2/liftdeck'


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


v = _load('liftdeck_visuals_v2host', HERE / 'liftdeck_visuals.py')
gp = _load('army_gothic_parts', HERE / 'army_gothic_parts.py')
gb = _load('army_gothic_parts_b', HERE / 'army_gothic_parts_b.py')
d = v.d
V1_LIFTDECK = v.liftdeck


def detail():
    gp.bind(d)
    gb.bind(gp)
    box = d.box
    z = v.DECK_Z
    mx, my = v.MAST
    parts = lambda name: [o for o in d.SCENE.objects if o.get('fc_part', '').startswith(name)]
    arm = next(o for o in d.SCENE.objects if o.get('fc_root') == 'rearm_arm')

    # Under-deck pointed arcades between the pylons: front, and turned to face the left side.
    gb.arcade('front under-deck arcade', 0, -1.31, -1.25, .30, .60, 1.94, 3)
    left = gb.arcade('left under-deck arcade', 0, -.03, .03, .30, .60, 1.85, 3)
    gb.rotate_about(left, (0, 0, 0), (0, 0, -math.pi / 2), (-1.37, .025, 0))
    for o in parts('deck support pylon'):
        o['fc_v2_pier'] = True

    # Deck rim: crenellation (gap at the right stair head), corner pinnacles, riveted fascia.
    gp.crenellation('deck rim merlon', (-1.44, -1.00), (-1.44, 1.00), z, 6, (.12, .12, .12))
    gp.crenellation('deck rim merlon', (1.44, -1.00), (1.44, .05), z, 3, (.12, .12, .12))
    gp.crenellation('deck rim merlon', (1.44, .80), (1.44, 1.10), z, 2, (.12, .12, .12))
    gp.crenellation('deck rim merlon', (-.80, 1.42), (1.10, 1.42), z, 6, (.12, .12, .12))
    for x0, x1 in ((-.95, -.45), (.45, .95)):
        gp.crenellation('deck rim merlon', (x0, -1.40), (x1, -1.40), z, 3, (.12, .12, .12))
    for x, y in ((-1.46, -1.40), (1.46, -1.40), (1.42, 1.38)):
        gp.pinnacle('deck corner pinnacle', x, y, z, .17, .18, .32, 'ceramic')
    gp.rivet_row('fascia rivet', (-1.30, -1.535, 1.07), (1.30, -1.535, 1.07), 16, .018)

    # Ownership banners hanging from the deck front over the arcade columns.
    gp.banner('deck banner', -.33, -1.56, 1.02, .18, .46)
    gp.banner('deck banner', .33, -1.56, 1.02, .18, .46, tail_name='deck banner torn tail')

    # Pad: the kiln emblem laid flat on the centre mark (top of the emblem towards +Y).
    px, py = v.PAD
    emblem = gp.kiln_emblem('pad emblem', px, 0, 0, .78)
    gb.rotate_about(emblem, (px, 0, 0), (-math.pi / 2, 0, 0), (0, py, z + .075))

    # Mast: spired tower, cab-roof pinnacles, lancet cab windows, an ownership banner.
    gp.spire('mast spire', mx, my, 3.15, .11, .46)
    for sx in (-1, 1):
        for sy in (-1, 1):
            gp.pinnacle('cab roof pinnacle', mx + sx * .25, my - .04 + sy * .22, 2.825, .07, .06, .14, 'ceramic')
    for dx in (-.10, .10):
        gp.lancet('cab lancet', mx + dx, my - .29, 2.52, 2.73, .11)
    gp.banner('mast banner', mx, my - .30, 2.12, .22, .44)

    # Machinery: feed-tank pipes with valves into the deck; cable bundle and chain on the arm.
    for x in (-.45, .45):
        gp.pipe_run('tank feed pipe', [(x, -.10, .62), (x, -.40, .62), (x, -.40, .90)], .05, valves=(1,))
    gp.cable_bundle('boom cable bundle', [(.10, .09, .05), (.80, .095, .08), (1.42, .09, .05)], 2, .018, arm)
    gp.chain('boom chain', (.95, 0, -.07), .20, 5, arm)

    # Damage: front-right deck pinnacle broken, right deck banner tail torn, spike on the ground.
    for o in parts('deck banner torn tail'):
        o['fc_damage_hide'] = True
    for o in parts('deck corner pinnacle'):
        if o.location.x > 0 and o.location.y < 0:
            if o['fc_part'].endswith(('spike', 'finial')):
                o['fc_damage_hide'] = True
            if o['fc_part'].endswith('shaft'):
                o['fc_damage_scorch'] = True
    fallen = gp.cone('fallen pinnacle spike', (1.55, -1.75, .40), .13, 0, .32, 'iron')
    fallen.rotation_euler = (1.30, .25, .60)
    fallen['fc_damage_only'] = True
    fallen.hide_render = True

    swaps = gp.weather(d.SCENE)
    d.SCENE['fc_v2'] = 'gothic industrial detail pass'
    d.SCENE['fc_v2_weathered_slots'] = swaps


def liftdeck():
    V1_LIFTDECK()
    detail()


v.SOURCE, v.OUT = SOURCE, OUT
v.liftdeck = liftdeck
v.RENDERERS = v.RENDERERS + (Path(__file__), HERE / 'army_gothic_parts.py', HERE / 'army_gothic_parts_b.py')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source', type=Path, default=SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    v.SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_liftdeck_v2_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(v.build()))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        v.load_source()
        state = v.start_render(args.output, args.verify, asynchronous=False)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
