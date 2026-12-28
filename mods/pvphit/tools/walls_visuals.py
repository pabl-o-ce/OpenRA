"""Kiln walls (GitHub #23): Baffle Wall and Kiln Fender, saved-source static review exporter.

Blender CLI: --background --factory-startup --python this_file -- build --wall baffle|fender [--source DRAFT]
             --background --factory-startup --python this_file -- render --wall baffle|fender
                 --mode samples|review|verify [--output DIR] [--source DRAFT]

Owner decisions 2026-12-28 (step R): the Baffle Wall is thick warm firebrick with an iron cap and
brass-banded pillars; the Kiln Fender is low gunmetal posts and rails. Ownership plates on the posts
and pillars. No glow when intact; the damaged Baffle Wall shows a dull amber glow in its cracks.

Frames follow WithWallSpriteBody: index = neighbour mask (1 north, 2 east, 4 south, 8 west), for three
stages (idle, scratched, damaged). 128x128 RGBA, scale 0.5, offset (0,-7), ortho 4.9: the same pixel
density and camera angle as the other Kiln buildings (tools/flak_visuals.py, loaded unchanged).

Joins: the camera looks down at about 42 degrees, so a 24 px cell is CELL_X wide but CELL_Y deep in
the model (both measured from the camera in build()). Every part repeats with a period of one cell and
runs slightly past the cell edge, so two neighbours draw the same pixels where they overlap.
The studio lights are moved further away along the same directions, so brightness doesn't change from
one side of a cell to the other. Camera-invisible stand-ins continue each arm for the light only.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import math
import sys
import traceback

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
WALLS = ('baffle', 'fender')
STAGES = ('idle', 'scratched', 'damaged')
CANVAS, ORTHO, CELL_PX = 128, 4.9, 48          # source pixels; 48 = one 24 px cell at scale 0.5
OFFSET = (0, -7)
CELL_X = CELL_PX * ORTHO / CANVAS
SIN = 14.5 / math.hypot(16, 14.5)              # studio camera (0,-16,16) aimed at (0,0,1.5)
COS = 16 / math.hypot(16, 14.5)
CELL_Y = CELL_X / SIN
CAMERA_DROP = 1.5 - 14 * ORTHO / CANVAS / COS  # puts the cell centre exactly at the canvas centre + 7 px
LIGHT_DISTANCE = 4
DIRS = {'N': 1, 'E': 2, 'S': 4, 'W': 8}
BRICKS = {'brick a': (.50, .215, .095), 'brick b': (.42, .165, .070), 'brick c': (.57, .28, .14)}
BRASS = ((.62, .40, .11), .75, .38, True)
EMBER = ((1, .22, .02), .0, .6, False, .7)
MORTAR = ((.115, .070, .045), .0, .95, True)
WALL = None


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


f = _load('flak_visuals_wallhost', HERE / 'flak_visuals.py')
gp = _load('army_gothic_parts', HERE / 'army_gothic_parts.py')
d, b, e = f.d, f.b, f.e


def tag(o, comp, **kw):
    """comp: which shapes show the part. hide/show/scorch: first stage it applies to. tilt/shift: per stage."""
    o['fc_comp'] = comp
    for key, value in kw.items():
        o['fc_' + key] = value
    if kw.get('show'):
        o.hide_render = True
    return o


class Axis:
    """Lays parts along one arm direction so east-west and north-south share one description."""
    def __init__(self, ns):
        self.ns, self.cell = ns, CELL_Y if ns else CELL_X

    def box(self, name, along, across, z, length, width, height, mat, bevel=.025):
        loc = (across, along, z) if self.ns else (along, across, z)
        size = (width, length, height) if self.ns else (length, width, height)
        return d.box(name, loc, size, mat, bevel=bevel)


def spans(cell, count, shift, lo, hi):
    """Whole bricks of a course that repeats every cell and touch lo..hi: (index, start, end)."""
    w = cell / count
    k = math.floor(lo / w) - 1
    while (k + shift) * w < hi - 1e-6:
        a = (k + shift) * w
        if a + w > lo + 1e-6:
            yield k, a, a + w
        k += 1


def components(ax):
    """(component, sign, lo, hi): the full straight run, then the two arms that start inside the pillar."""
    half = ax.cell / 2
    yield ('run_ns' if ax.ns else 'run_ew'), 0, -half, half
    yield ('arm_N' if ax.ns else 'arm_E'), 1, .30, half
    yield ('arm_S' if ax.ns else 'arm_W'), -1, -half, -.30


def ghosts(width, height):
    for ax in (Axis(False), Axis(True)):
        for name, sign in (('N', 1), ('S', -1)) if ax.ns else (('E', 1), ('W', -1)):
            a = ax.cell / 2 + .36
            o = ax.box('light stand-in', sign * (a + .8), 0, height / 2, 1.6, width, height, 'iron', 0)
            tag(o, 'arm_' + name + ' ghost')
            o.visible_camera = False


# --- Baffle Wall ------------------------------------------------------------------

COURSES = ((.10, .36, 1.00), (.46, .36, .84), (.82, .34, .68))    # bottom, height, width
TOP = 1.16


def brick_tone(course, k, count):
    return ('brick a', 'brick b', 'brick c', 'brick a', 'brick c')[(course * 2 + k % count) % 5]


def trim(o, edge):
    """Cut an east-west brick or plate at x = +-edge. Reaching further, it would paint over the neighbour's middle course,
    whose joint lies on the cell edge. The cut keeps the whole brick's bevels and texture coordinates."""
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(o.evaluated_get(graph))
    mesh.use_auto_texspace = False
    mesh.texspace_location, mesh.texspace_size = (0, 0, 0), [v / 2 for v in o.dimensions]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    side = 1 if o.location.x > 0 else -1
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(side * edge - o.location.x, 0, 0),
                           plane_no=(side, 0, 0), clear_outer=True)
    bm.to_mesh(mesh)
    bm.free()
    o.modifiers.clear()
    o.data = mesh


