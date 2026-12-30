"""Sounding Tower (GitHub #29, Kiln radar building): saved-source static review exporter.

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|review|verify
                 [--output DIR] [--source DRAFT]

Owner decisions 2026-12-29: 2x2 footprint (xx xx); after the first design (bell tower with
two horns) was rejected, a monumental look in a desert-epic mood with original shapes: a
steep stone monolith with one long glowing slit, and three bronze jaws opening around a
glowing needle on a turning mount. Stone colour between the family's grey ceramic and sand.

The accepted tools/flak_visuals.py is loaded unchanged and pointed at the Sounder paths
through its module globals, the same way tools/spire_visuals.py and tools/silo_visuals.py
wrap it. Its build(), turning fc_root='turret' anchor, fc_damage_* rules, isolated
start_render() and receipt are reused as they are. Detail parts come from the frozen
tools/army_gothic_parts.py.
Frames: 256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8; frames/<state>/NN.png is head
facing NN of 32 (11.25 degrees each, counter-clockwise from above); facing 0 looks at -Y.

Rig contract for step A: every head part hangs from the fc_root='turret' anchor, which turns
about its vertical axis; the jaws hang from fc_root='guns', which only holds their upward
tilt. Everything else is fixed. fc_layer_part names the layer (base / turret). The host
scene's fc_asset stays 'flak' (its load_source() checks it); fc_sounder names the asset.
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
SOURCE = MOD / 'art/source/sounding-tower/sounder.blend'
OUT = MOD / 'art/sounding-tower'
STONE = ((.33, .29, .22), .08, .80, True)
BRONZE = ((.56, .31, .11), .50, .42, True, .07)
LIP = ((.95, .58, .18), .30, .35, False, .30)
THROAT = ((.022, .012, .007), 0, 1)
VOID = ((.002, .002, .002), 0, 1)
GLOW = ((1, .30, .03), 0, .6, False, 1.7)
TY = .10                                    # monolith centre y (1 cell ~ 1.84 BU)
CROWN = 2.98                                # top of the monolith
WAIST = .95                                 # height where the foot meets the steep upper mass
JAW_Z, TILT = .98, -30                      # jaw axis height over the crown, tilt (negative raises -Y)
JAWS = (90, 210, 330)                       # angles of the three jaws about their axis; 330 breaks when damaged
# Jaw profile: (distance along the axis towards the mouth, radius)
JAW = [(-.45 + 1.25 * i / 14, .14 + .84 * math.sin(i / 14 * math.pi * .62)) for i in range(15)]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


f = _load('flak_visuals_sounderhost', HERE / 'flak_visuals.py')
gp = _load('army_gothic_parts', HERE / 'army_gothic_parts.py')
d, b = f.d, f.b


def flag(objects, **props):
    for o in objects:
        for key, value in props.items():
            o['fc_damage_' + key] = value
        if props.get('only'):
            o.hide_render = True


def mesh(name, points, faces, mat, parent=None, smooth=False, solid=0, bevel=0):
    data = bpy.data.meshes.new('Expansion ' + name)
    data.from_pydata(points, [], faces)
    data.update()
    for poly in data.polygons:
        poly.use_smooth = smooth
    o = gp._link_new(name, data, mat, parent)
    if solid:
        mod = o.modifiers.new('Plate thickness', 'SOLIDIFY')
        mod.thickness, mod.offset = solid, 1
    if bevel:
        mod = o.modifiers.new('Worn edge', 'BEVEL')
        mod.width, mod.segments, mod.limit_method = bevel, 2, 'ANGLE'
    return o


def loft(name, rings, mat, parent=None, bevel=.03):
    """Closed solid through equal-length rings of points, bottom to top."""
    n, m = len(rings[0]), len(rings)
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
             for j in range(m - 1) for i in range(n)]
    faces += [tuple(reversed(range(n))), tuple(range((m - 1) * n, m * n))]
    return mesh(name, [p for ring in rings for p in ring], faces, mat, parent, bevel=bevel)


def ring(cx, cy, width, length, z, cut):
    """Rectangle with cut corners at height z."""
    w, l, c = width / 2, length / 2, cut
    return [(cx + x, cy + y, z) for x, y in ((-w + c, -l), (w - c, -l), (w, -l + c), (w, l - c),
                                             (w - c, l), (-w + c, l), (-w, l - c), (-w, -l + c))]


def front(z):
    """y of the monolith's front face at height z."""
    if z <= WAIST:
        return TY - 1.30 + (z - .30) * (.20 / (WAIST - .30))
    return TY - 1.10 + (z - WAIST) * (.35 / (2.78 - WAIST))


