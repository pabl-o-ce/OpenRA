"""Dynamo Hall (GitHub #27, Kiln advanced generator): saved-source static review exporter.

Blender CLI: --background --factory-startup --python this_file -- build [--source-dir DRAFT]
             --background --factory-startup --python this_file -- render --output NEW_DIR [--verify] [--source-dir DRAFT]

Owner decisions 2026-12-29: 3x3 footprint with a walkable front row (xxx xxx ===); an
upright rotor facing the front, off-centre on the left, with a gothic machine hall on the
right; cyan glow on the winding ring only.

The accepted tools/army_buildings_visuals.py (the 3x3 Muster Hall exporter) is loaded
unchanged and pointed at the Dynamo paths through its module globals (SOURCE, OUT, NAMES,
TITLES, CREATE), the same way tools/muster_v2.py wraps it. Detail parts come from the
frozen tools/army_gothic_parts.py. The host's receipt lists only its own dependencies, so
dynamo-status.json is written beside it.
Building frames: 256x256 RGBA, one facing, scale 0.5, offset (0,-14), ortho 9.8.

Rig contract for step A: the moving wheel is parented to the fc_root='rotor' empty, spins
about local Y and repeats every 60 degrees; damage never touches it. The winding segments
carry fc_glow (with fc_coil 0-11, counter-clockwise from the right) and do not move.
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
SOURCE = MOD / 'art/source/dynamo-hall'
OUT = MOD / 'art/dynamo-hall'
NAMES = ('dynamo',)
SCRIPTS = (Path(__file__).resolve(), HERE / 'army_gothic_parts.py')
INDUCTION = ((.03, .62, .78), .10, .32, False, 1.5)    # the Crucible Spire's hue, dimmer: this glow is constant
BRASS = ((.74, .44, .12), .35, .45, True, .22)          # slight self-light: the wheel sits in the housing's shade
VOID = ((.002, .002, .002), 0, 1)                      # inside of the roof breach
APRON_EDGE = -.92                                      # front row ends here (1 cell ~ 1.84 BU)
RX, RY, RZ = -1.16, .52, 2.28                          # rotor axis: centre x, wheel plane y, height
HX, HALF = 1.50, .84                                   # nave centre x and half width


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load('army_buildings_visuals_dynamohost', HERE / 'army_buildings_visuals.py')
gp = _load('army_gothic_parts', HERE / 'army_gothic_parts.py')
d, b = m.d, m.b


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sector(name, r0, r1, a0, a1, y0, y1, mat, parent=None, centre=(RX, RZ), steps=8):
    """Ring segment in the XZ plane between two angles (degrees), extruded from y0 to y1."""
    arc = lambda r, seq: [(centre[0] + r * math.cos(math.radians(a)), centre[1] + r * math.sin(math.radians(a)))
                          for a in seq]
    angles = [a0 + (a1 - a0) * i / steps for i in range(steps + 1)]
    return gp.prism(name, arc(r1, angles) + arc(r0, reversed(angles)), y0, y1, mat, parent)


def vault_strip(name, side, first, last, y0, y1, lift, thickness, mat):
    """Curved plate lying on the nave vault, between arc steps `first` and `last` of 12."""
    zs, hw, radius = 1.56, HALF + .07, 1.12
    outer = gp._arc(HX, zs, hw, radius, -(lift + thickness), 12, side)[first:last + 1]
    inner = gp._arc(HX, zs, hw, radius, -lift, 12, side)[first:last + 1]
    return gp.prism(name, outer + list(reversed(inner)), y0, y1, mat)


def flag(objects, **props):
    for o in objects:
        for key, value in props.items():
            o['fc_damage_' + key] = value
        if props.get('only'):
            o.hide_render = True


def rotor():
    """Moving wheel, in the local space of the rotor empty. 6-fold symmetric about Y."""
    pivot = b.empty('Dynamo rotor pivot', d.ROOT)
    pivot['fc_root'] = 'rotor'
    pivot['fc_symmetry_degrees'] = 60
    pivot.location = (RX, RY, RZ)
    front = (math.pi / 2, 0, 0)
    drum = lambda name, r, y, depth, mat: gp.cone(name, (0, y, 0), r, r, depth, mat, pivot, 24, front)
    for k in range(6):
        a = k * 60
        sector('rotor brass rim', .70, .84, a, a + 60, -.10, .06, 'brass', pivot, (0, 0), 10)
        spoke = gp.prism('rotor spoke', [(-.09, .18), (.09, .18), (.075, .74), (-.075, .74)], -.17, .04, 'brass', pivot)
        spoke.rotation_euler = (0, math.radians(a), 0)
        pole = gp.prism('rotor pole piece', [(-.15, .66), (.15, .66), (.17, .87), (-.17, .87)], -.17, .07, 'edge', pivot)
        pole.rotation_euler = (0, math.radians(a), 0)
    drum('rotor hub', .27, -.10, .30, 'iron')
    drum('rotor hub brass ring', .20, -.26, .05, 'brass')
    drum('rotor hub cap', .10, -.31, .06, 'edge')


def dynamo():
    gp.bind(d)
    box, cyl, plate = d.box, d.cyl, d.plate
    for role, args in (('induction', INDUCTION), ('brass', BRASS), ('void', VOID)):
        mat = b.material('Dynamo ' + role, *args)
        mat['fc_material'] = role
        b.MATS[role] = mat
    b.MATS['void'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = 0
    parts = lambda name: [o for o in d.SCENE.objects if o.get('fc_part', '').startswith(name)]
    d.foundation()

    # Front apron row (the '===' footprint row): low, open, guide stripes only.
    box('front apron slab', (0, -1.66, .40), (4.70, 1.42, .08), 'edge', bevel=.012)
    for x in (-2.12, -.20, .72, 2.20):
        box('apron guide stripe', (x, -1.66, .447), (.08, 1.16, .015), 'rust', bevel=0)

    # Rotor plinth: iron base, ceramic deck, ownership band and steps up to the deck.
    plate('rotor plinth base', RX, .58, 2.86, 2.80, .36, .66, 'iron', .985)
    plate('rotor plinth', RX, .60, 2.72, 2.66, .62, 1.02, 'ceramic', .97)
    box('plinth ownership surround', (RX, -.74, .84), (1.50, .05, .25), 'iron', bevel=.006)
    box('plinth ownership band', (RX, -.772, .84), (1.38, .022, .16), 'team', bevel=.003)
    box('deck machinery grating', (RX, -.22, 1.03), (1.90, .62, .04), 'black', bevel=.004)
    for i in range(9):
        box('grating bar', (RX - .84 + i * .21, -.22, 1.058), (.05, .60, .02), 'edge', bevel=.002)
    for side in (-1, 1):
        x = RX + side * 1.10
        gp.buttress('plinth buttress', x, -.70, .36, 1.00, .28, .20, -1, 1)
        d.lamp(x, -.60, 1.10)

    # Stator: cradle, back drum, black throat, iron housing ring and the cyan winding ring.
    gp.prism('stator cradle', [(RX - 1.02, 1.0), (RX + 1.02, 1.0), (RX + .92, 1.74), (RX - .92, 1.74)],
             RY - .10, 1.70, 'iron')
    gp.cone('stator back drum', (RX, 1.24, RZ), 1.02, .90, .94, 'ceramic', None, 32, (-math.pi / 2, 0, 0))
    gp.cone('stator drum band', (RX, 1.30, RZ), 1.05, 1.05, .16, 'iron', None, 32, (math.pi / 2, 0, 0))
    gp.cone('stator throat', (RX, RY + .22, RZ), .98, .98, .12, 'black', None, 32, (math.pi / 2, 0, 0))
    for k in range(4):
        sector('stator housing ring', 1.12, 1.32, k * 90, k * 90 + 90, RY - .24, RY + .36, 'iron', steps=12)
        sector('stator ceramic lip', 1.17, 1.29, k * 90, k * 90 + 90, RY - .30, RY - .22, 'ceramic', steps=12)
    for k in range(12):
        coil = sector('winding segment', .92, 1.13, k * 30 + 3, k * 30 + 27, RY - .16, RY + .10, 'induction', steps=4)
        coil['fc_glow'] = True
        coil['fc_coil'] = k
        sector('winding clamp', .90, 1.15, k * 30 - 3, k * 30 + 3, RY - .20, RY + .12, 'brass', steps=1)
    rotor()

    # Two buttressed piers hold the housing; their pinnacles top the skyline.
    for side in (-1, 1):
        x = RX + side * 1.31
        plate('rotor pier', x, .72, .40, .84, .98, 3.06, 'ceramic', .90)
        box('pier iron band', (x, .72, 2.30), (.41, .84, .10), 'iron', bevel=.008)
        gp.buttress('rotor pier buttress', x, .34, 1.00, 2.10, .28, .30, -1)
        gp.pinnacle('rotor pier pinnacle', x, .72, 3.04, .30, .26, .54, 'ceramic')
    # Key block over the ring.
    box('ring key block', (RX, RY + .06, RZ + 1.34), (.34, .56, .22), 'ceramic', bevel=.012)
    gp.cone('ring key finial', (RX, RY + .06, RZ + 1.58), .13, 0, .28, 'iron')

    # Machine hall: a narrow pointed-vault nave running front to back.
    plate('nave plinth', HX, .60, 1.98, 2.76, .36, .62, 'iron', .985)
    gp.pointed_panel('nave body', HX, -.66, 1.90, 1.56, HALF, 1.05, .58, 'ceramic', n=12)
    gp.pointed_arch('nave roof', HX, -.52, 1.94, 1.56, HALF + .07, 1.12, .09, 'iron', n=12)
    for i in range(6):
        y = -.46 + i * .46
        gp.pointed_arch('nave roof rib', HX, y, y + .09, 1.56, HALF + .12, 1.17, .07, 'edge', n=12)
    for i in range(6):
        gp.cone('nave ridge cresting', (HX, -.41 + i * .46, 2.80), .07, 0, .24, 'iron')
    gp.pointed_arch('nave gable coping', HX, -.76, -.50, 1.56, HALF + .10, 1.15, .13, 'ceramic', n=12)
    gp.pointed_arch('nave gable rib', HX, -.70, -.655, 1.56, HALF - .10, .94, .05, 'iron', n=12)
    gp.kiln_emblem('nave emblem', HX, -.70, 2.16, .74)
    for x, z1 in ((-.27, 1.62), (0, 1.72), (.27, 1.62)):
        gp.lancet('nave lancet', HX + x, -.675, .84, z1, .19, glow=False)
        gp.pointed_panel('nave lancet glass', HX + x, -.700, -.690, z1 - .22, .058, .10, .94, 'amber')
    box('nave sill', (HX, -.70, .78), (.98, .10, .07), 'iron', bevel=.006)
    for side in (-1, 1):
        gp.buttress('nave buttress', HX + side * .74, -.66, .58, 1.62, .24, .22, -1)
        gp.pinnacle('nave gable pinnacle', HX + side * .84, -.60, 1.62, .22, .22, .40, 'ceramic')
    gp.pinnacle('nave apex pinnacle', HX, -.62, 2.70, .15, .10, .26, 'ceramic')
    # Outer side: flying piers (their tops show from the game camera).
    for y in (.34, 1.42):
        box('flying pier', (2.50, y, .96), (.22, .28, 1.24), 'ceramic', bevel=.012)
        gp.pinnacle('flying pier pinnacle', 2.50, y, 1.56, .20, .14, .30, 'ceramic')
        gp.slab('flying strut', (2.44, y, 1.52), (2.22, y, 1.92), .16, .09, 'ceramic')
    # Roof: ownership plates on both slopes near the front, amber skylights behind them.
    for side in (-1, 1):
        vault_strip('nave roof enamel surround', side, 3, 9, .11, .82, .055, .02, 'iron')
        vault_strip('nave roof ownership enamel', side, 4, 8, .17, .76, .075, .02, 'team')
        for y in (.96, 1.42):
            vault_strip('nave skylight', side, 4, 7, y, y + .26, .02, .03, 'black')
            vault_strip('nave skylight glass', side, 5, 6, y + .06, y + .20, .05, .01, 'amber')

    # Link between wheel and hall: shaft housing, cables, coolant pipe, heat shields.
    box('shaft housing', (.42, .92, 1.28), (.66, .62, .62), 'iron')
    box('shaft housing cap', (.42, .92, 1.62), (.74, .70, .09), 'ceramic', bevel=.012)
    gp.cable_bundle('winding cable', [(.02, .20, 1.10), (.28, .02, 1.02), (.46, .04, .84), (.64, -.12, .74)], 3, .030)
    gp.pipe_run('coolant pipe', [(.40, .46, .60), (.40, -.40, .60), (.40, -.62, .60)], .055)
    for side in (-1, 1):
        shield = box('oxide heat shield', (RX + side * .70, -.60, 1.22), (.44, .06, .34), 'rust', bevel=.008)
        if side == 1:
            flag([shield], tilt=[.30, .26, .10], scorch=True)
        box('heat shield strap', (RX + side * .70, -.635, 1.30), (.48, .02, .04), 'edge', bevel=.003)
    gp.banner('dynamo banner', RX - 1.31, .02, 2.02, .26, .86, tail_name='dynamo banner torn tail')

    # Damage. The moving wheel is never touched, so its loop still works.
    flag([o for o in parts('winding segment') if o['fc_coil'] in (0, 1, 10, 11)], scorch=True)
    flag([o for o in parts('rotor pier pinnacle') if o.location.x > RX
          and o['fc_part'].endswith(('spike', 'finial', 'collar'))], hide=True)
    flag([o for o in parts('rotor pier pinnacle shaft') if o.location.x > RX], scorch=True)
    flag(parts('dynamo banner torn tail'), hide=True)
    flag([o for o in parts('heat shield strap') if o.location.x > RX], hide=True)
    flag([o for o in parts('nave ridge cresting') if .9 < o.location.y < 1.5], hide=True)
    # Roof breach on the right slope behind the ownership plate: dark opening, bare rafters, torn plates.
    ribs = [o for o in parts('nave roof rib') if .85 < o.data.vertices[0].co.y < 1.75
            and sum(v.co.x for v in o.data.vertices) / len(o.data.vertices) > HX]
    flag(ribs, hide=True)
    flag([o for o in parts('nave skylight') if sum(v.co.x for v in o.data.vertices) / len(o.data.vertices) > HX], hide=True)
    hole = [vault_strip('roof breach', 1, 3, 12, .90, 1.70, .05, .02, 'void')]
    hole += [vault_strip('breach broken edge', 1, first, last, y, y + .05, .06, .03, 'ceramic')
             for first, last, y in ((3, 12, .87), (3, 12, 1.69))]
    for first, last, y in ((3, 12, 1.12), (3, 8, 1.42), (10, 12, 1.42)):
        hole.append(vault_strip('exposed rafter', 1, first, last, y, y + .06, .075, .03, 'edge'))
    for first, last, y0, y1 in ((3, 5, .84, 1.00), (7, 9, .84, .94), (11, 12, .84, 1.06), (4, 6, 1.60, 1.74),
                                (9, 11, 1.64, 1.76)):
        hole.append(vault_strip('torn roof plate', 1, first, last, y0, y1, .10, .04, 'rust'))
    flag(hole, only=True)
    spike = gp.cone('fallen pinnacle spike', (.10, -1.36, .56), .25, 0, .58, 'ceramic')
    spike.rotation_euler = (1.30, .20, .70)
    slab = box('fallen roof plate', (2.02, -1.30, .50), (.52, .38, .08), 'ceramic')
    slab.rotation_euler = (.10, -.16, .40)
    flag([spike, slab], only=True)

    swaps = gp.weather(d.SCENE)
    d.SCENE['fc_dynamo'] = 'Dynamo Hall (FC.DYNAMO), owner decision 2026-12-29'
    d.SCENE['fc_weathered_slots'] = swaps
    d.SCENE['fc_scripts'] = json.dumps({p.name: sha(p) for p in SCRIPTS})


m.SOURCE, m.OUT, m.NAMES = SOURCE, OUT, NAMES
m.TITLES = {'dynamo': 'Dynamo Hall'}
m.CREATE = {'dynamo': dynamo}


def scene_checks():
    """Facts about the saved scene that the pixel reviewer cannot see."""
    s = m.ASSETS['dynamo']
    bpy.context.window.scene = s
    bpy.context.view_layer.update()
    roots = sorted(o['fc_root'] for o in s.objects if o.get('fc_root'))
    pivot = next(o for o in s.objects if o.get('fc_root') == 'rotor')
    wheel = [o for o in s.objects if o.parent == pivot]
    points = {tuple(round(c, 3) + 0. for c in o.matrix_local @ v.co) for o in wheel for v in o.data.vertices}
    c, n = math.cos(math.pi / 3), math.sin(math.pi / 3)
    near = lambda p: any(sum((a - q) ** 2 for a, q in zip(p, other)) < 1e-5 for other in points)
    symmetric = all(near((x * c + z * n, y, -x * n + z * c)) for x, y, z in points)
    tall = {}
    for o in s.objects:
        if o.type != 'MESH' or o.get('fc_damage_only'):
            continue
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            if w.y < APRON_EDGE - .06 and w.z > .50:
                tall[o['fc_part']] = round(max(tall.get(o['fc_part'], 0), w.z), 3)
    return {'roots': roots, 'wheel_parts': len(wheel), 'wheel_repeats_every_60_degrees': symmetric,
            'wheel_untouched_by_damage': not any(k.startswith('fc_damage') for o in wheel for k in o.keys()),
            'glow_segments': sum(1 for o in s.objects if o.get('fc_glow')), 'tall_parts_in_front_row': tall}


def sidecar(output):
    output = Path(output).resolve()
    doc = {'scripts': {p.name: sha(p) for p in SCRIPTS},
           'host_renderer': 'army_buildings_visuals.py',
           'host_renderer_sha256': sha(HERE / 'army_buildings_visuals.py'),
           'render_status_sha256': sha(output / 'render-status.json'),
           'sources': {n: sha(m.SOURCE / (n + '.blend')) for n in NAMES},
           'scene_checks': scene_checks()}
    (output / 'dynamo-status.json').write_text(json.dumps(doc, indent=2) + '\n')
    return doc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source-dir', type=Path, default=SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    m.SOURCE = args.source_dir.resolve()
    bpy.app.driver_namespace['fc_dynamo_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(m.build(NAMES)))    # the host's default argument is bound to the Muster Hall
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        m.load_sources(NAMES)
        state = m.start_render(args.output, args.verify, asynchronous=False)
        print(json.dumps(sidecar(args.output)['scene_checks']))
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