def baffle():
    gap = .035
    for ax in (Axis(False), Axis(True)):
        count = 4 if ax.ns else 3
        w = ax.cell / count
        for comp, sign, lo, hi in components(ax):
            straight = comp.startswith('run')
            for c, (z, h, width) in enumerate(COURSES):
                # The core stops just past the cell edge: beyond it only whole bricks overlap the neighbour.
                c_lo, c_hi = lo - (.03 if sign <= 0 else 0), hi + (.03 if sign >= 0 else 0)
                cuts = [(c_lo, -w, 9), (-w, w, 2), (w, c_hi, 9)] if straight and c == 2 \
                    else [(c_lo, c_hi, 9)]
                for p, q, hide in cuts:
                    tag(ax.box('mortar core', (p + q) / 2, 0, z + h / 2 - .01, q - p, width - .10, h, 'mortar', 0),
                        comp, hide=hide)
                b_lo, b_hi = (0 if sign > 0 else lo), (0 if sign < 0 else hi)
                for k, a, z1 in spans(ax.cell, count, .5 * (c % 2), b_lo, b_hi):
                    o = tag(ax.box('firebrick', (a + z1) / 2, 0, z + h / 2, w - gap, width, h - gap,
                                   brick_tone(c, k, count), .022), comp)
                    if not ax.ns and max(-a, z1) > ax.cell / 2 + .05:
                        trim(o, ax.cell / 2 + .04)
                    centre = (a + z1) / 2
                    if straight and abs(centre) < w * .75:
                        if c == 2:
                            o['fc_hide'] = 2
                        elif c == 1 and -.1 < centre < w * .75:
                            o['fc_hide'] = 1
                        else:
                            o['fc_scorch'] = 2
            for k, a, z1 in spans(ax.cell, count, .5 if ax.ns else 0, b_lo, b_hi):    # plate middle on the cell edge
                centre = (a + z1) / 2
                foot = tag(ax.box('footing plate', centre, 0, .05, w - .02, 1.12, .10, 'iron', .012), comp)
                cap = tag(ax.box('iron cap plate', centre, 0, TOP + .05, w - .03, .56, .11, 'iron', .02), comp)
                ridge = tag(ax.box('cap ridge', centre, 0, TOP + .125, w - .03, .20, .06, 'edge', .015), comp)
                if not ax.ns and max(-a, z1) > ax.cell / 2 + .05:
                    for o in (foot, cap, ridge):
                        trim(o, ax.cell / 2 + .04)
                if straight and abs(centre) < w * .6:
                    for o in (cap, ridge):
                        o['fc_hide'] = 2
                        o['fc_scorch'] = 1
            if straight:
                tag(ax.box('ownership plate', 0, 0, TOP + .17, w * .46, .26, .04, 'team', .004), comp, hide=2)
                # Opened core: embers in the broken top course and in the missing front brick.
                tag(ax.box('sooted core', 0, 0, .83, w * 1.9, .62, .03, 'soot', 0), comp, show=2)
                for at, side, length, width in ((-.45, .08, .55, .10), (.10, -.10, .60, .13), (.55, .10, .45, .09)):
                    tag(ax.box('ember seam', at * w, side, .85, length * w, width, .03, 'ember', 0), comp, show=2)
                lost = d.box('fallen ownership plate', (.80, .30, .05) if ax.ns else (.12, -1.02, .05), (.30, .24, .05),
                             'team', bevel=.004)
                lost.rotation_euler = (.2, 0, .5)
                tag(lost, comp, show=2)
                for s, q in ((-1, .22), (1, .10)):
                    o = ax.box('charred brick stub', s * w * .62, s * .06, .93, .20, .52, .24 + q, 'brick b', .03)
                    o.rotation_euler = (.10 * s, .16 * s, .22)
                    tag(o, comp, show=2)
                hole = w * .5 if not ax.ns else 0
                face = -.372 if not ax.ns else .372
                tag(ax.box('ember crack', hole * .6, face, .62, w * .55, .03, .10, 'ember', 0), comp, show=2)
                if ax.ns:
                    rubble = ((.72, .10, .3), (.66, -.42, 1.0), (-.70, .34, .7))
                else:
                    rubble = ((.10, -.80, .3), (.52, -.74, 1.1), (-.42, -.86, .6))
                for i, (x, y, turn) in enumerate(rubble):
                    o = d.box('fallen brick', (x, y, .10), (.30, .20, .17), ('brick a', 'brick c', 'brick b')[i], bevel=.03)
                    o.rotation_euler = (.12, .1 * i, turn)
                    tag(o, comp, show=1 if i == 0 else 2)
    pillar()
    ghosts(.84, 1.15)