def on_front(name, outline, mat, lift, depth=.06):
    """Flat plate lying on the sloped front face; outline is a list of (x, z)."""
    n = len(outline)
    points = [(x, front(z) - lift, z) for x, z in outline] + [(x, front(z) - lift + depth, z) for x, z in outline]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    faces += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
    return mesh(name, points, faces, mat)


def bar(name, x, width, z0, z1, mat, lift, depth=.06):
    return on_front(name, [(x - width / 2, z0), (x + width / 2, z0), (x + width / 2, z1), (x - width / 2, z1)],
                    mat, lift, depth)


def taper(t):
    """Angular width of a jaw along its length: full at the root, a point at the tip."""
    return 1 if t < .42 else max(.03, 1 - ((t - .42) / .58) ** 1.7)


def revolve(name, profile, middle, half, mat, parent, width=None, steps=20, solid=0):
    """Part of a surface of revolution about local -Y; width(t) scales its angular span."""
    points, faces = [], []
    for j, (along, r) in enumerate(profile):
        w = half * (width(j / (len(profile) - 1)) if width else 1)
        for i in range(steps + 1):
            a = math.radians(middle - w + 2 * w * i / steps)
            points.append((r * math.cos(a), -along, r * math.sin(a)))
    k = steps + 1
    for j in range(len(profile) - 1):
        for i in range(steps):
            faces.append((j * k + i, j * k + i + 1, (j + 1) * k + i + 1, (j + 1) * k + i))
    return mesh(name, points, faces, mat, parent, True, solid)


def jaw(tag, middle, parent, length=15):
    """One bronze jaw: shell, dark inside with ribs, bright edge, iron spine and two ownership plates.
    `length` cuts the shell short for the broken version."""
    shell = JAW[:length]
    span = lambda t: taper(t * (length - 1) / 14)
    lifted = lambda first, last, lift: [(a, r + lift) for a, r in JAW[first:last]]
    parts = [revolve(tag + ' shell', shell, middle, 56, 'bronze', parent, span, solid=.07),
             revolve(tag + ' inside', [(a, r - .012) for a, r in shell], middle, 53, 'throat', parent, span),
             revolve(tag + ' spine', lifted(1, min(11, length), .075), middle, 5, 'iron', parent, steps=3, solid=.06)]
    for j in (4, 7, 10):
        if j < length:
            a, r = JAW[j]
            parts.append(revolve(tag + ' rib', [(a - .022, r - .035), (a + .022, r - .035)], middle,
                                 50 * taper(j / 14), 'bronze', parent))
    for side in (-1, 1):
        if length > 9:
            parts.append(revolve(tag + ' enamel', lifted(5, 10, .075), middle + side * 20, 10, 'team', parent, steps=5, solid=.016))
        edge = []
        for j, (a, r) in enumerate(shell):
            if j >= 3:
                ang = math.radians(middle + side * 56 * taper(j / 14))
                edge.append(((r + .03) * math.cos(ang), -a, (r + .03) * math.sin(ang)))
        o = d.hose(tag + ' lip', edge, .036, parent)
        o.data.materials[0] = b.MATS['lip']
        parts.append(gp._tag(o, tag + ' lip'))
    return parts


