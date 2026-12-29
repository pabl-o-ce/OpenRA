"""Slag Silo (GitHub #28, Kiln storage building): saved-source static review exporter.

Blender CLI: --background --factory-startup --python this_file -- build [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|review|verify
                 [--output DIR] [--source DRAFT]

Owner decisions 2026-12-29: 1x1 footprint; one fat round drum with a domed cap; one tall
pointed window as the fill gauge; nearly empty shows a dark window with a faint ember.

The accepted tools/flak_visuals.py (the 1x1 Kiln exporter) is loaded unchanged and pointed
at the Silo paths through its module globals, the same way tools/spire_visuals.py wraps it.
Its build(), fc_damage_* rules, isolated start_render() and receipt are reused as they are.
Detail parts come from the frozen tools/army_gothic_parts.py.
Frames: 256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8, forward -Y.

There is no turret, so the host's "facings" are fill levels here: frames/<state>/NN.png is
level NN of 0-8, matching the 9 frames WithResourceLevelSpriteBody picks from. The host's
fixed verify views (0, 8, 16) are levels 0, 8 and 4; its hero view (28) is level 5.

Gauge rig: slag slices carry fc_level 1-8 (level n shows slices 1..n), each bright top line
carries fc_surface n (shown only at level n), and the ember carries fc_ember (level 0 only).
Damage never touches them. The host scene's fc_asset stays 'flak' (its load_source() checks
it); fc_silo names the asset.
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
SOURCE = MOD / 'art/source/slag-silo/silo.blend'
OUT = MOD / 'art/slag-silo'
LEVELS = 8
VIEW_LEVEL = {16: 4, 28: 5}                               # host view number -> level, when not 0-8
GUNMETAL = ((.150, .172, .180), .60, .58, True)
BRASS = ((.62, .36, .10), .45, .45, True, .10)
SLAG = ((1, .20, .012), 0, .6, False)
SLAG_GLOW = (1.15, 2.0)                                    # emission of the lowest and the highest slice
SURFACE = ((1, .56, .13), 0, .6, False, 2.5)
EMBER = ((.62, .035, .008), 0, .8, False, .8)
COOLED = ((.045, .014, .009), 0, .9, False, .25)
VOID = ((.002, .002, .002), 0, 1)
R = .67                                                    # drum radius (1 cell ~ 1.84 BU)
EAVE = 2.56                                                # top of the drum, base of the dome
DOME = (.665, .50)                                         # dome radius and height
W0, SPRING, HW, ARC = .72, 2.12, .23, .30                  # gauge: bottom, springing, half width, arch radius
APEX = SPRING + math.sqrt(ARC ** 2 - (ARC - HW) ** 2)
GLASS_Y = -.765


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


f = _load('flak_visuals_silohost', HERE / 'flak_visuals.py')
gp = _load('army_gothic_parts', HERE / 'army_gothic_parts.py')
d, b = f.d, f.b
host_pose = f.pose


def level_of(view):
    return VIEW_LEVEL.get(view, view)


def gauge_half_width(z):
    if z <= SPRING:
        return HW
    return max(0., math.sqrt(max(0., ARC ** 2 - (z - SPRING) ** 2)) - (ARC - HW))


def slice_panel(name, z0, z1, y0, y1, mat):
    """Part of the pointed gauge opening between two heights."""
    zs = [z0 + (z1 - z0) * i / 8 for i in range(9)]
    right = [(gauge_half_width(z), z) for z in zs]
    if right[-1][0] < 1e-4:
        right[-1] = (0., z1)
        left = [(-x, z) for x, z in reversed(right[:-1])]
    else:
        left = [(-x, z) for x, z in reversed(right)]
    return gp.prism(name, right + left, y0, y1, mat)


def surface(name, points, faces, mat):
    mesh = bpy.data.meshes.new('Expansion ' + name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
    return gp._link_new(name, mesh, mat, None)


def around(r, azimuth, z):
    """Point on the drum; azimuth in degrees from the front (-Y), positive to the right."""
    a = math.radians(azimuth)
    return (r * math.sin(a), -r * math.cos(a), z)


def drum_strip(name, r0, r1, a0, a1, z0, z1, mat):
    """Curved plate on the drum between two azimuths."""
    n = max(2, round(abs(a1 - a0) / 7))
    points, faces = [], []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        points += [around(r0, a, z0), around(r1, a, z0), around(r1, a, z1), around(r0, a, z1)]
    for i in range(n):
        for j in range(4):
            k = (j + 1) % 4
            faces.append((i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + k, i * 4 + k))
    faces += [(3, 2, 1, 0), tuple(n * 4 + j for j in range(4))]
    o = surface(name, points, faces, mat)
    for poly in o.data.polygons:
        poly.use_smooth = False
    return o


def dome_patch(name, a0, a1, e0, e1, lift, mat):
    """Curved plate lying on the dome between azimuths and elevations (degrees)."""
    n, k = max(2, round(abs(a1 - a0) / 8)), max(2, round(abs(e1 - e0) / 8))
    points, faces = [], []
    for i in range(n + 1):
        for j in range(k + 1):
            e = math.radians(e0 + (e1 - e0) * j / k)
            points.append(around((DOME[0] + lift) * math.cos(e), a0 + (a1 - a0) * i / n,
                                 EAVE + .04 + (DOME[1] + lift) * math.sin(e)))
    for i in range(n):
        for j in range(k):
            p = i * (k + 1) + j
            faces.append((p, p + k + 1, p + k + 2, p + 1))
    return surface(name, points, faces, mat)


def flag(objects, **props):
    for o in objects:
        for key, value in props.items():
            o['fc_damage_' + key] = value
        if props.get('only'):
            o.hide_render = True


def model(ground, turret):
    gp.bind(d)
    box, cyl, plate, link = d.box, d.cyl, d.plate, d.link
    for role, args in (('gunmetal', GUNMETAL), ('brass', BRASS), ('surface', SURFACE),
                       ('ember', EMBER), ('cooled', COOLED), ('void', VOID)):
        mat = b.material('Silo ' + role, *args)
        mat['fc_material'] = role
        b.MATS[role] = mat
    for n in range(1, LEVELS + 1):
        glow = SLAG_GLOW[0] + (SLAG_GLOW[1] - SLAG_GLOW[0]) * (n - 1) / (LEVELS - 1)
        b.MATS[f'slag {n}'] = b.material(f'Silo slag {n}', *SLAG, glow)
        b.MATS[f'slag {n}']['fc_material'] = f'slag {n}'
    b.MATS['void'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = 0
    parts = lambda name: [o for o in f.SCENE.objects if o.get('fc_part', '').startswith(name)]

    # Footing: the family's one-cell pad.
    plate('square footing', 0, 0, 1.78, 1.78, .04, .20, 'iron', .98)
    plate('refractory pad', 0, 0, 1.62, 1.62, .20, .32, 'ceramic', .97)

    # Drum: skirt, shell, riveted seams, eave ring.
    gp.cone('drum skirt', (0, 0, .46), .76, .72, .30, 'iron', None, 40, (0, 0, 0))
    gp.cone('drum shell', (0, 0, (.60 + EAVE) / 2), R, R, EAVE - .60, 'gunmetal', None, 40, (0, 0, 0))
    gp.cone('eave ring', (0, 0, EAVE), .745, .745, .11, 'iron', None, 40, (0, 0, 0))
    for z in (1.10, 1.88):
        for a in list(range(-100, -30, 14)) + list(range(44, 110, 14)):
            gp.cone('shell rivet', around(R + .005, a, z), .020, .020, .02, 'edge', None, 6,
                    (math.pi / 2, 0, math.radians(a)))
    # Brass bands; the front right run of the middle band breaks when damaged.
    for z in (.94, 1.50, 2.36):
        for name, a0, a1 in (('brass band left', -180, -25), ('brass band right', 25, 85), ('brass band rear', 85, 180)):
            drum_strip(name, R - .01, R + .045, a0, a1, z - .045, z + .045, 'brass')

    # Stepped corner buttresses, tight against the drum.
    for x in (-1, 1):
        for y in (-1, 1):
            plate('buttress foot', x * .62, y * .62, .40, .40, .30, .78, 'ceramic', .84)
            plate('buttress foot cap', x * .61, y * .61, .38, .38, .76, .83, 'iron', .80)
            plate('buttress upper', x * .565, y * .565, .27, .27, .80, 1.24, 'ceramic', .78)
            gp.cone('buttress weathering', (x * .56, y * .56, 1.29), .17, .04, .14, 'iron')

    # Dome: ceramic shell, iron base course, off-centre filler hatch.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=1, location=(0, 0, EAVE + .04))
    dome = bpy.context.object
    dome.scale = (DOME[0], DOME[0], DOME[1])
    for poly in dome.data.polygons:
        poly.use_smooth = True
    gp._tag(b.finish(dome, 'Expansion ceramic dome', gp.grimed(b.MATS['ceramic'], streak=.16), d.ROOT), 'ceramic dome')
    cyl('hatch collar', (.16, .20, EAVE + .47), .20, .12, 'iron')
    cyl('hatch lid', (.16, .20, EAVE + .55), .165, .05, 'rust')
    box('hatch handle', (.16, .20, EAVE + .59), (.20, .045, .04), 'edge', bevel=.004)

    # Gauge housing: iron surround standing off the drum, brass pointed trim, black opening.
    gp.pointed_panel('gauge housing', 0, -.735, -.50, SPRING, HW + .105, ARC + .11, .60, 'iron')
    gp.pointed_arch('gauge trim arch', 0, -.80, -.73, SPRING, HW + .065, ARC + .065, .06, 'brass')
    for side in (-1, 1):
        box('gauge trim jamb ' + ('left' if side < 0 else 'right'), (side * (HW + .035), -.765, (W0 + SPRING) / 2),
            (.06, .07, SPRING - W0 + .02), 'brass', bevel=.004)
    box('gauge sill', (0, -.775, W0 - .05), (HW * 2 + .20, .12, .09), 'brass', bevel=.008)
    slice_panel('gauge opening', W0, APEX, -.745, -.735, 'void')

    # Slag column: 8 equal slices, a bright top line per level, and the ember for level 0.
    step = (APEX - W0) / LEVELS
    for n in range(1, LEVELS + 1):
        z0, z1 = W0 + step * (n - 1), W0 + step * n
        slag = slice_panel('gauge slag', z0, z1, GLASS_Y, -.75, f'slag {n}')
        slag['fc_level'] = n
        top = slice_panel('gauge slag surface', z1 - step * (.62 if n == LEVELS else .42), z1 - (.0 if n < LEVELS else step * .05),
                          GLASS_Y - .006, GLASS_Y, 'surface')
        top['fc_surface'] = n
    ember = slice_panel('gauge ember', W0, W0 + .07, GLASS_Y, -.75, 'ember')
    ember['fc_ember'] = True

    # Ownership: enamel on the drum each side of the gauge, and a plate on the dome.
    for side in (-1, 1):
        drum_strip('drum enamel surround', R, R + .022, side * 33, side * 80, 1.88, 2.28, 'iron')
        drum_strip('drum ownership enamel', R + .02, R + .036, side * 37, side * 76, 1.93, 2.23, 'team')
    dome_patch('dome enamel surround', -34, 34, 14, 60, .012, 'iron')
    dome_patch('dome ownership enamel', -28, 28, 19, 55, .024, 'team')

    # Sides and rear: heat shields, ladder, filler pipe; hearth emblem and dim lamps at the foot.
    for side in (-1, 1):
        drum_strip('oxide heat shield', R + .01, R + .05, side * 42, side * 78, 1.12, 1.40, 'rust')
    for y in (-.12, .12):
        link('ladder rail', (-.76, y, .34), (-.74, y, 2.62), .022, 'edge')
    for k in range(10):
        box('ladder rung', (-.75, 0, .52 + k * .21), (.03, .24, .028), 'iron', bevel=.004)
    gp.pipe_run('filler pipe', [(.76, .30, .40), (.76, .30, 2.74), (.50, .30, 2.98), (.26, .24, 3.02)], .058,
                valves=(1,))
    for o in gp.kiln_emblem('sill emblem', 0, -.79, .47, .36):
        if o['fc_part'].endswith('flame'):
            o.data.materials[0] = b.MATS['brass']
    for x in (-.60, .60):
        box('foot lamp', (x, -.835, .50), (.12, .03, .07), 'iron', bevel=.006)
        box('foot lamp lens', (x, -.853, .50), (.07, .01, .03), 'amber', bevel=.002)

    # Damage. The gauge opening, slag and ember are never touched.
    dome_scorch = [dome_patch('dome scorch', 32, 165, 2, 78, .010, 'soot'),
                   dome_patch('dome breach edge', 44, 96, 18, 56, .022, 'iron'),
                   dome_patch('dome breach', 49, 91, 23, 51, .030, 'void')]
    flag(dome_scorch, only=True)
    rafter = link('exposed dome rib', tuple(around(.62, 58, EAVE + .28)), tuple(around(.40, 84, EAVE + .46)), .025, 'edge')
    flag([rafter], only=True)
    flag([o for o in parts('brass band right') if 1.4 < o.data.vertices[0].co.z < 1.5], hide=True)
    loose = drum_strip('loose brass band', R + .02, R + .06, 34, 58, 1.36, 1.45, 'brass')
    loose.rotation_euler = (0, .07, .0)
    flag([loose], only=True)
    flag([o for o in parts('buttress upper') + parts('buttress weathering')
          if o.data.vertices and sum(v.co.x for v in o.data.vertices) / len(o.data.vertices) + o.location.x > 0
          and sum(v.co.y for v in o.data.vertices) / len(o.data.vertices) + o.location.y < 0], hide=True)
    stump = plate('buttress stump', .565, -.565, .27, .27, .80, .95, 'ceramic', .70)
    stump['fc_damage_scorch'] = True
    fallen = box('fallen buttress block', (.30, -.80, .40), (.26, .18, .16), 'ceramic', bevel=.02)
    fallen.rotation_euler = (.25, .30, .55)
    flag([stump, fallen], only=True)
    flag(parts('gauge trim jamb right'), hide=True)
    bent = box('bent gauge jamb', (HW + .075, -.775, (W0 + SPRING) / 2 - .03), (.06, .07, SPRING - W0 - .10), 'brass',
               bevel=.004)
    bent.rotation_euler = (0, .045, 0)
    flag([bent], only=True)
    flag([o for o in parts('oxide heat shield') if o.data.vertices[0].co.x > 0], scorch=True)
    # Cooled slag from a crack beside the gauge, running down to the pad.
    spill = [drum_strip('shell crack', R + .004, R + .012, 30, 37, .98, 1.44, 'void'),
             drum_strip('cooled slag run', R + .01, R + .05, 29, 36, .62, 1.12, 'cooled')]
    for x, y, z, r in ((.40, -.66, .56, .10), (.43, -.76, .40, .13), (.16, -.80, .35, .09)):
        blob = gp.ball('cooled slag pool', (x, y, z), r, 'cooled')
        blob.scale = (1.25, 1, .55)
        spill.append(blob)
    flag(spill, only=True)

    guns = b.empty('Slag Silo unused guns anchor', turret)    # keeps the host's anchor contract
    guns['fc_root'] = 'guns'
    for o in f.SCENE.objects:
        o['fc_layer_part'] = 'base'
        o['fc_recoil'] = False
    swaps = gp.weather(f.SCENE, ('ceramic', 'iron', 'edge', 'rust', 'gunmetal', 'brass'))
    f.SCENE.name = 'FC Slag Silo'
    f.SCENE['fc_silo'] = 'Slag Silo (FC.SILO), owner decision 2026-12-29'
    f.SCENE['fc_weathered_slots'] = swaps
    show_level(0)


def show_level(level):
    for o in f.SCENE.objects:
        if 'fc_level' in o:
            o.hide_render = o['fc_level'] > level
        elif 'fc_surface' in o:
            o.hide_render = o['fc_surface'] != level
        elif 'fc_ember' in o:
            o.hide_render = level != 0


def pose(view, damaged=False, presentation=False):
    """The host pose with the turret at rest, plus the gauge at this view's level."""
    host_pose(0, damaged, presentation)
    show_level(level_of(view))


f.SOURCE, f.OUT = SOURCE, OUT
f.FACINGS = tuple(range(LEVELS + 1))
f.model, f.pose = model, pose
f.RENDERERS = f.RENDERERS + (Path(__file__), HERE / 'army_gothic_parts.py')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--mode', choices=('samples', 'review', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    f.SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_silo_cli'] = sys.modules[__name__]
    if args.command == 'build':
        print(json.dumps(f.build()))
    else:
        f.load_source()
        state = f.start_render(args.mode, args.output, asynchronous=False)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