def pillar():
    size, h, comp = 1.16, .36, 'pillar'
    tag(d.box('pillar footing', (0, 0, .06), (1.30, 1.34, .12), 'iron', bevel=.02), comp)
    tag(d.box('pillar core', (0, 0, .62), (size - .12, size - .12, 1.04), 'mortar', bevel=0), comp)
    tag(d.box('pillar core top', (0, 0, 1.33), (size - .14, size - .14, .34), 'mortar', bevel=0), comp, hide=2)
    for c in range(4):
        z = .12 + c * h
        split = .16 if c % 2 else -.16
        for s, (x0, x1) in enumerate(((-size / 2, split), (split, size / 2))):
            for t, (y0, y1) in enumerate(((-size / 2, 0), (0, size / 2))):
                o = tag(d.box('pillar brick', ((x0 + x1) / 2, (y0 + y1) / 2, z + h / 2),
                              (x1 - x0 - .035, y1 - y0 - .035, h - .035), brick_tone(c, s + t, 3), bevel=.022), comp)
                if c == 3 and not (s == 0 and t == 1):
                    o['fc_hide'] = 2
                elif c == 2 and s == 1 and t == 0:
                    o['fc_hide'] = 1
                elif c >= 2:
                    o['fc_scorch'] = 2
    for z in (.50, 1.22):
        o = tag(d.box('brass band', (0, 0, z), (size + .05, size + .05, .09), 'brass', bevel=.012), comp)
        if z > 1:
            o['fc_hide'] = 2
    cap = tag(d.box('pillar iron cap', (0, 0, 1.62), (size + .10, size + .10, .11), 'iron', bevel=.025), comp, hide=2)
    crown = tag(d.plate('pillar cap crown', 0, 0, .94, .94, 1.66, 1.80, 'edge', .80), comp, hide=2)
    cap['fc_scorch'] = crown['fc_scorch'] = 1
    tag(d.box('ownership plate', (0, 0, 1.815), (.56, .60, .04), 'team', bevel=.004), comp, hide=2)
    for x in (-.32, .32):
        tag(d.box('front plate keeper', (x, -.60, .87), (.07, .05, .34), 'brass', bevel=.008), comp, hide=1)
    tag(d.box('front ownership plate', (0, -.60, .87), (.50, .04, .26), 'team', bevel=.004), comp, hide=1)
    hung = tag(d.box('loose ownership plate', (-.20, -.615, .84), (.42, .04, .24), 'team', bevel=.004), comp, show=1, until=1)
    hung.rotation_euler = (0, .38, 0)
    fallen = d.box('fallen ownership plate', (.84, -.46, .07), (.36, .32, .05), 'team', bevel=.004)
    fallen.rotation_euler = (.15, .1, .45)
    tag(fallen, comp, show=2)
    tag(d.box('sooted core', (0, 0, 1.15), (.98, .98, .03), 'soot', bevel=0), comp, show=2)
    for x, y, sx, sy in ((-.12, -.36, .55, .14), (.34, -.05, .14, .60), (.02, .10, .40, .12)):
        tag(d.box('ember seam', (x, y, 1.17), (sx, sy, .03), 'ember', bevel=0), comp, show=2)
    tag(d.box('ember crack', (.36, -.525, .98), (.30, .03, .12), 'ember', bevel=0), comp, show=2)
    for i, (x, y, z, turn) in enumerate(((.10, -.18, 1.24, .5), (-.26, -.30, 1.22, .1), (.30, .22, 1.24, 1.2))):
        o = d.box('charred brick stub', (x, y, z), (.30, .22, .18), ('brick b', 'brick a', 'brick b')[i], bevel=.03)
        o.rotation_euler = (.15, -.12, turn)
        tag(o, comp, show=2)
    for i, (x, y, turn) in enumerate(((.74, -.80, .4), (-.72, -.84, 1.0), (.42, -.98, .1))):
        o = d.box('fallen brick', (x, y, .10), (.30, .21, .17), ('brick c', 'brick a', 'brick b')[i], bevel=.03)
        o.rotation_euler = (.1, .12 * i, turn)
        tag(o, comp, show=1 if i == 0 else 2)