def model(ground, turret):
    gp.bind(d)
    box, cyl = d.box, d.cyl
    for role, args in (('stone', STONE), ('bronze', BRONZE), ('lip', LIP), ('throat', THROAT), ('void', VOID), ('glow', GLOW)):
        mat = b.material('Sounder ' + role, *args)
        mat['fc_material'] = role
        b.MATS[role] = mat
    b.MATS['void'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = 0
    parts = lambda name: [o for o in f.SCENE.objects if o.get('fc_part', '').startswith(name)]

    # Two-cell footing.
    loft('iron footing', [ring(0, 0, 3.52, 3.40, .04, .50), ring(0, 0, 3.42, 3.30, .22, .50)], 'iron')
    loft('stone footing', [ring(0, 0, 3.36, 3.24, .20, .48), ring(0, 0, 3.24, 3.12, .32, .46)], 'stone')

    # Monolith: broad foot, steep upper mass, flared crown block. Its flanks step back in layers.
    loft('monolith foot', [ring(0, TY, 2.74, 2.60, .30, .30), ring(0, TY, 2.34, 2.20, WAIST, .26)], 'stone')
    loft('monolith mass', [ring(0, TY, 2.34, 2.20, WAIST, .26), ring(0, TY, 1.54, 1.50, 2.78, .20)], 'stone')
    loft('monolith crown', [ring(0, TY, 1.54, 1.50, 2.70, .20), ring(0, TY, 1.80, 1.74, 2.84, .22),
                            ring(0, TY, 1.76, 1.70, CROWN, .22)], 'stone')
    for side in (-1, 1):
        for y, z0, top in ((-.52, 1.62, .98), (.12, 2.02, 1.02), (.76, 1.62, .98)):   # leaning flank slabs
            loft('flank slab', [[(side * x, TY + y + t, z) for x, t in ((.80, -.17), (w, -.17), (w, .17), (.80, .17))]
                                for z, w in ((.30, 1.58), (.80, 1.46), (z0, top))], 'stone', bevel=.02)
            loft('flank slab cap', [[(side * x, TY + y + t, z) for x, t in ((top - .22, -.13), (top + .03, -.13), (top + .03, .13), (top - .22, .13))]
                                    for z in (z0 - .02, z0 + .05)], 'iron', bevel=.01)
    # Iron fins run the full height and frame the slit and the two banners.
    for side in (-1, 1):
        for x, w in ((.27, .055), (.76, .065)):
            loft('front fin', [[(side * x * k + s * w, front(z) + t, z) for s, t in ((-1, -.14 * e), (1, -.14 * e), (1, .10), (-1, .10))]
                               for z, k, e in ((.34, 1.16, 1.3), (WAIST, 1.06, 1.1), (2.74, .84, .9))], 'iron', bevel=.012)

    # The long slit: bronze frame, black depth, glowing core with cross ribs; a stepped sill below.
    bar('slit frame', 0, .36, 1.00, 2.66, 'bronze', .035)
    bar('slit opening', 0, .27, 1.05, 2.61, 'void', .045)
    for i in range(6):
        core = bar('slit glow ' + str(i), 0, .13, 1.10 + i * .245, 1.31 + i * .245, 'glow', .055)
        core['fc_slit'] = i
    for k, (w, y, z) in enumerate(((.62, -1.36, .42), (.50, -1.27, .56), (.40, -1.20, .70))):
        box('slit step', (0, TY + y + .04, z), (w, .24, .16), 'stone', bevel=.015)
    # Ownership: two long banners on the slope, the crown band and the jaw plates.
    for side in (-1, 1):
        tag = 'banner ' + ('right' if side > 0 else 'left')
        x0, x1 = side * .365, side * .605
        lean = lambda x, z: x * (1.03 - .10 * (z - WAIST) / 1.8)
        quad = lambda z0, z1: [(lean(x, z), z) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
        on_front(tag + ' cloth', quad(1.62, 2.56), 'team', .05)
        tail = [(lean(x0, 1.62), 1.62), (lean(x1, 1.62), 1.62), (lean(x1, 1.02), 1.02),
                (lean((x0 + x1) / 2, 1.14), 1.14), (lean(x0, 1.02), 1.02)]
        on_front(tag + ' tail', tail, 'team', .05)
        on_front(tag + ' rail', quad(2.55, 2.62), 'bronze', .09)
    box('crown surround', (0, TY - .875, 2.905), (1.28, .05, .15), 'iron', bevel=.006)
    box('crown ownership band', (0, TY - .905, 2.905), (1.18, .022, .095), 'team', bevel=.003)
    # A few heavy fittings only.
    for x in (-1.42, 1.42):
        cyl('footing anchor', (x, -1.10, .36), .13, .10, 'iron')
        cyl('footing anchor bolt', (x, -1.10, .43), .07, .06, 'bronze')

    # Turning head.
    turret.location = (0, TY, CROWN)
    cyl('head bearing', (0, 0, .07), .66, .14, 'iron', turret)
    cyl('head bearing ring', (0, 0, .15), .56, .05, 'bronze', turret)
    for k in range(8):
        a = math.tau * (k + .5) / 8
        box('head bearing stud', (.61 * math.cos(a), .61 * math.sin(a), .16), (.08, .08, .05), 'edge', turret, .006)
    loft('head mount', [ring(0, .20, .74, .60, .14, .10), ring(0, .42, .40, .40, .72, .06)], 'iron', turret)
    pivot = b.empty('Sounder jaw tilt', turret)
    pivot['fc_root'] = 'guns'
    pivot.location = (0, .12, JAW_Z)
    pivot.rotation_euler.x = math.radians(TILT)
    gp.ball('jaw root', (0, .36, 0), .25, 'iron', pivot)
    for middle in JAWS:
        jaw(f'jaw {middle}', middle, pivot)
    gp.cone('needle', (0, -.24, 0), .075, .018, 1.10, 'lip', pivot, 12, (math.pi / 2, 0, 0))
    gp.cone('needle collar', (0, .16, 0), .15, .10, .16, 'bronze', pivot, 16, (math.pi / 2, 0, 0))
    gp.ball('needle heart', (0, -.06, 0), .125, 'glow', pivot)

    # Damage. Bearing, mount, needle and two jaws are never touched, so the head still turns.
    flag([o for o in parts('jaw 330')], hide=True)
    flag(jaw('broken jaw', 330, pivot, 6), only=True)
    flag([o for o in parts('slit glow') if o['fc_slit'] >= 3], hide=True)
    flag(parts('banner right tail'), hide=True)
    flag([o for o in parts('banner right') if not o['fc_part'].endswith('tail')], hide=True)
    ragged = on_front('torn banner', [(.375, 2.56), (.375, 2.02), (.44, 2.12), (.49, 1.96), (.54, 2.16), (.585, 2.56)], 'team', .05)
    hole = [(.30, 1.98), (.42, 1.62), (.36, 1.34), (.56, 1.12), (.74, 1.30), (.90, 1.18), (.96, 1.52), (.84, 1.74), (.80, 2.04),
            (.58, 1.90), (.46, 2.08)]
    grow = [(.63 + (x - .63) * 1.16, 1.58 + (z - 1.58) * 1.16) for x, z in hole]
    wreck = [ragged, on_front('breach scorch', grow, 'soot', .012), on_front('breach', hole, 'void', .022),
             on_front('crack', [(.62, 1.14), (.70, .99), (.66, .97), (.57, 1.12)], 'void', .015),
             on_front('exposed bar', [(.38, 1.52), (.92, 1.64), (.92, 1.69), (.38, 1.57)], 'edge', .05),
             on_front('exposed bar', [(.56, 1.18), (.61, 1.18), (.70, 1.96), (.65, 1.96)], 'bronze', .06)]
    fin = max(parts('front fin'), key=lambda o: sum(v.co.x for v in o.data.vertices))
    flag([fin], hide=True)
    wreck.append(loft('broken fin', [[(.76 * k + s * .065, front(z) + t, z) for s, t in ((-1, -.14 * e), (1, -.14 * e), (1, .10), (-1, .10))]
                                     for z, k, e in ((.34, 1.16, 1.3), (WAIST, 1.06, 1.1), (1.08, 1.05, .8))], 'iron', bevel=.012))
    for x, y, z, size, turn in ((.72, -1.30, .43, (.40, .28, .24), .5), (1.10, -1.38, .39, (.26, .24, .16), -.4),
                                (.34, -1.46, .37, (.20, .16, .12), .9), (1.30, -.94, .38, (.22, .20, .14), .2)):
        rubble = box('fallen stone', (x, y, z), size, 'stone', bevel=.03)
        rubble.rotation_euler = (.2, .25, turn)
        wreck.append(rubble)
    shard = revolve('fallen jaw tip', JAW[8:], 90, 50, 'bronze', None, lambda t: taper((8 + t * 6) / 14), solid=.07)
    shard.location, shard.rotation_euler, shard.scale = (-.86, -1.05, -.28), (.25, .2, .5), (.8, .8, .8)
    wreck.append(shard)
    flag(wreck, only=True)

    for o in f.SCENE.objects:
        parent = o
        while parent is not None and parent != turret:
            parent = parent.parent
        o['fc_layer_part'] = 'turret' if parent == turret and o != turret else 'base'
        o['fc_recoil'] = False
    swaps = gp.weather(f.SCENE, ('stone', 'iron', 'edge', 'bronze'), streak=.42)
    f.SCENE.name = 'FC Sounding Tower'
    f.SCENE['fc_footprint'] = 'xx xx'
    f.SCENE['fc_sounder'] = 'Sounding Tower (FC.SOUNDER), owner decision 2026-12-29'
    f.SCENE['fc_weathered_slots'] = swaps


f.SOURCE, f.OUT = SOURCE, OUT
f.model = model
f.RENDERERS = f.RENDERERS + (Path(__file__), HERE / 'army_gothic_parts.py')


def scene_checks():
    """Facts about the saved scene that the pixel reviewer cannot see."""
    s = f.SCENE
    f.restore()
    bpy.context.window.scene = s
    bpy.context.view_layer.update()
    turret = next(o for o in s.objects if o.get('fc_root') == 'turret')

    def under(o):
        while o is not None and o != turret:
            o = o.parent
        return o is turret
    head = [o for o in s.objects if o != turret and under(o)]
    axis = turret.matrix_world.translation
    lowest, reach = {}, 0
    footing = 0
    for o in s.objects:
        if o.type != 'MESH':
            continue
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            if o in head:
                reach = max(reach, math.hypot(w.x - axis.x, w.y - axis.y))
                lowest[o['fc_part']] = min(lowest.get(o['fc_part'], 99), w.z)
            else:
                footing = max(footing, abs(w.x), abs(w.y))
    fixed_top = max((o.matrix_world @ v.co).z for o in s.objects if o.type == 'MESH' and o not in head
                    for v in o.data.vertices)
    jaws = min(z for n, z in lowest.items() if n.startswith(('jaw ', 'broken jaw')))
    return {'footprint': s['fc_footprint'], 'head_parts': len(head),
            'layers_match_parents': all((o['fc_layer_part'] == 'turret') == (o in head) for o in s.objects),
            'anchors_untouched_by_damage': not any(k.startswith('fc_damage') for o in s.objects
                                                   if o.get('fc_root') or o.get('fc_part', '').startswith(('head ', 'needle'))
                                                   for k in o.keys()),
            'cyan_materials': sorted({m['fc_material'] for o in s.objects if o.type in ('MESH', 'CURVE')
                                      for m in o.data.materials if 'cyan' in m.get('fc_material', '')}),
            'jaws_clear_the_crown': round(jaws - fixed_top, 3),
            'head_reach': round(reach, 3), 'fixed_half_width': round(footing, 3)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--mode', choices=('samples', 'review', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    f.SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_sounder_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(f.build()))
    else:
        f.load_source()
        checks = scene_checks()
        state = f.start_render(args.mode, args.output, asynchronous=False)
        folder = Path(args.output) if args.output else f.OUT
        (folder / 'scene-checks.json').write_text(json.dumps(
            {'source_sha256': f.sha(f.SOURCE), 'checks': checks}, indent=2) + '\n')
        print(json.dumps(checks))
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
