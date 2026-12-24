"""Crucible Spire (GitHub #22, Kiln heavy ground defense): saved-source static review exporter.

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|review|verify
                 [--output DIR] [--source DRAFT]

Owner decision 2026-12-24 (step R): a turretless induction tower, Tesla-coil tier, 1x1
footprint with a tall sprite. It charges with a cyan induction glow, then fires arcs.

The accepted tools/flak_visuals.py (the 1x1 Kiln defense exporter) is loaded unchanged
and pointed at the Spire paths through its module globals (SOURCE, OUT, FACINGS,
RENDERERS, model), the same way tools/flak_v2.py wraps it. Its build(), pose(),
fc_damage_* rules, isolated start_render() and receipt are reused as they are. Detail
parts come from tools/army_gothic_parts.py (frozen) and tools/army_gothic_parts_b.py.
Frames: 256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8, forward -Y.

There is no turret, so review mode renders one view (FACINGS = (0,)). The host's anchor
contract (ground / turret / guns roots) is kept with empty turret and guns anchors.
Glowing induction parts carry fc_glow so step A can drive the charge from emission
strength without remodelling. The host scene's fc_asset stays 'flak' (its
load_source() checks it); fc_spire names the asset.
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
SOURCE = MOD / 'art/source/crucible-spire/spire.blend'
OUT = MOD / 'art/crucible-spire'
INDUCTION = ((.03, .62, .78), .10, .32, False, 2.6)    # color, metal, rough, wear, emission
H = .40                                                  # extra upper-stage height over the Flak Stack


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


f = _load('flak_visuals_spirehost', HERE / 'flak_visuals.py')
gp = _load('army_gothic_parts', HERE / 'army_gothic_parts.py')
gb = _load('army_gothic_parts_b', HERE / 'army_gothic_parts_b.py')
d, b = f.d, f.b


def glow(o):
    o['fc_glow'] = True
    return o


def model(ground, turret):
    gp.bind(d)
    gb.bind(gp)
    box, cyl, plate, link = d.box, d.cyl, d.plate, d.link
    mat = b.material('Spire induction', *INDUCTION)
    mat['fc_material'] = 'induction'
    b.MATS['induction'] = mat
    parts = lambda name: [o for o in f.SCENE.objects if o.get('fc_part', '') == name]

    # Footing: the Flak Stack's one-cell pad and corner anchor fins (same family).
    plate('square footing', 0, 0, 1.78, 1.78, .04, .20, 'iron', .98)
    plate('refractory pad', 0, 0, 1.62, 1.62, .20, .32, 'ceramic', .97)
    for x in (-.64, .64):
        for y in (-.64, .64):
            plate('corner anchor fin', x, y, .34, .34, .30, .86, 'ceramic', .62)
            cyl('fin anchor bolt', (x, y, .89), .07, .04, 'iron')
            gp.cone('corner fin finial', (x, y, 1.02), .12, 0, .26, 'iron')

    # Shaft: iron skirt, tapered two-stage ceramic tower, iron bands, crown ring.
    plate('spire iron skirt', 0, 0, 1.20, 1.20, .30, .72, 'iron', .95)
    plate('spire ceramic lower', 0, 0, 1.00, 1.00, .68, 1.62, 'ceramic', .88)
    plate('spire iron band', 0, 0, .92, .92, 1.58, 1.72, 'iron', .98)
    plate('spire ceramic upper', 0, 0, .84, .84, 1.68, 2.52 + H, 'ceramic', .84)
    plate('spire crown ring', 0, 0, .96, .96, 2.48 + H, 2.62 + H, 'iron', .94)
    gp.rivet_row('spire band rivet', (-.36, -.465, 1.65), (.36, -.465, 1.65), 8, .017)
    gp.rivet_row('spire band rivet', (.465, -.36, 1.65), (.465, .36, 1.65), 8, .017, (0, math.pi / 2, 0))

    # Front and rear buttresses up the lower stage.
    for x in (-.31, .31):
        gp.buttress('spire buttress', x, -.46, .32, 1.52, .13, .26, -1)
        gp.buttress('spire buttress', x, .46, .32, 1.52, .13, .26, 1)

    # Front: ownership banner from the iron band, cyan induction lancets on the upper stage;
    # the kiln emblem sits on the rear feeder cabinet.
    gp.banner('spire banner', 0, -.52, 1.62, .34, .66, tail_name='spire banner torn tail')
    for x in (-.17, .17):
        gp.lancet('induction lancet', x, -.39, 1.90, 2.62, .13, glow=False)
        glow(box('induction lancet glass', (x, -.405, 2.12), (.075, .006, .40), 'induction', None, 0))
    gp.lancet('induction lancet', 0, -.39, 1.84, 2.70, .10, glow=False)
    glow(box('induction lancet glass', (0, -.405, 2.10), (.055, .006, .46), 'induction', None, 0))

    # Ownership: enamel bands on the front and the right face under the crown.
    box('spire ownership band', (0, -.375, 2.80), (.46, .022, .10), 'team', bevel=.003)
    box('side ownership band', (.375, 0, 2.80), (.022, .46, .10), 'team', bevel=.003)

    # Sides: oxide heat shields with straps; right-side coolant riser; left-side ladder.
    for side in (-1, 1):
        shield = box('oxide heat shield', (side * .505, 0, 1.12), (.05, .46, .74), 'rust', bevel=.008)
        if side == 1:
            shield['fc_damage_tilt'] = [.0, .14, .10]
            shield['fc_damage_scorch'] = True
        for z in (.88, 1.36):
            box('heat shield strap', (side * .535, 0, z), (.03, .52, .05), 'edge', bevel=.005)
    gp.pipe_run('coolant riser', [(.46, .30, .74), (.55, .30, .84), (.55, .30, 2.66), (.42, .30, 2.88)], .042,
                valves=(2,), valve_axis=(0, math.pi / 2, 0))
    for y in (-.13, .13):
        link('ladder rail', (-.60, y, .34), (-.43, y, 2.86), .024, 'edge')
    for k in range(11):
        z = .55 + k * .21
        box('ladder rung', (-.60 + .17 * (z - .34) / 2.52, 0, z), (.035, .26, .03), 'iron', bevel=.004)

    # Rear: power feeder cabinet with cable bundle to the pad (the -80 power draw).
    box('power feeder cabinet', (0, .60, .92), (.46, .22, 1.06), 'iron')
    box('feeder ceramic cap', (0, .60, 1.48), (.54, .30, .09), 'ceramic', bevel=.012)
    gp.kiln_emblem('feeder emblem', 0, .725, 1.30, .30)
    for z in (.66, ):
        box('feeder service hatch', (0, .715, z), (.28, .02, .26), 'rust', bevel=.004)
    gp.cable_bundle('feeder cable', [(-.16, .72, .40), (-.30, .78, .30), (-.52, .80, .26)], 3, .022)

    # Work lamps on the crown ring.
    for x in (-.22, .22):
        d.lamp(x, -.52, 2.70 + H)

    # Crown: four iron cage ribs around the induction core, coil rings, outward arc prongs,
    # and an emitter spire on a cap ring.
    for sx in (-1, 1):
        for sy in (-1, 1):
            a, m, top = (sx * .38, sy * .38, 2.62 + H), (sx * .36, sy * .36, 3.00 + H), (sx * .13, sy * .13, 3.34 + H)
            link('crown cage rib', a, m, .045, 'iron')
            link('crown cage rib', m, top, .040, 'iron')
            gp.ball('crown cage knuckle', m, .062, 'edge')
            prong = gp.cone('arc prong', (sx * .50, sy * .50, 2.74 + H), .06, 0, .30, 'edge', None, 6, (0, 0, 0))
            prong.rotation_euler = (-sy * .75, sx * .75, 0)
    core = cyl('induction core', (0, 0, 2.96 + H), .19, .62, 'induction')
    glow(core)
    for z in (2.74 + H, 2.96 + H, 3.18 + H):
        cyl('induction coil ring', (0, 0, z), .24, .045, 'edge')
    cyl('core base collar', (0, 0, 2.64 + H), .27, .06, 'iron')
    cap = cyl('crown cap ring', (0, 0, 3.36 + H), .20, .07, 'iron')
    cap['fc_damage_scorch'] = True
    gp.spire('arc emitter', 0, 0, 3.39 + H, .09, .30)
    glow(gp.ball('emitter glow bead', (0, 0, 3.58 + H), .045, 'induction'))

    # Damage: front-right cage rib (upper half) and prong lost, a fallen rib on the pad.
    for o in parts('crown cage rib') + parts('arc prong'):
        if o.location.x > 0 and o.location.y < 0 and (o.get('fc_part') == 'arc prong' or o.location.z > 3.0 + H):
            o['fc_damage_hide'] = True
    for o in parts('spire banner torn tail'):
        o['fc_damage_hide'] = True
    # Right lancet shattered (dark), right front buttress and the crown ring scorched.
    for o in parts('induction lancet glass'):
        if o.location.x > .1:
            o['fc_damage_hide'] = True
    for o in parts('spire buttress') + parts('spire buttress cap'):
        if o.location.x > 0 and o.location.y < 0:
            o['fc_damage_scorch'] = True
    for o in parts('spire crown ring'):
        o['fc_damage_scorch'] = True
    fallen = link('fallen cage rib', (.05, -.70, .38), (.55, -.76, .42), .040, 'iron')
    fallen['fc_damage_only'] = True
    fallen.hide_render = True

    # Empty turret/guns anchors keep the host's anchor contract; everything is base layer.
    guns = b.empty('Crucible Spire unused guns anchor', turret)
    guns['fc_root'] = 'guns'
    for o in f.SCENE.objects:
        o['fc_layer_part'] = 'base'
        o['fc_recoil'] = False
    swaps = gp.weather(f.SCENE)
    f.SCENE.name = 'FC Crucible Spire'
    f.SCENE['fc_spire'] = 'Crucible Spire (FC.SPIRE), owner decision 2026-12-24'
    f.SCENE['fc_weathered_slots'] = swaps
    f.SCENE['fc_glow_parts'] = len([o for o in f.SCENE.objects if o.get('fc_glow')])


f.SOURCE, f.OUT = SOURCE, OUT
f.FACINGS = (0,)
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
    bpy.app.driver_namespace['fc_spire_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(f.build()))
    else:
        f.load_source()
        state = f.start_render(args.mode, args.output, asynchronous=False)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