# --- Kiln Fender ------------------------------------------------------------------

def fender():
    for ax in (Axis(False), Axis(True)):
        count = 6
        w = ax.cell / count
        for comp, sign, lo, hi in components(ax):
            lo2 = lo if sign > 0 else -ax.cell / 2 - w / 2
            hi2 = hi if sign < 0 else ax.cell / 2 + w / 2
            if sign:
                lo2, hi2 = (0, hi2) if sign > 0 else (lo2, 0)
            for k, a, z1 in spans(ax.cell, count, .5, lo2 - w, hi2 + w):
                centre = (a + z1) / 2
                if not lo2 - .01 <= centre <= hi2 + .01:
                    continue
                near = abs(centre) < w * 1.4
                side = 1 if centre >= 0 else -1
                for name, z, width, height, mat in (('top rail', .60, .20, .10, 'gunmetal'),
                                                    ('rail bead', .665, .08, .04, 'edge'),
                                                    ('lower rail', .24, .12, .08, 'gunmetal')):
                    o = tag(ax.box(name, centre, 0, z, w + .004, width, height, mat, 0), comp)
                    if near and name != 'lower rail':
                        o['fc_scorch'] = 1
                        o['fc_hide'] = 2 if side > 0 else 9
                        o['fc_drop'] = [0, .10, .26]
                    if near and name == 'lower rail' and abs(centre) > .01:
                        o['fc_scorch'] = 2
            for k, a, z1 in spans(ax.cell, count, 0, lo2 - w, hi2 + w):
                centre = (a + z1) / 2
                if not lo2 - .01 <= centre <= hi2 + .01:
                    continue
                o = tag(ax.box('picket', centre, 0, .40, .07, .07, .44, 'gunmetal', 0), comp)
                if abs(centre) < w:
                    o['fc_hide'] = 2 if centre > 0 else 9
                    o['fc_scorch'] = 1
            # Outrigger feet a third of a cell from the post keep north-south runs readable from above.
            for s in (-1, 1):
                if sign and s != sign:
                    continue
                at = s * ax.cell / 3
                tag(ax.box('outrigger foot', at, 0, .045, .13, .66, .09, 'gunmetal', .012), comp)
                for q in (-1, 1):
                    p, r = (at, q * .29, .09), (at, q * .04, .54)
                    if ax.ns:
                        p, r = (p[1], p[0], p[2]), (r[1], r[0], r[2])
                    tag(d.link('outrigger brace', p, r, .035, 'gunmetal'), comp)
    for comp, wide, tall in (('straight', .28, .80), ('pillar', .40, .98)):
        tag(d.box('post foot', (0, 0, .05), (wide + .26, wide + .30, .10), 'gunmetal', bevel=.02), comp)
        shaft = [tag(d.box('post lower', (0, 0, .30), (wide, wide, .42), 'gunmetal', bevel=.02), comp),
                 tag(d.box('post upper', (0, 0, (.50 + tall) / 2), (wide, wide, tall - .50), 'gunmetal', bevel=.02),
                     comp, hide=2)]
        collar = tag(d.box('post brass collar', (0, 0, tall - .10), (wide + .07, wide + .07, .08), 'brass', bevel=.012),
                     comp, hide=2)
        plate = tag(d.box('ownership plate', (0, 0, tall + .035), (wide * .80, wide * .95, .05), 'team', bevel=.006),
                    comp, hide=2)
        rim = tag(d.box('post cap', (0, 0, tall), (wide + .16, wide + .22, .05), 'edge', bevel=.01), comp, hide=2)
        for o in (shaft[1], collar, plate, rim):
            o['fc_shift'] = [.07, -.03, -.03]
        shaft[1]['fc_scorch'] = 1
        shaft[0]['fc_scorch'] = 2
        if comp == 'pillar':
            tag(d.box('front ownership plate', (0, -.215, .42), (.24, .03, .24), 'team', bevel=.004), comp, hide=2)
        for i, (x, y, z, size, mat, turn) in enumerate((
                (.40, -.46, .10, (.16, wide, .40), 'soot', 1.1), (.52, -.60, .07, (wide + .04, .20, .05), 'team', .5),
                (-.40, -.52, .05, (.42, .07, .07), 'gunmetal', .4))):
            o = d.box('fallen post part', (x, y, z), size, mat, bevel=.01)
            o.rotation_euler = (1.2 if i == 0 else .15, .1, turn)
            tag(o, comp, show=2)
        chip = d.box('fallen picket', (.42, -.50, .05), (.34, .07, .07), 'gunmetal', bevel=0)
        chip.rotation_euler = (0, 0, .5)
        tag(chip, comp, show=1, until=1)
    ghosts(.16, .64)


# --- shared scene -------------------------------------------------------------------

def model(ground, turret):
    gp.bind(d)
    for name, color in BRICKS.items():
        b.MATS[name] = b.material('Walls ' + name, color, .0, .86, True)
        b.MATS[name]['fc_material'] = 'brick'
    for name, args in (('brass', BRASS), ('mortar', MORTAR), ('ember', EMBER), ('gunmetal', ((.17, .20, .215), .70, .48, True))):
        b.MATS[name] = b.material('Walls ' + name, *args)
        b.MATS[name]['fc_material'] = name
    {'baffle': baffle, 'fender': fender}[WALL]()
    guns = b.empty('Walls unused guns anchor', turret)
    guns['fc_root'] = 'guns'
    s = f.SCENE
    target = Vector((0, 0, 1.5))
    for o in s.objects:
        if o.type == 'LIGHT':
            o.location = target + (o.location - target) * LIGHT_DISTANCE
            o.data.energy *= LIGHT_DISTANCE ** 2
            o.data.size *= LIGHT_DISTANCE
        elif o.type == 'CAMERA':
            o.location.z -= CAMERA_DROP
            o.data.ortho_scale = ORTHO
    s.render.resolution_x = s.render.resolution_y = CANVAS
    s.cycles.samples = 96
    # Streaks use world-space noise and would not repeat from cell to cell, so they stay off.
    s['fc_weathered_slots'] = gp.weather(s, roles=('brick', 'iron', 'edge', 'gunmetal', 'brass'), darken=.94,
                                         ground=(.0, .55), soot=.40, streak=0)
    s.name = 'FC ' + WALL
    s['fc_wall'] = WALL
    s['fc_offset'] = list(OFFSET)
    bpy.context.view_layer.update()
    for point, want in (((0, 0, 0), (0, 14)), ((CELL_X / 2, 0, 0), (24, 14)), ((0, CELL_Y / 2, 0), (0, -10)),
                        ((0, -CELL_Y / 2, 0), (0, 38))):
        v = world_to_camera_view(s, s.camera, Vector(point))
        got = ((v.x - .5) * CANVAS, (.5 - v.y) * CANVAS)
        if max(abs(g - w) for g, w in zip(got, want)) > .02:
            raise ValueError(f'Cell edge {point} projects to {got}, expected {want}')


def shown(comp, mask):
    if comp in ('run_ns', 'run_ew'):
        return mask == (5 if comp == 'run_ns' else 10)
    if comp == 'straight':
        return mask in (5, 10)
    if comp == 'pillar':
        return mask not in (5, 10)
    on = bool(mask & DIRS[comp[4]])
    return on if comp.endswith('ghost') else on and mask not in (5, 10)


def pose(mask, stage):
    f.restore()
    mats = {m.get('fc_material'): m for o in f.SCENE.objects if o.type in ('MESH', 'CURVE')
            for m in o.data.materials if m and m.get('fc_material')}
    if 'soot' not in mats:
        mats['soot'] = b.material('Expansion soot', (.036, .031, .027), .1, .96, True)
        mats['soot']['fc_material'] = 'soot'
    for o in f.SCENE.objects:
        comp = o.get('fc_comp')
        if comp is None:
            continue
        o.hide_render = not (shown(comp, mask) and o.get('fc_show', 0) <= stage < o.get('fc_hide', 9)
                             and stage <= o.get('fc_until', 9))
        if o.get('fc_drop'):
            o.location.z -= o['fc_drop'][stage]
        if o.get('fc_shift') and stage:
            o.location = o.location + Vector(o['fc_shift'])
        if stage >= o.get('fc_scorch', 9):
            for i in range(len(o.data.materials)):
                o.data.materials[i] = mats['soot']


def render(mode, output):
    """samples: a few shapes; review: all 48 frames + 3 close-ups; verify: all 48 frames, isolated."""
    s = f.SCENE
    output = e.isolated_output(mode, output, f.OUT, ('verify', 'samples'))
    receipt = output / (mode + '-status.json')
    if receipt.exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    output.mkdir(parents=True, exist_ok=True)
    masks = (0, 5, 6, 10, 15) if mode == 'samples' else range(16)
    jobs = [(m, st, False) for st in range(3) for m in masks]
    jobs += [(10 if WALL == 'baffle' and st else 14, st, True) for st in range(3)] if mode != 'verify' else []
    state = dict(running=True, mode=mode, wall=WALL, done=0, total=len(jobs), error=None, outputs=[],
                 source_sha256=f.sha(f.SOURCE), scripts={p.name: f.sha(p) for p in f.RENDERERS},
                 blender=bpy.app.version_string, cell=[CELL_X, CELL_Y], offset=list(OFFSET))
    bpy.context.window.scene = s
    try:
        for mask, stage, hero in jobs:
            pose(mask, stage)
            s.render.resolution_x = s.render.resolution_y = 768 if hero else CANVAS
            path = output / ('heroes' if hero else 'frames') / STAGES[stage] / f'{mask:02d}.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            state['outputs'].append(str(path.relative_to(output)))
            state['done'] += 1
    except Exception:
        state['error'] = traceback.format_exc()
    state['running'] = False
    receipt.write_text(json.dumps(state, indent=2) + '\n')
    if state['error']:
        raise RuntimeError(state['error'])
    return state


f.model = model
f.RENDERERS = f.RENDERERS + (Path(__file__), HERE / 'army_gothic_parts.py')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--wall', choices=WALLS, required=True)
    parser.add_argument('--mode', choices=('samples', 'review', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    WALL = args.wall
    f.SOURCE = (args.source or MOD / f'art/source/walls/{WALL}.blend').resolve()
    f.OUT = MOD / 'art/walls' / WALL
    if args.command == 'build':
        print(json.dumps(f.build()))
    else:
        f.load_source()
        if f.SCENE.get('fc_wall') != WALL:
            raise ValueError('Wrong wall source')
        result = render(args.mode, args.output)
        print(json.dumps({k: result[k] for k in ('done', 'total', 'error')}))
